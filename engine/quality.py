"""QUAKE19 IGNITION 002 — sismik veri kalite motoru (Gorev 011).
Her sorun ayri kodla kaydedilir; kanal bazli degerlendirme yapilir.
Yontem referanslari: seiscomp scqc, EarthScope Mustang, ORFEUS Wfcatalog.
"""
import math
import numpy as np
from . import config

# Kalite kodlari
Q_GAP = 'Q_GAP'                     # beklenen ornek araligindan buyuk bosluk
Q_OVERLAP = 'Q_OVERLAP'             # onceki kayitla cakisma
Q_DUPLICATE = 'Q_DUPLICATE'         # ayni zaman aralinin tekrari
Q_OUT_OF_ORDER = 'Q_OUT_OF_ORDER'   # zaman sirasi bozuk paket
Q_FLATLINE = 'Q_FLATLINE'           # degisim yok
Q_ZERO_FILL = 'Q_ZERO_FILL'         # tamamen sifir
Q_CLIPPING = 'Q_CLIPPING'           # doygunluk sinirina temas
Q_SPIKE = 'Q_SPIKE'                 # aykiri sivri
Q_DC_OFFSET = 'Q_DC_OFFSET'         # kalici DC kaymasi
Q_RATE_CHANGE = 'Q_RATE_CHANGE'     # ornekleme hizi degisimi
Q_METADATA_MISMATCH = 'Q_METADATA_MISMATCH'
Q_FUTURE_TIME = 'Q_FUTURE_TIME'     # ornek zamani simdiden ileride (saat hatasi)
Q_NAN = 'Q_NAN'                     # NaN
Q_INF = 'Q_INF'                     # sonsuz
Q_STALE_DATA = 'Q_STALE_DATA'       # cok eski veri canli olarak geldi

INT32_FULLSCALE = 2.0 ** 31


class ChannelQualityState:
    """Bir kanalin ardışık paket durumu — paketler arasi kontroller icin."""
    def __init__(self):
        self.prev_start = None
        self.prev_end = None
        self.prev_rate = None


def check_packet(state, start, end, rate, data, nslc):
    """Paket bazli kalite kontrolu. (event_kodu, detay) listesi dondurur.
    `state`: ChannelQualityState (guncellenir)."""
    events = []
    now = __import__('time').time()
    arr = np.asarray(data)

    if end > now + config.FUTURE_TOLERANCE:
        events.append((Q_FUTURE_TIME, f'ornek ucu simdiden {end - now:.1f} s ileride'))
    if rate <= 0 or not math.isfinite(rate):
        events.append((Q_RATE_CHANGE, f'gecersiz oran {rate}'))
        return events

    if state.prev_end is not None:
        period = 1.0 / rate
        if start < state.prev_start - 0.5:
            events.append((Q_OUT_OF_ORDER, f'start {start:.2f} < onceki start {state.prev_start:.2f}'))
        elif abs(start - state.prev_start) < 0.5 * period and abs(end - state.prev_end) < 0.5 * period:
            events.append((Q_DUPLICATE, 'zaman araligi tekrari'))
        elif start < state.prev_end - 0.5 * period:
            events.append((Q_OVERLAP, f'cakisma {state.prev_end - start:.3f} s'))
        elif start > state.prev_end + 1.5 * period:
            events.append((Q_GAP, f'bosluk {start - state.prev_end:.2f} s'))
        if state.prev_rate and abs(rate - state.prev_rate) > 1e-9:
            events.append((Q_RATE_CHANGE, f'{state.prev_rate} -> {rate} Hz'))
    if arr.size:
        if np.isnan(arr).any(): events.append((Q_NAN, 'NaN ornek'))
        if np.isinf(arr).any(): events.append((Q_INF, 'sonsuz ornek'))
        finite = arr[np.isfinite(arr)]
        if finite.size:
            if finite.std() == config.FLATLINE_TOL and np.all(finite == finite.flat[0]):
                if finite.flat[0] == 0:
                    events.append((Q_ZERO_FILL, 'tum ornekler 0'))
                else:
                    events.append((Q_FLATLINE, 'sabit deger'))
            peak = float(np.abs(finite).max())
            if peak >= config.CLIP_RATIO * INT32_FULLSCALE:
                events.append((Q_CLIPPING, f'tepen {peak:.3e} counts (doygunluk siniri)'))
            med = float(np.median(finite)); mad = float(np.median(np.abs(finite - med))) or 1.0
            if float(np.abs(finite - med).max()) > config.SPIKE_FACTOR * mad and finite.std() > 0:
                events.append((Q_SPIKE, 'aykiri tepe (medyan-MAD kistası)'))
            rng = float(finite.max() - finite.min())
            if rng > 0 and abs(float(finite.mean())) > config.DC_RATIO * rng:
                events.append((Q_DC_OFFSET, f'ortalama {finite.mean():.1f} counts'))

    state.prev_start, state.prev_end, state.prev_rate = start, end, rate
    return events


def channel_status(age_seconds, has_data, subscribed, quality_flags, connected, delayed_feed=False):
    """Kanal durumu makinesi (Gorev 011 durum listesi).
    delayed_feed: gecikmeli arsiv akisi (or. Kandilli dataselect ~10 dk) — ASLA LIVE olmaz."""
    if not connected:
        return 'DISCONNECTED'
    if not has_data:
        return 'METADATA_ONLY' if subscribed else 'UNKNOWN'
    if age_seconds is None:
        return 'UNKNOWN'
    if delayed_feed:
        return 'STALE' if age_seconds > 1800 else 'DELAYED'
    if age_seconds > config.DELAYED_AFTER:
        return 'STALE'
    if age_seconds > config.LIVE_AFTER:
        return 'DELAYED'
    if any(f in quality_flags for f in (Q_NAN, Q_INF, Q_METADATA_MISMATCH, Q_FUTURE_TIME)):
        return 'DEGRADED'
    return 'LIVE'
