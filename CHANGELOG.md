# Changelog

All notable changes to QUAKE19 are documented in this file. Versioning follows [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-14 (Public Open-Source Release Candidate)

This is the first public open-source release candidate (`v0.1.0`) extracted from the internal IGNITION 002–005 engineering milestones via an allowlist-only transfer.

### Added (Public OSS Release Infrastructure)
- **Apache-2.0** license (`LICENSE`) for original QUAKE19 source code, plus `NOTICE`, `THIRD_PARTY_LICENSES.md` (39 audited Python dependencies), `DATA_SOURCES.md`, `CITATION.cff`, and `CONTRIBUTORS.md`.
- International English (`README.md`) and Turkish (`README.tr.md`) documentation, `ARCHITECTURE.md`, `QUICKSTART.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `ROADMAP.md`, and `AGENTS.md`.
- Standalone packaging (`pyproject.toml`, split `requirements.txt` and `requirements-dev.txt`).
- Reproducible offline synthetic demo & calibration verification script (`scripts/generate_synthetic_demo.py`).
- Opt-in, terms-aware provider data fetcher (`scripts/fetch_provider_data.py`) so third-party waveforms are never redistributed in Git.
- Graceful startup when StationXML metadata is not yet downloaded, plus `QUAKE19_OFFLINE=1` and `QUAKE19_ENABLE_WEATHER=0` environment flags.
- Structured offline test suite (`tests/`) and GitHub Actions CI workflow (`.github/workflows/ci.yml`).

### Carried Over from Internal IGNITION 002–005 Milestones (2026-12-05 – 2026-12-13)
- Multi-protocol seismic ingestion: GEOFON TCP SeedLink (`GE`), EarthScope WebSocket SeedLink (`IU.ANTO`), and KOERI EIDA delayed FDSNWS dataselect poller (`KO.CORM`, `KO.OSMA`).
- Strict data-provenance tagging (`LIVE_OBSERVED`, `ARCHIVE_OBSERVED`, `CALIBRATED_DERIVED`, `REPLAY_OBSERVED`, `SYNTHETIC_TEST`, `METADATA_ONLY`, `UNKNOWN`).
- StationXML response-epoch-checked physical calibration (`m/s`, `m/s²`, `m`), validated synthetically (`16/16 PASS`) and cross-checked on co-located `GE.ARPR..BHZ`/`SHZ` (`r = 0.9490`).
- Real-time 10-flag signal quality auditor, 600 s ring buffer, SDS miniSEED archiver with quota/retention controls, and SQLite WAL registry.
- Synchronized multi-station historical earthquake replay (`0.5×`–`60×`) and MapLibre GL JS 5.6.2 local web cockpit with 81-province / 973-district Türkiye administrative layers.

### Known Limitations in `v0.1.0`
- Uninterrupted 24-hour soak test has not yet completed (`2.87 h` recorded before manual stop).
- Verified end-to-end on Windows CPU (Python 3.12); Linux/macOS support is experimental.
- Historical replay panel does not yet compute PGA/PGV/PGD summary cards.
- AFAD TDVMS waveform endpoint was unreachable during verification; KOERI continuous polling permission remains unverified.
