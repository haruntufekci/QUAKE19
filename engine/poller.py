"""QUAKE19 IGNITION 003 — gecikmeli arsiv akisi (Kandilli EIDA dataselect).
Corum pilotu: KO.CORM ve KO.OSMA HHZ, ~10 dk gecikmeli GERCEK veri.
Bu CANLI SeedLink DEGILDIR. Kanal durumu her zaman DELAYED kalir (asla LIVE degil);
veri kokeni ARCHIVE_OBSERVED olarak isaretlenir (Gorev 021).
"""
import io, time, threading, urllib.request, urllib.error
from obspy import read, UTCDateTime
from . import config


class ArchivePoller:
    def __init__(self, engine, targets=None, lag=None, interval=None):
        self.engine = engine
        self.targets = targets or config.POLLER_TARGETS
        self.lag = lag or config.POLLER_LAG
        self.interval = interval or config.POLLER_INTERVAL
        self.stop = threading.Event()
        self.last_end = {}
        self.errors = {}
        self.requests = 0
        self.received = 0

    def _fetch(self, nslc, start, end):
        net, sta, loc, cha = nslc.split('.')
        url = (f'{config.POLLER_BASE}/fdsnws/dataselect/1/query?net={net}&sta={sta}'
               f'&loc={loc or "*"}&cha={cha}'
               f'&start={UTCDateTime(start).strftime("%Y-%m-%dT%H:%M:%S")}'
               f'&end={UTCDateTime(end).strftime("%Y-%m-%dT%H:%M:%S")}')
        req = urllib.request.Request(url, headers={'User-Agent': 'QUAKE19-ignition003'})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()

    def poll_once(self, nslc):
        now = time.time()
        end = now - self.lag
        start = self.last_end.get(nslc, end - 720)  # ilk turda son 12 dk
        start = max(start, end - 720)
        if end - start < 5:
            return 0
        self.requests += 1
        try:
            raw = self._fetch(nslc, start, end)
        except Exception as exc:
            self.errors[nslc] = str(exc)
            return 0
        if not raw:
            self.last_end[nslc] = end
            return 0
        try:
            st = read(io.BytesIO(raw))
            n = 0
            for tr in st:
                tr.trim(UTCDateTime(start), UTCDateTime(end))
                if tr.stats.npts <= 0:
                    continue
                self.engine.ingest_trace(tr, raw, origin=config.ORIGIN_ARCHIVE, delayed=True)
                n += tr.stats.npts
            self.last_end[nslc] = end
            self.received += n
            self.errors.pop(nslc, None)
            return n
        except Exception as exc:
            self.errors[nslc] = f'parse: {exc}'
            return 0

    def run(self):
        while not self.stop.is_set():
            for nslc in self.targets:
                if self.stop.is_set():
                    break
                try:
                    self.poll_once(nslc)
                except Exception as exc:
                    self.errors[nslc] = str(exc)
            self.stop.wait(self.interval)

    def status(self):
        return {'targets': list(self.targets), 'lag_seconds': self.lag,
                'interval_seconds': self.interval, 'requests': self.requests,
                'samples_received': self.received, 'errors': dict(self.errors),
                'last_end': {k: str(UTCDateTime(v)) for k, v in self.last_end.items()},
                'note': 'Gecikmeli arsiv akisi (Kandilli EIDA dataselect); CANLI degildir.'}

    def start(self):
        t = threading.Thread(target=self.run, daemon=True)
        t.start()
        return t
