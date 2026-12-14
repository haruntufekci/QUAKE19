# QUAKE19 — Open Seismic Science

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB.svg)](pyproject.toml)
[![Platform](https://img.shields.io/badge/Verified_OS-Windows_CPU-0078D6.svg)](QUICKSTART.md)

**An open-source, lightweight platform for real-time seismic observation, physical signal analysis, and reproducible scientific research.**

[Türkçe Dokümantasyon (README.tr.md)](README.tr.md) · [Architecture](ARCHITECTURE.md) · [Quickstart](QUICKSTART.md) · [Data Sources & Licenses](DATA_SOURCES.md) · [Roadmap](ROADMAP.md)

---

> [!IMPORTANT]
> **Scientific Scope & Safety Disclaimer**
> QUAKE19 is an open-source seismic observation and scientific research platform. It is **NOT** a deterministic earthquake prediction system, **NOT** an official earthquake early-warning (EEW) system, and provides **NO** life-safety or emergency-response guarantee. Window-based ground-motion metrics are not final official event magnitudes or intensities.

## Overview

QUAKE19 brings together multi-protocol seismic waveform ingestion, automated StationXML instrument-response calibration, real-time signal quality auditing, SDS miniSEED archiving, and synchronized multi-station historical earthquake replay inside a single-process Python + FastAPI + MapLibre GL JS cockpit (`3,518` lines of core code).

![QUAKE19 Live Seismic Observation Cockpit](docs/screenshots/cockpit_live_map.png)

*Live observation cockpit: multi-provider station status (GEOFON, EarthScope, KOERI delayed archive), province/district administrative boundaries, real-time latency/quality indicators, and recent regional seismicity.*

![QUAKE19 Signed Vertical Motion and Multi-Station Historical Replay](docs/screenshots/historical_replay_and_inventory.png)

*National station inventory (258 metadata stations in Türkiye), signed vertical motion layer, and synchronized multi-station historical replay panel.*

## Key Technical Contributions

1. **Strict Epistemic Data-Provenance Isolation:** Every stream, derived metric, and replay frame carries an explicit provenance tag (`LIVE_OBSERVED`, `ARCHIVE_OBSERVED`, `CALIBRATED_DERIVED`, `REPLAY_OBSERVED`, `SYNTHETIC_TEST`, `METADATA_ONLY`, `UNKNOWN`). Synthetic calibration tests and delayed archive feeds are never mixed with or presented as live physical observations.
2. **Hybrid Multi-Protocol Seismic Ingestion:**
   - **GEOFON (`GE`) TCP SeedLink** (`geofon.gfz.de:18000`) for live broadband/short-period channels.
   - **EarthScope (`IU`) WebSocket SeedLink** (`wss://rtserve.earthscope.org/seedlink`, SLPROTO 3.1) for environments where outbound TCP 18000 is blocked.
   - **KOERI / EIDA (`KO`) Delayed FDSN Dataselect Poller** (`eida.koeri.boun.edu.tr`) with empirically measured archive lag (`7.3–7.9 min`; conservative `8 min` safety margin).
3. **Response-Epoch-Checked Physical Calibration:** Automated deconvolution to physical units (`m/s`, `m/s²`, `m`) using StationXML response epochs, edge-artifact trimming, water-level stabilization, and sampling-rate-aware pre-filtering.
4. **Real-Time Signal Quality Auditing:** Automated packet-level detection of gaps, overlaps, duplicates, out-of-order packets, clipping, flatlines, zero-fills, spikes, DC offset, NaN/Inf, and sample-rate mismatches.
5. **Reproducible Synthetic Demo & Historical Replay:** Built-in deterministic synthetic waveform generator for offline calibration/replay verification, plus synchronized multi-station UTC replay (0.5×–60×) for major earthquakes such as the 2023-02-06 M7.8 Pazarcık event.

## Architecture at a Glance

```mermaid
flowchart LR
    subgraph Providers["External Seismic Providers (User-Fetched)"]
        GE["GEOFON TCP SeedLink\n(GE Network)"]
        IU["EarthScope WS SeedLink\n(IU.ANTO)"]
        KO["KOERI EIDA FDSNWS\n(KO Delayed Archive)"]
    end

    subgraph Engine["QUAKE19 Python Engine (Single Process)"]
        ING["Ingestion & Quality Auditor\n(seedlink / earthscope / poller / quality)"]
        RB["Ring Buffer (600s)\n+ Latency Meter"]
        CAL["Response Calibration\n(ObsPy StationXML -> m/s, m/s², m)"]
        SDS["Local SDS MiniSEED Archive\n+ SQLite Registry"]
        REP["Deterministic & Historical\nMulti-Station Replay"]
    end

    subgraph UI["Local Web Cockpit (127.0.0.1:8719)"]
        API["FastAPI REST (27 endpoints)\n+ WebSocket (/ws)"]
        MAP["MapLibre GL JS Cockpit\nSeismogram · Spectrogram · Replay"]
    end

    GE --> ING
    IU --> ING
    KO --> ING
    ING --> RB
    ING --> SDS
    RB --> CAL
    SDS --> REP
    RB --> API
    CAL --> API
    REP --> API
    API --> MAP
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for full module boundaries, provenance rules, and REST/WebSocket contracts.

## Verified Engineering Evidence (Reference Windows Environment)

All metrics below come from recorded engineering verification runs in the reference Windows 11 / Python 3.12.10 / ObsPy 1.5.2 environment (no fabricated community or performance numbers):

- **Synthetic calibration verification:** `16/16 PASS` across `0.2–4.0 Hz` (`VELOCITY`, `ACCELERATION`, `DISPLACEMENT` peak errors `0.00%–4.89%`; strictly tagged `SYNTHETIC_TEST`).
- **Co-located real sensor cross-validation (`GE.ARPR..BHZ` vs `SHZ`, 109 s, 0.1–8 Hz):** correlation `r = 0.9490`, lag `0.0 ms`, RMS amplitude ratio `1.0631`. *(Note: co-located accelerometer comparison was not possible because no live accelerometer channel was available.)*
- **Multi-station historical replay (2023-02-06 Pazarcık M7.8):** `201` synchronized `replay_multi` frames across `IU.ANTO.00.BHZ` (40 Hz) and `KO.CORM..HHZ` (100 Hz) with monotonic UTC progression (`PASS`).
- **Known limits openly documented:** 24-hour uninterrupted soak test was stopped at `2.87 h` (not yet `PASS`); local NTP clock sync was unavailable in the reference host (`~-1.07 s` offset); AFAD TDVMS waveform endpoint was unreachable; KOERI continuous automated polling terms remain unverified.

## Quick Start

```powershell
# 1. Create virtual environment and install core dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Run the offline synthetic demo & calibration verification (no internet required)
.\.venv\Scripts\python.exe scripts\generate_synthetic_demo.py

# 3. Optional: fetch official StationXML metadata directly from providers
.\.venv\Scripts\python.exe scripts\fetch_provider_data.py --metadata-only

# 4. Launch QUAKE19 locally (opens http://127.0.0.1:8719/ and stops cleanly when closed)
.\.venv\Scripts\python.exe launcher.py
```

See [QUICKSTART.md](QUICKSTART.md) for full setup options, `QUAKE19_OFFLINE=1` mode, `QUAKE19_ENABLE_WEATHER=0` commercial-safe flag, and PowerShell start/stop scripts.

## Scientific References

- Beyreuther, M. et al. (2010). ObsPy: A Python Toolbox for Seismology. *Seismological Research Letters*, 81(3), 530–533. https://doi.org/10.1785/gssrl.81.3.530
- GEOFON Data Centre (1993). GEOFON Seismic Network. GFZ Data Services. https://doi.org/10.14470/TR560404
- Albuquerque Seismological Laboratory / USGS (1988). Global Seismograph Network (GSN - IRIS/USGS, IU). https://doi.org/10.7914/SN/IU
- Boğaziçi University, KOERI (1971). Kandilli Observatory Seismic Network (KO). https://doi.org/10.7914/SN/KO
- FDSN StationXML & Source Identifiers Specification: https://docs.fdsn.org/
- Runfola, D. et al. (2020). geoBoundaries: A global database of political administrative boundaries. *PLoS ONE*, 15(4): e0231866. https://doi.org/10.1371/journal.pone.0231866

## License & Attribution

- **Original QUAKE19 source code:** Licensed under the [Apache License 2.0](LICENSE).
- **Third-party libraries, map boundaries, fonts, and external seismic data:** Governed by their own licenses and terms. See [NOTICE](NOTICE), [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md), and [DATA_SOURCES.md](DATA_SOURCES.md).
- **Author & Maintainer:** Harun Tüfekci (ORCID: [0009-0001-9729-7861](https://orcid.org/0009-0001-9729-7861)) · Designed & Engineered by **HT Technology**.
