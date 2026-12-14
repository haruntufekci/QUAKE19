"""QUAKE19 IGNITION 002 — sismik hareket algilama (STA/LTA).
Klasik kisa/uzun pencere genlik orani. Bu bir DEPREM SINIFLANDIRICISI DEGILDIR:
yalnizca "olaganin uzerinde sismik hareket" olayini isaretler; patlatma, deprem,
gurultu ayrimi ileri asama (DETECTOR) isidir.
Parametreler: STA 1 s, LTA 30 s, esik 5.0, dead time 15 s, min LTA 10 s.
"""
import time
from collections import deque
import numpy as np

STA_SECONDS = 1.0
LTA_SECONDS = 30.0
THRESHOLD = 5.0
DEAD_TIME = 15.0
MIN_LTA_SECONDS = 10.0


class MotionDetector:
    def __init__(self):
        self.data = deque()
        self.rate = None
        self.last_end = None
        self.last_event = 0.0
        self.max_points = 0

    def _reset_for_rate(self, rate):
        self.rate = rate
        self.max_points = int((LTA_SECONDS + 5) * rate)
        self.data.clear()

    def feed(self, start, end, data, rate):
        """Yeni paket besler. Tetiklenirse olay sozlugu, aksi halde None dondurur."""
        if self.rate is None or abs(rate - self.rate) > 1e-9:
            self._reset_for_rate(rate)
        if self.last_end is not None and start - self.last_end > 2.0 / rate:
            self.data.clear()  # veri kopuklugu: eski genlikle kiyaslama yapma
        arr = np.asarray(data, dtype=np.float64)
        for v in arr:
            self.data.append(v)
        while len(self.data) > self.max_points:
            self.data.popleft()
        self.last_end = end
        now = time.time()
        n_lta = int(LTA_SECONDS * rate)
        n_sta = int(STA_SECONDS * rate)
        if len(self.data) < int(MIN_LTA_SECONDS * rate) or len(self.data) < n_sta + 1:
            return None
        if now - self.last_event < DEAD_TIME:
            return None
        tail = np.fromiter(self.data, dtype=np.float64, count=len(self.data))
        lta_window = tail[-min(n_lta, len(tail)):]
        sta_window = tail[-n_sta:]
        lta = float(np.sqrt(np.mean(lta_window ** 2)))
        sta = float(np.sqrt(np.mean(sta_window ** 2)))
        if lta <= 0:
            return None
        ratio = sta / lta
        if ratio >= THRESHOLD:
            self.last_event = now
            return {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'sample_end_utc': str(end),
                    'sta_lta': round(ratio, 2),
                    'peak_counts': float(np.abs(sta_window).max()),
                    'rms_counts': round(sta, 2),
                    'method': 'STA/LTA (1s/30s, esik 5.0)',
                    'classification': 'UNCLASSIFIED_MOTION',
                    'note': 'sismik hareket algilandi; deprem/patlatma/gurultu ayrimi yapilmadi'}
        return None
