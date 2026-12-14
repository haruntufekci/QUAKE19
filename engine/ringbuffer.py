"""QUAKE19 IGNITION 002 — kanal bazli segment ring buffer.
Bosluklar (gap) ornek uydurmadan korunur: sureksizlik yeni segment olarak tutulur.
"""
import time
from collections import deque
import numpy as np
from . import config


class ChannelBuffer:
    def __init__(self, max_seconds=None, max_points=None):
        self.max_seconds = max_seconds or config.RING_SECONDS
        self.max_points = max_points or config.RING_MAX_POINTS
        # segment: dict(start=float_epoch, end=float_epoch, data=np.ndarray, rate=float)
        self.segments = deque()
        self._total_points = 0

    def append(self, start, end, data, rate):
        """Paketi ekler. Onceki segmentle surekli ise birlestirir, degilse yeni segment."""
        data = np.asarray(data, dtype=np.float64)
        if data.size == 0:
            return
        tol = 1.5 / rate
        if self.segments:
            last = self.segments[-1]
            if abs(start - last['end']) <= tol and abs(rate - last['rate']) < 1e-9:
                last['data'] = np.concatenate([last['data'], data])
                last['end'] = end
                self._total_points += data.size
                self._trim()
                return
        self.segments.append({'start': start, 'end': end, 'data': data, 'rate': rate})
        self._total_points += data.size
        self._trim()

    def _trim(self):
        now = time.time()
        horizon = now - self.max_seconds
        while len(self.segments) > 1:
            first = self.segments[0]
            if first['end'] < horizon:
                self._total_points -= first['data'].size
                self.segments.popleft()
            else:
                break
        while self._total_points > self.max_points and len(self.segments) > 1:
            first = self.segments.popleft()
            self._total_points -= first['data'].size

    def read(self, seconds):
        """Son `seconds` saniyelik gercek segmentleri dondurur (liste).
        Boslukta ornek uretilmez; segmentler ayri doner."""
        now = time.time()
        horizon = now - seconds
        out = []
        for seg in self.segments:
            if seg['end'] < horizon:
                continue
            s, e, d = seg['start'], seg['end'], seg['data']
            if seg['start'] < horizon:  # pencere dilimle (yalnizca bas kismi)
                skip = int((horizon - s) * seg['rate'])
                if skip > 0 and skip < d.size:
                    d = d[skip:]; s = s + skip / seg['rate']
                elif skip >= d.size:
                    continue
            out.append({'start': s, 'end': e, 'data': d.tolist(), 'rate': seg['rate'],
                        'npts': int(d.size)})
        return out

    def read_trace(self, seconds):
        """Kalibrasyon icin son segmenti ndarray olarak dondurur (ya da None)."""
        now = time.time()
        horizon = now - seconds
        best = None
        for seg in self.segments:
            if seg['end'] >= horizon and (best is None or seg['end'] > best['end']):
                best = seg
        return best

    def coverage(self, seconds):
        """Son N saniyede gercek veri kapsamisi (0..1) — bosluk orani degil, doluluk."""
        now = time.time()
        horizon = now - seconds
        covered = 0.0
        for seg in self.segments:
            a, b = max(seg['start'], horizon), seg['end']
            if b > a:
                covered += b - a
        return min(1.0, covered / seconds)

    @property
    def last_end(self):
        return self.segments[-1]['end'] if self.segments else None

    @property
    def total_points(self):
        return self._total_points
