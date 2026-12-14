"""QUAKE19 IGNITION 002 — gecikme olcum motoru (Gorev 007).
Ornek uctan olculen gercek yas; P50/P95/P99/maks + gozlem sayisi + olcum araligi.
Kisa orneklem uzun dönem performans olarak sunulmaz; pencere suresi acik belirtilir.
"""
import time
from collections import deque
from . import config


class LatencyMeter:
    def __init__(self, max_samples=None):
        self.samples = deque(maxlen=max_samples or config.LATENCY_MAX_SAMPLES)
        self.first_seen = None
        self.negative_seen = 0

    def observe(self, age_seconds, now=None):
        now = now or time.time()
        if self.first_seen is None:
            self.first_seen = now
        if age_seconds < 0:
            self.negative_seen += 1  # saat geri/ileri durumu — kayit edilir, gizlenmez
        self.samples.append(age_seconds)

    def stats(self):
        if not self.samples:
            return {'count': 0, 'p50': None, 'p95': None, 'p99': None,
                    'max': None, 'window_seconds': 0.0, 'negative_ages': self.negative_seen}
        s = sorted(self.samples)
        n = len(s)

        def pct(p):
            k = min(n - 1, max(0, int(round((p / 100.0) * (n - 1)))))
            return s[k]
        window = time.time() - self.first_seen if self.first_seen else 0.0
        return {'count': n, 'p50': round(pct(50), 3), 'p95': round(pct(95), 3),
                'p99': round(pct(99), 3), 'max': round(s[-1], 3),
                'window_seconds': round(window, 1), 'negative_ages': self.negative_seen}
