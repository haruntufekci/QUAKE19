"""QUAKE19 IGNITION 002 — fiziksel kalibrasyon motoru (Gorev 008/009).
StationXML response zinciri ile ham counts -> fiziksel birim donusumu.
Modlar: RAW(A), DISPLACEMENT(B), VELOCITY(C), ACCELERATION(D), NORMALIZED(E).
Response yoksa CALIBRATION_UNAVAILABLE: ham counts gosterilir, fiziksel deger uretilmez.
Kenar artefaktlari: pencerenin EDGE_FRACTION kadar bas/son kismi gecersiz isaretlenir.
Referanslar: StationXML response (docs.fdsn.org), ObsPy remove_response,
USGS groundmotion-processing manual.
"""
import time
import numpy as np
from . import config

# ObsPy remove_response output kodlari
_OBSPY_OUTPUT = {'DISPLACEMENT': 'DISP', 'VELOCITY': 'VEL', 'ACCELERATION': 'ACC'}
UNITS = {'DISPLACEMENT': 'm', 'VELOCITY': 'm/s', 'ACCELERATION': 'm/s^2',
         'RAW': 'counts', 'NORMALIZED': 'relative'}


class CalibrationResult:
    def __init__(self, ok, mode=None, unit=None, data=None, start=None, end=None,
                 meta=None, error=None):
        self.ok = ok
        self.mode = mode
        self.unit = unit
        self.data = data            # ndarray ya da None
        self.start = start
        self.end = end
        self.meta = meta or {}
        self.error = error

    def to_dict(self):
        return {'ok': self.ok, 'mode': self.mode, 'unit': self.unit,
                'start': self.start, 'end': self.end, 'meta': self.meta,
                'error': self.error}


def response_epoch_ok(inventory, tr):
    """Trace'in zaman araligi icin gecerli tek bir response epoch'u var mi?"""
    selected = inventory.select(network=tr.stats.network, station=tr.stats.station,
                                location=tr.stats.location, channel=tr.stats.channel,
                                starttime=tr.stats.starttime, endtime=tr.stats.endtime)
    matches = [c for n in selected for s in n for c in s
               if c.start_date <= tr.stats.starttime
               and (c.end_date is None or c.end_date >= tr.stats.endtime)]
    if len(matches) != 1:
        return None
    c = matches[0]
    if not (c.response and c.response.instrument_sensitivity):
        return None
    return c


def calibrate(tr, inventory, mode):
    """Ham counts Trace'i istenen moda cevirir. KalibrasyonResult dondurur.
    Fiziksel modlar response epoch dogrulamasi ister; yoksa CALIBRATION_UNAVAILABLE."""
    from obspy import Trace
    if mode == 'RAW':
        return CalibrationResult(True, 'RAW', UNITS['RAW'], np.asarray(tr.data, dtype=np.float64),
                                 tr.stats.starttime.timestamp, tr.stats.endtime.timestamp,
                                 {'origin': config.ORIGIN_LIVE})
    if mode == 'NORMALIZED':
        arr = np.asarray(tr.data, dtype=np.float64)
        peak = float(np.abs(arr).max()) if arr.size else 0.0
        if peak == 0.0 or not np.isfinite(peak):
            return CalibrationResult(True, 'NORMALIZED', UNITS['NORMALIZED'], arr,
                                      tr.stats.starttime.timestamp, tr.stats.endtime.timestamp,
                                      {'origin': config.ORIGIN_NORMALIZED,
                                       'note': 'goreli genlik; fiziksel olcum degildir', 'peak_counts': peak})
        return CalibrationResult(True, 'NORMALIZED', UNITS['NORMALIZED'], arr / peak,
                                  tr.stats.starttime.timestamp, tr.stats.endtime.timestamp,
                                  {'origin': config.ORIGIN_NORMALIZED,
                                   'note': 'goreli genlik; fiziksel olcum degildir', 'peak_counts': peak})
    if mode not in _OBSPY_OUTPUT:
        return CalibrationResult(False, mode, None, None, None, None, None, f'Bilinmeyen mod: {mode}')
    chan = response_epoch_ok(inventory, tr)
    if chan is None:
        return CalibrationResult(False, mode, None, None, None, None, None,
                                 'CALIBRATION_UNAVAILABLE: gecerli response epoch yok')
    rate = float(tr.stats.sampling_rate)
    pre = config.PREFILT.get(rate, (0.05, 0.1, rate * 0.4, rate * 0.45))
    t0 = time.monotonic()
    try:
        out = tr.copy()
        out.data = np.asarray(out.data, dtype=np.float64)
        out.remove_response(inventory=inventory, output=_OBSPY_OUTPUT[mode],
                            pre_filt=pre, water_level=config.WATER_LEVEL, taper=False,
                            plot=False)
        dur = time.monotonic() - t0
        sens = chan.response.instrument_sensitivity
        n_edge = int(out.data.size * config.EDGE_FRACTION)
        valid = np.zeros(out.data.size, dtype=bool)
        if valid.size:
            valid[n_edge:valid.size - n_edge if n_edge else valid.size] = True
        return CalibrationResult(
            True, mode, UNITS[mode], np.asarray(out.data, dtype=np.float64),
            out.stats.starttime.timestamp, out.stats.endtime.timestamp,
            {'origin': config.ORIGIN_CALIBRATED,
             'response_stage0_sensitivity': sens.value,
             'response_input_units': sens.input_units,
             'pre_filt': list(pre), 'water_level': config.WATER_LEVEL,
             'edge_fraction': config.EDGE_FRACTION,
             'valid_mask': valid, 'processing_seconds': round(dur, 4),
             'channel_epoch': str(chan.start_date)})
    except Exception as exc:
        return CalibrationResult(False, mode, None, None, None, None, None, f'kalibrasyon hatasi: {exc}')


def window_metrics(result):
    """Kalibre edilmis pencere icinden (kenarlar haric) tepe degerler.
    Pencere bazli degerlerdir; tamamlanmis deprem olayinin nihai degeri degildir."""
    if not result or not result.ok or result.data is None or result.data.size == 0:
        return None
    arr = np.asarray(result.data)
    valid = result.meta.get('valid_mask')
    if valid is not None and valid.any():
        arr_v = arr[valid]
    else:
        arr_v = arr
    if arr_v.size == 0:
        return None
    return {'unit': result.unit, 'window_start': result.start, 'window_end': result.end,
            'window_peak': float(np.abs(arr_v).max()),
            'window_rms': float(np.sqrt(np.mean(arr_v ** 2))),
            'note': 'pencere bazlı tepe değer; tamamlanmış olayın nihai değeri değildir'}
