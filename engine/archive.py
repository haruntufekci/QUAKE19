"""QUAKE19 IGNITION 002 — SDS miniSEED arsiv motoru (Gorev 018/019).
SDS standard dizin: YEAR/NET/STA/CHA.D/NET.STA.LOC.CHA.D.YEAR.JJJ
Guvenli yazma, mukerrer engelleme, disk kotasi ve saklama politigi.
Arsiv hatasi canli veri motorunu cokertmez; durum acikca bildirilir.
"""
import hashlib, time, threading
from pathlib import Path
from . import config


class Archive:
    def __init__(self, registry, root=None):
        self.registry = registry
        self.root = Path(root or config.SDS)
        self.lock = threading.Lock()
        self.paused = False
        self.pause_reason = None
        self.written_bytes = 0
        self.error_count = 0
        self._retention_done_day = None

    def _check_disk(self):
        import shutil as _sh
        free = _sh.disk_usage(str(self.root.anchor)).free / (1024 ** 3)
        if free < config.MIN_FREE_DISK_GB:
            self.paused = True
            self.pause_reason = f'Bos disk {free:.1f} GB < minimum {config.MIN_FREE_DISK_GB} GB'
        sds_bytes = sum(f.stat().st_size for f in self.root.rglob('*.D.*') if f.is_file()) if self.root.exists() else 0
        if sds_bytes > config.ARCHIVE_QUOTA_GB * (1024 ** 3):
            self.paused = True
            self.pause_reason = f'SDS kotasi asildi ({sds_bytes / 2**30:.1f} GB / {config.ARCHIVE_QUOTA_GB} GB)'

    def store(self, tr, raw):
        """Trace + ham miniSEED paketini SDS'e yazar. Hata durumunda False dondurur,
        motora yayilmaz. Mukerrer paket atlanir (True doner)."""
        sha = hashlib.sha256(raw).hexdigest()
        if self.registry.packet_seen(sha):
            return True  # mukerrer: sessizce atla (kalite motoru ayri raporlar)
        try:
            with self.lock:
                if self.paused:
                    return False
                self._check_disk()
                if self.paused:
                    return False
                st = tr.stats
                day = st.starttime
                folder = self.root / str(day.year) / st.network / st.station / (st.channel + '.D')
                fname = f'{tr.id}.D.{day.year}.{day.julday:03d}'
                target = folder / fname
                folder.mkdir(parents=True, exist_ok=True)
                with target.open('ab') as f:
                    f.write(raw)
                self.written_bytes += len(raw)
                self.registry.insert_packet(sha, tr.id, str(st.starttime), str(st.endtime),
                                            str(target.relative_to(self.root)), time.time())
            return True
        except Exception as exc:
            self.error_count += 1
            self.pause_reason = f'Arsiv yazma hatasi: {exc}'
            return False

    def retention_cleanup(self):
        """Saklama politigi: RETENTION_DAYS eski gun dizinlerini siler.
        Yalnizca kendi urettigi SDS agacina dokunur; aktif gun dosyasini silmez."""
        import datetime as dt
        today = dt.datetime.now(dt.timezone.utc).toordinal()
        if self._retention_done_day == today:
            return 0
        self._retention_done_day = today
        removed = 0
        try:
            with self.lock:
                if not self.root.exists():
                    return 0
                for year_dir in self.root.iterdir():
                    if not year_dir.is_dir() or not year_dir.name.isdigit():
                        continue
                    for net_dir in year_dir.iterdir():
                        for sta_dir in net_dir.iterdir():
                            for cha_dir in sta_dir.iterdir():
                                for f in cha_dir.glob('*.D.*'):
                                    parts = f.name.split('.')
                                    if len(parts) < 7:
                                        continue
                                    try:
                                        y, j = int(parts[-2]), int(parts[-1])
                                        file_ord = dt.date(y, 1, 1).toordinal() + j - 1
                                    except ValueError:
                                        continue
                                    if today - file_ord > config.RETENTION_DAYS:
                                        f.unlink()
                                        removed += 1
                                if cha_dir.exists() and not any(cha_dir.iterdir()):
                                    cha_dir.rmdir()
        except Exception as exc:
            self.pause_reason = f'Temizlik hatasi: {exc}'
        return removed

    def summary(self):
        import shutil as _sh
        total = 0
        files = 0
        days = set()
        if self.root.exists():
            for f in self.root.rglob('*.D.*'):
                if f.is_file():
                    total += f.stat().st_size
                    files += 1
                    parts = f.name.split('.')
                    if len(parts) >= 7:
                        days.add(f'{parts[-2]}.{parts[-1]}')
        free = _sh.disk_usage(str(self.root.anchor)).free / (1024 ** 3)
        return {'paused': self.paused, 'pause_reason': self.pause_reason,
                'total_mb': round(total / 2 ** 20, 2), 'files': files,
                'days': sorted(days), 'disk_free_gb': round(free, 2),
                'quota_gb': config.ARCHIVE_QUOTA_GB,
                'retention_days': config.RETENTION_DAYS,
                'written_bytes_session': self.written_bytes,
                'archive_errors': self.error_count}
