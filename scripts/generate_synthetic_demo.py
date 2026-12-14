"""QUAKE19 — Deterministic Offline Synthetic Demo & Verification Generator.

Generates original synthetic multi-station miniSEED waveforms tagged strictly
with `SYNTHETIC_TEST` provenance under `data/demo/` (never touching `data/SDS/`
or live SQLite state). Requires zero internet connectivity and bundles zero
third-party waveforms.

Usage:
    python scripts/generate_synthetic_demo.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from obspy import Stream, Trace, UTCDateTime

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import config, quality as q
from engine.motion import MotionDetector


def _synth_waveform(npts: int, rate: float, p_arrival_s: float, s_arrival_s: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(npts, dtype=np.float64) / rate
    # Background microseism + white noise (counts)
    sig = 12.0 * np.sin(2.0 * np.pi * 0.25 * t) + rng.normal(0.0, 4.0, size=npts)
    # Synthetic P-wave packet
    p_env = np.where(t >= p_arrival_s, np.exp(-(t - p_arrival_s) / 3.5), 0.0)
    sig += 260.0 * p_env * np.sin(2.0 * np.pi * 2.2 * np.maximum(0.0, t - p_arrival_s))
    # Synthetic S-wave packet (larger amplitude, lower dominant frequency)
    s_env = np.where(t >= s_arrival_s, np.exp(-(t - s_arrival_s) / 7.0), 0.0)
    sig += 750.0 * s_env * np.sin(2.0 * np.pi * 1.1 * np.maximum(0.0, t - s_arrival_s))
    return np.round(sig).astype(np.int32)


def generate_demo(out_dir: Path | None = None) -> dict:
    demo_dir = Path(out_dir or (config.DATA / 'demo'))
    demo_dir.mkdir(parents=True, exist_ok=True)

    t0 = UTCDateTime('2026-01-01T00:00:00Z')
    duration_s = 120.0
    stations = [
        ('XX', 'SYN1', '00', 'BHZ', 20.0, 25.0, 38.0, 1901),
        ('XX', 'SYN2', '00', 'HHZ', 50.0, 31.0, 49.0, 1902),
    ]

    records = []
    for net, sta, loc, cha, rate, p_s, s_s, seed in stations:
        npts = int(duration_s * rate)
        data = _synth_waveform(npts, rate, p_s, s_s, seed)
        tr = Trace(data=data, header={
            'network': net,
            'station': sta,
            'location': loc,
            'channel': cha,
            'sampling_rate': rate,
            'starttime': t0,
        })
        nslc = f'{net}.{sta}.{loc}.{cha}'
        mseed_path = demo_dir / f'{nslc}.synthetic.mseed'
        Stream([tr]).write(str(mseed_path), format='MSEED')
        sha = hashlib.sha256(mseed_path.read_bytes()).hexdigest()

        # Run offline quality & STA/LTA verification on generated trace
        qstate = q.ChannelQualityState()
        q_events = q.check_packet(qstate, tr.stats.starttime.timestamp,
                                  tr.stats.endtime.timestamp, rate, tr.data, nslc)
        md = MotionDetector()
        trig = None
        step = max(1, int(rate))
        t_start = tr.stats.starttime.timestamp
        for idx in range(0, len(tr.data), step):
            chunk = tr.data[idx:idx + step]
            c_start = t_start + idx / rate
            c_end = c_start + len(chunk) / rate
            res = md.feed(c_start, c_end, chunk, rate)
            if res is not None:
                trig = res
                break

        rel_file = str(mseed_path.relative_to(ROOT)) if mseed_path.is_relative_to(ROOT) else str(mseed_path)
        records.append({
            'nslc': nslc,
            'utc_start': str(tr.stats.starttime),
            'utc_end': str(tr.stats.endtime),
            'sampling_rate': rate,
            'npts': npts,
            'file': rel_file,
            'sha256': sha,
            'data_origin': config.ORIGIN_SYNTHETIC,
            'quality_flags': [c for c, _ in q_events],
            'sta_lta_triggered': trig is not None,
        })

    manifest = {
        'title': 'QUAKE19 Deterministic Synthetic Demo Dataset',
        'data_origin': config.ORIGIN_SYNTHETIC,
        'disclaimer': 'Synthetic waveform for offline verification and replay demo only; NOT a real earthquake recording.',
        'event': {
            'key': 'synthetic_demo_001',
            'utc': str(t0 + 20.0),
            'mag': None,
            'note': 'SYNTHETIC_TEST only',
        },
        'records': records,
    }
    manifest_path = demo_dir / 'demo_manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


if __name__ == '__main__':
    result = generate_demo()
    print(f"Generated {len(result['records'])} synthetic demo traces under data/demo/ (origin={result['data_origin']}):")
    for rec in result['records']:
        print(f"  - {rec['nslc']} ({rec['sampling_rate']} Hz, {rec['npts']} pts) "
              f"sha256={rec['sha256'][:12]}... flags={rec['quality_flags']} triggered={rec['sta_lta_triggered']}")
