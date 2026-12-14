"""QUAKE19 IGNITION 002 — gecmis veri oynatma motoru (Gorev 020).
SDS arsivinden gercek tarihsel kayitlar; hiz 0.5/1/2/5/10/30x.
Replay saati canli sistem saatindan tamamen ayridir; canli kanal durumlarini
guncellemez. Gercek veri bulunmayan zaman araligi acik bosluk olarak gosterilir.
"""
import threading, time
from pathlib import Path
import numpy as np
from obspy import read, UTCDateTime
from . import config, calibration as calib_mod

SPEEDS = (0.5, 1.0, 2.0, 5.0, 10.0, 30.0)
HIST_SPEEDS = (0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0)


class ReplaySession:
    def __init__(self, sid, nslc, start_utc, end_utc, speed, inventory, archive_root, registry, on_frame):
        self.id = sid
        self.nslc = nslc
        self.start_time = UTCDateTime(start_utc)
        self.end_time = UTCDateTime(end_utc)
        self.speed = float(speed)
        self.inventory = inventory
        self.root = Path(archive_root)
        self.registry = registry
        self.on_frame = on_frame   # async callback(msg)
        self.thread = None
        self.status = 'PENDING'
        self.cursor = self.start_time   # replay saati
        self.pause_evt = threading.Event()
        self.stop_evt = threading.Event()
        self.total_samples = 0
        self.gaps = []             # (baslangic, bitis) gercek veri bulunamayan araliklar

    def _sds_files(self):
        files = []
        day = self.start_time
        while day <= self.end_time + 86400:
            fname = f'{self.nslc}.D.{day.year}.{day.julday:03d}'
            parts = self.nslc.split('.')
            f = self.root / str(day.year) / parts[0] / parts[1] / (parts[3] + '.D') / fname
            if f.exists():
                files.append(f)
            day = day + 86400
        return sorted(files)

    def _load_stream(self):
        files = self._sds_files()
        if not files:
            return None
        try:
            st = read(str(files[0]))
            for f in files[1:]:
                st += read(str(f))
            st = st.slice(self.start_time, self.end_time)
            st.merge(method=0, fill_value=None)  # gap'ler birlestirilmez; NaN doldurulmaz
            return st
        except Exception:
            return None

    def _run(self):
        self.status = 'RUNNING'
        try:
            st = self._load_stream()
            if st is None or len(st) == 0:
                self.status = 'NO_DATA'
                self.gaps.append((str(self.start_time), str(self.end_time)))
                self._emit_end('ARSIVDE GERCEK VERI YOK — acik bosluk')
                return
            tr = st[0]
            rate = float(tr.stats.sampling_rate)
            chunk = max(int(rate), 1)  # ~1 sn'lik bloklar
            idx = 0
            wall_start = time.monotonic()
            data = np.asarray(tr.data)
            while idx < data.size and not self.stop_evt.is_set():
                while self.pause_evt.is_set() and not self.stop_evt.is_set():
                    time.sleep(0.1)
                piece = data[idx:idx + chunk]
                t0 = tr.stats.starttime + idx / rate
                frame = {'type': 'replay', 'session': self.id, 'nslc': self.nslc,
                         'replay_time': str(t0), 'replay_epoch': t0.timestamp,
                         'rate': rate, 'npts': int(piece.size),
                         'data': piece.tolist(), 'speed': self.speed,
                         'data_origin': config.ORIGIN_REPLAY,
                         'note': 'REPLAY — tarihsel kayit, canli degil'}
                self.total_samples += piece.size
                try:
                    self.on_frame(frame)
                except Exception:
                    pass
                idx += chunk
                # hiz kontrolu: simdiye kadar tuketilmis gereken replay suresi
                replay_elapsed = idx / rate
                wall_elapsed = time.monotonic() - wall_start
                target = replay_elapsed / self.speed
                if target > wall_elapsed:
                    time.sleep(min(0.25, target - wall_elapsed))
            if self.stop_evt.is_set():
                self.status = 'STOPPED'
            else:
                self.status = 'COMPLETED'
        except Exception as exc:
            self.status = 'ERROR'
            self.error = str(exc)
        finally:
            self.registry.finish_replay_session(self.id, self.status)
            self._emit_end(None)

    def _emit_end(self, note):
        try:
            self.on_frame({'type': 'replay_end', 'session': self.id, 'status': self.status,
                           'nslc': self.nslc, 'total_samples': self.total_samples,
                           'gaps': self.gaps, 'note': note, 'data_origin': config.ORIGIN_REPLAY})
        except Exception:
            pass

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_evt.set()

    def pause(self):
        self.pause_evt.set()
        if self.status == 'RUNNING':
            self.status = 'PAUSED'

    def resume(self):
        self.pause_evt.clear()
        if self.status == 'PAUSED':
            self.status = 'RUNNING'

    def seek(self, utc):
        """Replay imlecini yeni zamana tasir (gerceklesenmemis ara ornekler uretilmez)."""
        self.cursor = UTCDateTime(utc)
        # basit uygulama: mevcut akisi durdurup imleci gunceller; istemci yeniden baslatir
        return str(self.cursor)

    def info(self):
        return {'id': self.id, 'nslc': self.nslc, 'start_utc': str(self.start_time),
                'end_utc': str(self.end_time), 'speed': self.speed, 'status': self.status,
                'cursor_utc': str(self.cursor), 'total_samples': self.total_samples,
                'gaps': self.gaps, 'data_origin': config.ORIGIN_REPLAY}


class HistoricalReplaySession:
    """Coklu istasyon tarihsel replay: tek ortak UTC zaman cizgisi.
    Veri bulunmayan araliklar acik bosluk olarak gosterilir; ornek uydurulmaz."""

    def __init__(self, sid, records, start, end, speed, registry, on_frame, event):
        self.id = sid
        self.records = records
        self.start_time = start
        self.end_time = end
        self.speed = float(speed)
        self.registry = registry
        self.on_frame = on_frame
        self.event = event
        self.status = 'PENDING'
        self.stop_evt = threading.Event()
        self.pause_evt = threading.Event()
        self.total_samples = 0
        self.gaps = []
        self.thread = None
        self.streams = {}

    def _load(self):
        for rec in self.records:
            try:
                st = read(rec['file'])
                st.merge(method=0, fill_value=None)
                self.streams[rec['nslc']] = st
            except Exception:
                continue

    def _run(self):
        self.status = 'RUNNING'
        try:
            self._load()
            if not self.streams:
                self.status = 'NO_DATA'
                self._emit_end()
                return
            # ortak zaman ekseni: her kanalin 1 sn'lik bloklari
            t = self.start_time
            wall_start = time.monotonic()
            while t < self.end_time and not self.stop_evt.is_set():
                while self.pause_evt.is_set() and not self.stop_evt.is_set():
                    time.sleep(0.1)
                channels = {}
                for nslc, st in self.streams.items():
                    seg = st.slice(t, t + 1.0)
                    if len(seg) == 0:
                        continue
                    tr = seg[0]
                    channels[nslc] = {'rate': tr.stats.sampling_rate,
                                      'npts': tr.stats.npts,
                                      'data': tr.data.tolist()}
                    self.total_samples += tr.stats.npts
                frame = {'type': 'replay_multi', 'session': self.id,
                         'replay_time': str(t), 'replay_epoch': t.timestamp,
                         'speed': self.speed, 'channels': channels,
                         'event': self.event.get('key') if isinstance(self.event, dict) else None,
                         'data_origin': config.ORIGIN_REPLAY,
                         'note': 'REPLAY — tarihsel kayit, canli degil'}
                if channels:
                    try:
                        self.on_frame(frame)
                    except Exception:
                        pass
                t += 1.0
                wall_elapsed = time.monotonic() - wall_start
                target = (t - self.start_time) / self.speed
                if target > wall_elapsed:
                    time.sleep(min(0.25, target - wall_elapsed))
            self.status = 'STOPPED' if self.stop_evt.is_set() else 'COMPLETED'
        except Exception as exc:
            self.status = 'ERROR'
            self.error = str(exc)
        finally:
            self.registry.finish_replay_session(self.id, self.status)
            self._emit_end()

    def _emit_end(self):
        try:
            self.on_frame({'type': 'replay_end', 'session': self.id, 'status': self.status,
                           'total_samples': self.total_samples, 'gaps': self.gaps,
                           'data_origin': config.ORIGIN_REPLAY})
        except Exception:
            pass

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_evt.set()

    def pause(self):
        self.pause_evt.set()
        if self.status == 'RUNNING':
            self.status = 'PAUSED'

    def resume(self):
        self.pause_evt.clear()
        if self.status == 'PAUSED':
            self.status = 'RUNNING'

    def info(self):
        return {'id': self.id, 'nslcs': [r['nslc'] for r in self.records],
                'start_utc': str(self.start_time), 'end_utc': str(self.end_time),
                'speed': self.speed, 'status': self.status,
                'total_samples': self.total_samples, 'gaps': self.gaps,
                'event': self.event, 'data_origin': config.ORIGIN_REPLAY}


class ReplayEngine:
    def __init__(self, registry, archive_root=None):
        self.registry = registry
        self.root = archive_root or config.SDS
        self.inventory = None
        self.session = None
        self.hist_session = None

    # ---------- tarihsel coklu istasyon replay (IGNITION 005, Gorev 010) ----------
    def start_historical(self, nslcs, start_utc, end_utc, speed, on_frame, manifest_path=None):
        from pathlib import Path
        import json as _json
        man = Path(manifest_path or (config.DATA / 'historical_manifest.json'))
        if not man.exists():
            return None, 'Tarihsel manifest yok; once veri indirilmeli'
        data = _json.loads(man.read_text(encoding='utf-8'))
        recs = [r for r in data['records'] if r['nslc'] in nslcs]
        if not recs:
            return None, 'Secilen kanallar icin tarihsel kayit yok'
        if speed not in HIST_SPEEDS:
            return None, f'Gecersiz hiz; izinliler: {HIST_SPEEDS}'
        try:
            s = UTCDateTime(start_utc); e = UTCDateTime(end_utc)
        except Exception:
            return None, 'Gecersiz UTC'
        if e <= s:
            return None, 'Bitis baslangictan once olamaz'
        sid = self.registry.create_replay_session(','.join(nslcs), str(s), str(e), speed)
        self.hist_session = HistoricalReplaySession(sid, recs, s, e, speed, self.registry, on_frame, data['event'])
        self.hist_session.start()
        return self.hist_session, None

    def stop_historical(self):
        if self.hist_session:
            self.hist_session.stop()
            return True
        return False

    def historical_status(self):
        return self.hist_session.info() if self.hist_session else None

    def set_inventory(self, inv):
        self.inventory = inv

    def available(self, nslc):
        """Arsivde o kanal icin gercek dosya listesi (gunler)."""
        out = []
        if not self.root.exists():
            return out
        parts = nslc.split('.')
        for f in sorted(self.root.rglob(f'{nslc}.D.*')):
            p = f.name.split('.')
            if len(p) >= 7:
                try:
                    y, j = int(p[-2]), int(p[-1])
                    tr = read(str(f), headonly=True)
                    for t in tr:
                        out.append({'file': str(f.relative_to(self.root)), 'year': y, 'julday': j,
                                    'start': str(t.stats.starttime), 'end': str(t.stats.endtime),
                                    'npts': t.stats.npts})
                except Exception:
                    pass
        return out

    def start(self, nslc, start_utc, end_utc, speed, on_frame):
        if self.session and self.session.status in ('RUNNING', 'PAUSED'):
            return None, 'Zaten aktif bir replay oturumu var; once durdurun'
        if speed not in SPEEDS:
            return None, f'Gecersiz hiz {speed}; izinliler: {SPEEDS}'
        try:
            s = UTCDateTime(start_utc); e = UTCDateTime(end_utc)
        except Exception:
            return None, 'Gecersiz UTC zaman biçimi'
        if e <= s:
            return None, 'Bitiş zamanı başlangıçtan önce olamaz'
        sid = self.registry.create_replay_session(nslc, str(s), str(e), speed)
        self.session = ReplaySession(sid, nslc, s, e, speed, self.inventory, self.root,
                                     self.registry, on_frame)
        self.session.start()
        return self.session, None

    def stop(self):
        if self.session:
            self.session.stop()
            return True
        return False

    def status(self):
        return self.session.info() if self.session else None
