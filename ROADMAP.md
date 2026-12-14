# Roadmap

This roadmap reflects verified open technical items carried over from internal engineering audits (`BACKLOG`), prioritized by scientific rigor and OSS maintainability.

## P0 — Public Release Foundation (`v0.1.0`)
- [x] Apache-2.0 license, `NOTICE`, `THIRD_PARTY_LICENSES.md`, `DATA_SOURCES.md`, `CITATION.cff`
- [x] Allowlist-only clean source export (zero bundled raw miniSEED, SQLite, or secrets)
- [x] Offline synthetic demo generator & opt-in provider metadata/data fetcher
- [x] Graceful startup without pre-bundled StationXML + `QUAKE19_OFFLINE` / `QUAKE19_ENABLE_WEATHER` flags
- [x] Offline pytest suite and GitHub Actions CI workflow

## P1 — Reliability, Security & Cross-Platform (`v0.2.0`)
- [ ] Complete uninterrupted **24-hour real observation soak test** and publish summary verification report
- [ ] Harden `static/index.html` DOM rendering (replace `innerHTML` with escaped/safe DOM nodes)
- [ ] Add optional localhost CSRF/session token for `POST /api/shutdown`
- [ ] Verify end-to-end execution on **Linux (Ubuntu)** and **macOS** in CI and update support matrix
- [ ] Compute **PGA / PGV / PGD** summary metrics in the historical event replay panel
- [ ] Add station clustering in the MapLibre cockpit for dense regional station sets
- [ ] Add NTP/clock-offset warning banner in UI when local clock drift exceeds threshold

## P2 — Scientific Extensions (Future Research Milestones)
- [ ] Multi-catalog reconciliation layer (AFAD / KOERI / EMSC / USGS cross-matching with explicit provenance)
- [ ] Automated PPSD (Probabilistic Power Spectral Density) noise-floor diagnostics
- [ ] Independent accelerometer vs. broadband velocity co-located cross-validation (when open accelerometer stream is available)
- [ ] Optional, pluggable research modules for P/S phase picking (e.g., SeisBench / PhaseNet / EQTransformer) with strict `DERIVED_RESEARCH` provenance — never framed as deterministic earthquake prediction
