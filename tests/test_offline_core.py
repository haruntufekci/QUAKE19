"""QUAKE19 — Offline Core Verification Suite (no live network required)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import config, quality as q
from engine.latency import LatencyMeter
from engine.motion import MotionDetector
from engine.registry import Registry
from engine.ringbuffer import ChannelBuffer
from scripts.generate_synthetic_demo import generate_demo


def test_quality_flags_gap_overlap_duplicate_and_out_of_order():
    st = q.ChannelQualityState()
    base = np.sin(np.linspace(0, 10, 200)) * 100.0
    assert q.check_packet(st, 1000.0, 1010.0, 20.0, base, 'XX.TST..BHZ') == []

    # Gap
    ev_gap = q.check_packet(st, 1015.0, 1025.0, 20.0, base, 'XX.TST..BHZ')
    assert any(code == q.Q_GAP for code, _ in ev_gap)

    # Overlap
    ev_ov = q.check_packet(st, 1023.0, 1033.0, 20.0, base, 'XX.TST..BHZ')
    assert any(code == q.Q_OVERLAP for code, _ in ev_ov)

    # Duplicate
    ev_dup = q.check_packet(st, 1023.0, 1033.0, 20.0, base, 'XX.TST..BHZ')
    assert any(code == q.Q_DUPLICATE for code, _ in ev_dup)

    # Out-of-order
    ev_ooo = q.check_packet(st, 900.0, 910.0, 20.0, base, 'XX.TST..BHZ')
    assert any(code == q.Q_OUT_OF_ORDER for code, _ in ev_ooo)


def test_quality_flags_signal_anomalies():
    # Zero fill
    st = q.ChannelQualityState()
    ev = q.check_packet(st, 1000.0, 1010.0, 20.0, np.zeros(200), 'XX.TST..BHZ')
    assert any(code == q.Q_ZERO_FILL for code, _ in ev)

    # NaN
    st2 = q.ChannelQualityState()
    arr = np.ones(200)
    arr[5] = np.nan
    ev2 = q.check_packet(st2, 1000.0, 1010.0, 20.0, arr, 'XX.TST..BHZ')
    assert any(code == q.Q_NAN for code, _ in ev2)


def test_ringbuffer_and_latency_meter():
    import time
    now = time.time()
    rb = ChannelBuffer(max_seconds=60.0, max_points=5000)
    rb.append(now - 20.0, now - 10.0, np.ones(200), 20.0)
    rb.append(now - 10.0, now, np.ones(200) * 2.0, 20.0)
    assert rb.total_points == 400
    assert rb.last_end == pytest.approx(now, abs=1e-6)
    assert 0.30 <= rb.coverage(60.0) <= 0.36

    lm = LatencyMeter(max_samples=100)
    for v in (1.0, 2.0, 3.0, 4.0, 10.0):
        lm.observe(v, now=1000.0)
    stats = lm.stats()
    assert stats['p50'] == pytest.approx(3.0, abs=0.5)
    assert stats['p95'] >= stats['p50']


def test_motion_detector_triggers_on_synthetic_pulse():
    md = MotionDetector()
    rate = 20.0
    rng = np.random.default_rng(42)
    quiet = rng.normal(0.0, 2.0, size=600)
    assert md.feed(1000.0, 1030.0, quiet, rate) is None
    pulse_1s = np.sin(np.linspace(0, 6.0, 20)) * 500.0
    trig = md.feed(1030.0, 1031.0, pulse_1s, rate)
    assert trig is not None
    assert trig['classification'] == 'UNCLASSIFIED_MOTION'


def test_synthetic_demo_generator_is_isolated(tmp_path):
    manifest = generate_demo(out_dir=tmp_path)
    assert manifest['data_origin'] == config.ORIGIN_SYNTHETIC
    assert len(manifest['records']) == 2
    for rec in manifest['records']:
        assert rec['data_origin'] == config.ORIGIN_SYNTHETIC
        assert rec['sta_lta_triggered'] is True
    assert (tmp_path / 'demo_manifest.json').exists()


def test_registry_isolated_sqlite(tmp_path):
    reg = Registry(db_path=tmp_path / 'test_registry.sqlite')
    sid = reg.create_replay_session('XX.SYN1.00.BHZ', '2026-01-01T00:00:00Z', '2026-01-01T00:02:00Z', 10.0)
    assert sid >= 1
    reg.close()


def test_fastapi_offline_endpoints():
    os.environ['QUAKE19_OFFLINE'] = '1'
    os.environ['QUAKE19_ENABLE_WEATHER'] = '0'
    config.OFFLINE_MODE = True
    config.ENABLE_WEATHER = False

    from fastapi.testclient import TestClient
    import app as app_mod

    with TestClient(app_mod.app) as client:
        r_home = client.get('/')
        assert r_home.status_code == 200
        assert 'QUAKE19' in r_home.text

        r_status = client.get('/api/status')
        assert r_status.status_code == 200
        assert r_status.json()['data_origin'] == config.ORIGIN_LIVE

        r_inv = client.get('/api/inventory')
        assert r_inv.status_code == 200
        assert r_inv.json()['summary']['stations_in_turkey'] == 258

        r_hist = client.get('/api/historical/events')
        assert r_hist.status_code == 200
        assert len(r_hist.json()['events']) >= 4

        r_weather = client.get('/api/weather')
        assert r_weather.status_code == 200
        assert r_weather.json().get('disabled') is True
