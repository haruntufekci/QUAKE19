"""QUAKE19 IGNITION 002 — canli veri orkestrasyon motoru.
Tek SeedLink baglantisi, coklu kanal; kanal bazli ring buffer, kalite, gecikme,
kalibrasyon, arsiv, sistem izleme. Kanonik istasyon/kanal sicili StationXML'den
olusturulur (Gorev 005). Zaman sozlesmesi Gorev 007'ye gore uygulanir.
"""
import io, time, threading, traceback
from collections import deque
import numpy as np
from obspy import Inventory, read, read_inventory, UTCDateTime
from . import config, quality as q
from .seedlink import SeedLinkClient
from .ringbuffer import ChannelBuffer
from .latency import LatencyMeter
from .registry import Registry
from .archive import Archive
from .calibration import calibrate, window_metrics, response_epoch_ok
from .motion import MotionDetector
from .poller import ArchivePoller


def nslc_of(tr):
    return f'{tr.stats.network}.{tr.stats.station}.{tr.stats.location}.{tr.stats.channel}'


class LiveEngine:
    def __init__(self):
        self.registry = Registry()
        self.archive = Archive(self.registry)
        inv_files = [str(p) for p in (
            config.INVENTORY_XML,
            config.KO_RESPONSE_XML,
            config.EARTHSCOPE_INVENTORY_XML,
        ) if p.exists()]
        if inv_files:
            self.inventory = read_inventory(inv_files[0])
            for extra in inv_files[1:]:
                self.inventory += read_inventory(extra)
        else:
            self.inventory = Inventory(networks=[], source='QUAKE19')
        self.client = SeedLinkClient(config.SUBSCRIPTIONS, self._conn_event)
        self.poller = ArchivePoller(self)
        self.earthscope_reader = None
        self.buffers = {}        # nslc -> ChannelBuffer
        self.qstates = {}        # nslc -> ChannelQualityState
        self.latency = {}        # nslc -> LatencyMeter
        self.channels = {}       # nslc -> kamusal durum
        self.stations = {}       # istasyon sicili
        self.subscribed = ({f'{n}.{s}.{l}.{c}' for n, s, l, c in config.SUBSCRIPTIONS} |
                           {f'{n}.{s}.{l}.{c}' for n, s, l, c in config.EARTHSCOPE_SUBSCRIPTIONS})
        self.poller_targets = set(config.POLLER_TARGETS)
        self.motion_detectors = {}   # nslc -> MotionDetector (STA/LTA)
        self.motion_events = deque(maxlen=100)
        self.motion_seq = 0
        self.stop = threading.Event()
        self.connected = False
        self.connection_status = 'DISCONNECTED'
        self.error = None
        self.last_packet_epoch = None
        self.session_start = time.time()
        self.packet_count = 0
        self.reconnects = 0
        self._build_registry_from_inventory()
        self.threads = []

    # ---------- kanonik sicil (Gorev 005) ----------
    def _build_registry_from_inventory(self):
        now = time.time()
        for net in self.inventory:
            for sta in net:
                sid = f'{net.code}.{sta.code}'
                rec = {'network': net.code, 'station': sta.code,
                       'lat': sta.latitude, 'lon': sta.longitude, 'elevation': sta.elevation,
                       'site': getattr(sta.site, 'name', '') or '',
                       'channels': [], '_epoch': sta.start_date.timestamp}
                cur = self.stations.get(sid)
                # ayni istasyonun farkli metadata donemleri: en guncel epoch kullanilir
                if cur is None:
                    self.stations[sid] = rec
                elif rec['_epoch'] > cur.get('_epoch', 0):
                    rec['channels'] = cur['channels']
                    self.stations[sid] = rec
                for cha in sta:
                    nslc = f'{net.code}.{sta.code}.{cha.location_code or ""}.{cha.code}'
                    if nslc not in self.subscribed and nslc not in self.poller_targets:
                        continue
                    resp_ok = bool(cha.response and cha.response.instrument_sensitivity)
                    sens = cha.response.instrument_sensitivity if resp_ok else None
                    self.channels[nslc] = {
                        'nslc': nslc,
                        'fdsn_source_id': f'{net.code}.{sta.code}.{cha.location_code or ""}.{cha.code}',
                        'network': net.code, 'station': sta.code,
                        'location': cha.location_code or '', 'channel': cha.code,
                        'latitude': sta.latitude, 'longitude': sta.longitude,
                        'elevation': sta.elevation, 'depth': cha.depth,
                        'sample_rate': cha.sample_rate, 'azimuth': cha.azimuth, 'dip': cha.dip,
                        'epoch_start': str(cha.start_date), 'epoch_end': str(cha.end_date) if cha.end_date else None,
                        'response_present': resp_ok,
                        'input_units': sens.input_units if sens else None,
                        'output_units': sens.output_units if sens else None,
                        'sensitivity': sens.value if sens else None,
                        'sensor_description': cha.sensor.description if cha.sensor else None,
                        'sample_rate_channel': cha.sample_rate,
                        'data_access': 'SeedLink + FDSN' if net.code == 'GE' else 'SeedLink (WebSocket) + FDSN',
                        'license': ('GEOFON/GE — yerel bilimsel okuma' if net.code == 'GE' else 'EarthScope/IU (DOI 10.7914/SN/IU) — yerel bilimsel okuma'),
                        'source_url': ('https://geofon.gfz.de/waveform/seedlink.php' if net.code == 'GE' else 'https://service.earthscope.org/'),
                        'status': 'METADATA_ONLY' if nslc == 'GE.ISP.00.BHZ' else 'UNKNOWN',
                        'has_data': False, 'age_seconds': None,
                        'last_end_utc': None, 'last_start_utc': None,
                        'quality_flags': [], 'provenance': config.ORIGIN_METADATA,
                        'latency': {'count': 0}, 'coverage_60s': 0.0,
                        'calibration': None, 'last_packet_epoch': None,
                        'metadata_updated_epoch': now, 'subscribed': True,
                        'feed': 'DELAYED_ARCHIVE' if nslc in self.poller_targets else 'SEEDLINK_LIVE',
                    }
                    self.stations[sid]['channels'].append(nslc)
                    self.buffers[nslc] = ChannelBuffer()
                    self.qstates[nslc] = q.ChannelQualityState()
                    self.latency[nslc] = LatencyMeter()
                    self.motion_detectors[nslc] = MotionDetector()

    # ---------- baglanti olaylari ----------
    def _conn_event(self, ev):
        try:
            self.registry.log_connection(ev['kind'], ev['detail'])
        except Exception:
            pass

    # ---------- paket isleme ----------
    def _process_packet(self, raw):
        stream = read(io.BytesIO(raw), format='MSEED')
        if len(stream) != 1:
            raise ValueError('Pakette birden fazla iz')
        tr = stream[0]
        self.ingest_trace(tr, raw, origin=config.ORIGIN_LIVE, delayed=False)

    def ingest_trace(self, tr, raw, origin, delayed):
        """Gercek bir Trace'i ortak hattan gecirir: dogrulama, kalite, ring buffer,
        arsiv, durum. `delayed=True` ise kanal asla LIVE olmaz (gecikmeli arsiv akisi)."""
        proc_start = time.time()
        nslc = nslc_of(tr)
        if nslc not in self.channels:
            raise ValueError(f'Abonelik disi kanal: {nslc}')
        st = tr.stats
        if st.npts <= 0 or st.sampling_rate <= 0:
            raise ValueError('Gecersiz ornek sayisi/orani')
        if st.endtime.timestamp > time.time() + config.FUTURE_TOLERANCE:
            raise ValueError('Ornek zamani simdiden ileride')

        # metadata epoch eslesmesi (Gorev 008)
        chan = response_epoch_ok(self.inventory, tr)
        meta_mismatch = chan is None
        if not meta_mismatch:
            if abs(chan.sample_rate - st.sampling_rate) > 1e-6:
                meta_mismatch = True

        now_recv = time.time()
        age = now_recv - st.endtime.timestamp
        events = q.check_packet(self.qstates[nslc], st.starttime.timestamp,
                                st.endtime.timestamp, st.sampling_rate, tr.data, nslc)
        if meta_mismatch:
            events.append((q.Q_METADATA_MISMATCH, 'gecerli response epoch veya oran uyusmazligi'))
        flags = [c for c, _ in events]
        if events:
            self.registry.log_quality(nslc, events)
        self.latency[nslc].observe(age, now_recv)
        self.buffers[nslc].append(st.starttime.timestamp, st.endtime.timestamp,
                                  tr.data, st.sampling_rate)
        archive_ok = self.archive.store(tr, raw)
        self.last_packet_epoch = now_recv
        self.packet_count += 1

        ch = self.channels[nslc]
        ch.update({
            'has_data': True, 'age_seconds': round(age, 3),
            'last_end_utc': str(st.endtime), 'last_start_utc': str(st.starttime),
            'sample_rate_observed': st.sampling_rate,
            'quality_flags': flags, 'provenance': origin,
            'last_packet_epoch': now_recv,
            'archive_ok': archive_ok,
            'processing_ms': round((time.time() - proc_start) * 1000, 2),
        })
        ch['latency'] = self.latency[nslc].stats()
        ch['status'] = q.channel_status(age, True, True, flags,
                                        self.connected or delayed, delayed_feed=delayed)
        self.error = None  # basarili isleme: onceki baglanti hatasi artik gecerli degil
        self.registry.update_channel_state(nslc, ch['status'], ch['last_end_utc'],
                                           now_recv, ','.join(flags))
        # sismik hareket algilama (STA/LTA) — deprem siniflandirmasi degildir
        ev = self.motion_detectors[nslc].feed(st.starttime.timestamp, st.endtime.timestamp,
                                             tr.data, st.sampling_rate)
        if ev:
            self.motion_seq += 1
            ev.update({'id': self.motion_seq, 'nslc': nslc,
                       'station': ch['station'],
                       'lat': ch['latitude'], 'lon': ch['longitude'],
                       'epoch': now_recv, 'delayed_feed': delayed})
            self.motion_events.append(ev)

    # ---------- okuyucu thread ----------
    def _reader_loop(self):
        while not self.stop.is_set():
            try:
                self.connection_status = 'CONNECTING'
                self.connected = False
                for raw in self.client.stream():
                    self.connected = True
                    self.connection_status = 'CONNECTED'
                    self.error = None
                    if self.stop.is_set():
                        break
                    self._process_packet(raw)
            except Exception as exc:
                self.error = str(exc)
                self.connected = False
                self.connection_status = 'RECONNECTING'
                self.reconnects += 1
                for ch in self.channels.values():
                    if ch['has_data']:
                        ch['status'] = q.channel_status(ch['age_seconds'], True, True,
                                                        ch['quality_flags'], False)
                if self.stop.is_set():
                    break
                delay = self.client.next_backoff()
                t0 = time.time()
                while time.time() - t0 < delay and not self.stop.is_set():
                    time.sleep(0.2)
        self.connection_status = 'DISCONNECTED'

    # ---------- kalibrasyon thread (Gorev 009/013) ----------
    def _calibrator_loop(self):
        last = {}
        while not self.stop.is_set():
            for nslc, ch in self.channels.items():
                if self.stop.is_set():
                    break
                if not ch.get('has_data') or not ch.get('response_present'):
                    continue
                if time.time() - last.get(nslc, 0) < config.CALIB_INTERVAL:
                    continue
                last[nslc] = time.time()
                buf = self.buffers[nslc].read_trace(config.CALIB_WINDOW)
                if buf is None or buf['data'].size < int(buf['rate'] * 60):
                    continue  # en az 60 s gercek veri
                tr = self._trace_from_segment(nslc, buf)
                if tr is None:
                    continue
                res = calibrate(tr, self.inventory, 'VELOCITY')
                self.registry.log_calibration(nslc, 'VELOCITY', res.ok, res.unit,
                                              res.error or f"peak={window_metrics(res) and window_metrics(res)['window_peak']}")
                if res.ok:
                    metrics = window_metrics(res)
                    ch['calibration'] = {
                        'ok': True, 'mode': 'VELOCITY', 'unit': res.unit,
                        'window_seconds': config.CALIB_WINDOW,
                        'metrics': metrics,
                        'meta': {k: v for k, v in res.meta.items() if k != 'valid_mask'},
                        'data_origin': config.ORIGIN_CALIBRATED,
                        'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                        'note': 'pencere bazlı tepe değerler; kenar bölgeler geçersiz sayılır'}
                else:
                    ch['calibration'] = {'ok': False, 'mode': 'VELOCITY',
                                         'error': res.error,
                                         'status': 'CALIBRATION_UNAVAILABLE',
                                         'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
                    if ch['status'] == 'LIVE':
                        ch['status'] = 'CALIBRATION_UNAVAILABLE'
            time.sleep(2.0)

    def _trace_from_segment(self, nslc, seg):
        try:
            from obspy import Trace
            tr = Trace()
            parts = nslc.split('.')
            tr.stats.network, tr.stats.station = parts[0], parts[1]
            tr.stats.location, tr.stats.channel = parts[2], parts[3]
            tr.stats.sampling_rate = seg['rate']
            tr.stats.starttime = UTCDateTime(seg['start'])
            tr.data = np.asarray(seg['data'], dtype=np.float64)
            return tr
        except Exception:
            return None

    # ---------- sistem izleme thread (Gorev 027) ----------
    def _system_loop(self):
        import psutil, shutil
        proc = psutil.Process()
        while not self.stop.is_set():
            try:
                cpu = proc.cpu_percent(interval=None)
                ram_mb = proc.memory_info().rss / 2 ** 20
                sys_cpu = psutil.cpu_percent(interval=None)
                disk_free = shutil.disk_usage(str(config.ROOT.anchor)).free / 2 ** 30
                sds_mb = self.archive.summary()['total_mb']
                self.system = {'cpu_process_pct': cpu, 'cpu_system_pct': sys_cpu,
                               'ram_mb': round(ram_mb, 1), 'disk_free_gb': round(disk_free, 2),
                               'sds_mb': sds_mb, 'archive_paused': self.archive.paused,
                               'archive_reason': self.archive.pause_reason,
                               'epoch': time.time()}
                self.registry.log_system(cpu, ram_mb, disk_free, sds_mb)
                self.archive.retention_cleanup()
                if self.archive.paused and disk_free > config.MIN_FREE_DISK_GB + 1:
                    # kosul duzeldiyse arsivi tekrar ac
                    self.archive.paused = False
                    self.archive.pause_reason = None
            except Exception:
                pass
            self.stop.wait(config.SYSTEM_INTERVAL)

    # ---------- kamusal gorunumler ----------
    def snapshot(self):
        """Geriye uyumlu genel durum + kanal ozeti (Gorev 023)."""
        now = time.time()
        best = None
        for ch in self.channels.values():
            if ch.get('has_data') and ch.get('last_packet_epoch'):
                if best is None or ch['last_packet_epoch'] > best['last_packet_epoch']:
                    best = ch
        live_count = sum(1 for c in self.channels.values() if c.get('status') == 'LIVE')
        if self.connection_status == 'CONNECTED' and best is not None:
            age = now - (best['last_end_utc'] and UTCDateTime(best['last_end_utc']).timestamp or 0)
            if age <= config.LIVE_AFTER:
                status = 'LIVE'
            elif age <= config.DELAYED_AFTER:
                status = 'DELAYED'
            else:
                status = 'STALE'
        elif self.connection_status == 'CONNECTING':
            status = 'CONNECTING'
        elif self.connection_status == 'RECONNECTING':
            status = 'RECONNECTING'
        else:
            status = 'DISCONNECTED'
        snap = {
            'type': 'live', 'status': status, 'source': config.SOURCE_NAME,
            'connection': self.connection_status, 'error': self.error,
            'utc_now': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'uptime_seconds': round(now - self.session_start, 1),
            'live_channels': live_count, 'total_channels': len(self.channels),
            'packet_count': self.packet_count, 'reconnects': self.reconnects,
            'stations': [{'id': sid, 'lat': s['lat'], 'lon': s['lon']}
                         for sid, s in self.stations.items()],
            'channels': {nslc: self.channel_public(nslc) for nslc in self.channels},
            'archive': self.archive.summary(),
            'system': getattr(self, 'system', None),
            'motion_seq': self.motion_seq,
            'motion_events': list(self.motion_events)[-20:],
            'delayed_feed': self.poller.status(),
            'earthscope': ({'connected': self.earthscope_reader.connected, 'packets': self.earthscope_reader.packets,
                            'reconnects': self.earthscope_reader.reconnects, 'error': self.earthscope_reader.error,
                            'url': config.EARTHSCOPE_WS_URL,
                            'note': 'IU.ANTO WebSocket SeedLink'}
                           if getattr(self, 'earthscope_reader', None) else None),
            'data_origin': config.ORIGIN_LIVE,
        }
        # geriye uyumluluk: eski /api/status alanlari (Gorev 001 mirasi)
        if best is not None:
            buf = self.buffers.get(best['nslc'])
            last_seg = buf.segments[-1] if buf and buf.segments else None
            snap.update({'channel': best['nslc'],
                         'start_utc': best.get('last_start_utc'),
                         'end_utc': best.get('last_end_utc'),
                         'end_epoch': UTCDateTime(best['last_end_utc']).timestamp if best.get('last_end_utc') else None,
                         'sample_rate': best.get('sample_rate_observed'),
                         'response_present': best.get('response_present'),
                         'unit': 'counts', 'physical_unit': None,
                         'samples': (last_seg['data'][-400:].tolist() if last_seg is not None else []),
                         'age_seconds': best.get('age_seconds')})
        return snap

    def channel_public(self, nslc):
        ch = self.channels[nslc]
        buf = self.buffers[nslc]
        pub = dict(ch)
        pub['ring_points'] = buf.total_points
        pub['coverage_60s'] = round(buf.coverage(60.0), 4)
        pub['coverage_300s'] = round(buf.coverage(300.0), 4)
        # isaretli dusey hareket icin son gercek ornek (uydurma yok)
        if buf.segments:
            last = buf.segments[-1]
            pub['last_sample'] = float(last['data'][-1])
            pub['last_rate'] = last['rate']
        else:
            pub['last_sample'] = None
        return pub

    def seismogram(self, nslc, seconds, mode='RAW'):
        """Ring buffer'dan gercek segmentler + istenen modda kalibrasyon (Gorev 016)."""
        if nslc not in self.buffers:
            return None
        segs = self.buffers[nslc].read(seconds)
        if mode in ('VELOCITY', 'ACCELERATION', 'DISPLACEMENT'):
            buf = self.buffers[nslc].read_trace(seconds)
            if buf is not None:
                tr = self._trace_from_segment(nslc, buf)
                res = calibrate(tr, self.inventory, mode)
                if res.ok:
                    n_edge = int(res.data.size * config.EDGE_FRACTION)
                    valid = [False] * n_edge + [True] * (res.data.size - 2 * n_edge) + [False] * n_edge
                    return {'nslc': nslc, 'mode': mode, 'unit': res.unit,
                            'data_origin': config.ORIGIN_CALIBRATED,
                            'segments': [{'start': res.start, 'end': res.end,
                                          'data': res.data.tolist(), 'rate': buf['rate'],
                                          'valid': valid, 'npts': int(res.data.size)}],
                            'calibration_meta': {k: str(v) for k, v in res.meta.items() if k != 'valid_mask'},
                            'note': 'kenar bölgeler geçersiz (edge artefakt)'}
                return {'nslc': nslc, 'mode': mode, 'error': res.error,
                        'calibration_unavailable': True,
                        'data_origin': config.ORIGIN_LIVE}
        # RAW / NORMALIZED
        origin = config.ORIGIN_NORMALIZED if mode == 'NORMALIZED' else config.ORIGIN_LIVE
        return {'nslc': nslc, 'mode': mode,
                'unit': 'counts' if mode == 'RAW' else 'relative',
                'data_origin': origin, 'segments': segs,
                'note': 'gap bölgelerinde örnek üretilmez; segmentler gerçek kayıttır'}

    def spectrogram(self, nslc, seconds=120.0):
        """Talep bazli Welch spektrogram (Gorev 017). Tum istasyonlar icin surekli calismaz."""
        from scipy import signal
        buf = self.buffers[nslc].read_trace(seconds) if nslc in self.buffers else None
        if buf is None or buf['data'].size < int(buf['rate'] * 10):
            return {'error': 'yeterli gerçek veri yok'}
        rate = buf['rate']
        nper = int(min(256, max(32, rate * 4)))  # ~4 s pencere
        nover = nper // 2
        f, t, Sxx = signal.spectrogram(buf['data'], fs=rate, nperseg=nper,
                                       noverlap=nover, scaling='density')
        nyq = rate / 2.0
        keep = f <= nyq  # Nyquist ustu gosterilmez
        f, Sxx = f[keep], Sxx[keep]
        # boyut kontrolu (transferi sinirla)
        max_bins = 160
        if Sxx.shape[1] > max_bins:
            step = Sxx.shape[1] // max_bins
            Sxx = Sxx[:, ::step]
            t = t[::step]
        db = 10 * np.log10(np.maximum(Sxx, 1e-30))
        return {'nslc': nslc, 'freqs': f.tolist(), 'times': (t + buf['start']).tolist(),
                'power_db': np.round(db, 2).tolist(), 'nyquist': nyq,
                'window_seconds': round(nper / rate, 2), 'overlap': 0.5,
                'unit_note': 'güç spektral yoğunluğu ham counts üzerinden; mutlak fiziksel birim değil',
                'data_origin': config.ORIGIN_LIVE}

    def quality_events(self, nslc=None, limit=100):
        if nslc:
            rows = self.registry.query('SELECT utc,nslc,code,detail FROM quality_event WHERE nslc=? ORDER BY id DESC LIMIT ?', (nslc, limit))
        else:
            rows = self.registry.query('SELECT utc,nslc,code,detail FROM quality_event ORDER BY id DESC LIMIT ?', (limit,))
        return [{'utc': r[0], 'nslc': r[1], 'code': r[2], 'detail': r[3]} for r in rows]

    def connection_events(self, limit=50):
        rows = self.registry.query('SELECT utc,kind,detail FROM connection_event ORDER BY id DESC LIMIT ?', (limit,))
        return [{'utc': r[0], 'kind': r[1], 'detail': r[2]} for r in rows]

    def latency_all(self):
        out = {}
        for nslc, m in self.latency.items():
            out[nslc] = m.stats()
        return out

    # ---------- yasam dongusu ----------
    def start(self):
        self.system = None
        if config.OFFLINE_MODE:
            self.connection_status = 'OFFLINE_MODE'
            return
        for target in (self._reader_loop, self._calibrator_loop, self._system_loop):
            t = threading.Thread(target=target, daemon=True)
            t.start()
            self.threads.append(t)
        self.poller.start()
        from .earthscope import EarthScopeWSReader
        self.earthscope_reader = EarthScopeWSReader(config.EARTHSCOPE_SUBSCRIPTIONS,
                                                    on_packet=self._process_packet,
                                                    on_event=self._conn_event, stop=self.stop)
        self.earthscope_reader.start()

    def shutdown(self):
        self.stop.set()
        self.client.stop.set()
        self.poller.stop.set()
        for t in self.threads:
            t.join(timeout=10)
        self.registry.close()
