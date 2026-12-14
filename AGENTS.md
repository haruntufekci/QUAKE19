# AGENTS.md — AI Coding Agent & Codex Maintainer Guide

This repository uses AI coding assistants (including OpenAI Codex) to assist with issue triage, pull request review, test expansion, security hardening, and documentation maintenance.

## Non-Negotiable Repository Rules

1. **Scientific Honesty:** QUAKE19 is an open-source seismic observation and scientific research platform. Never write documentation, UI copy, or code comments claiming deterministic earthquake prediction, official early warning, or life-safety guarantees.
2. **Epistemic Data-Provenance Isolation:** Preserve strict separation between `LIVE_OBSERVED`, `ARCHIVE_OBSERVED`, `CALIBRATED_DERIVED`, `REPLAY_OBSERVED`, `SYNTHETIC_TEST`, and `METADATA_ONLY` (`engine/config.py`). Synthetic or demo data must never be written into real SDS archives or presented as live observations.
3. **Fail-Closed Licensing & Data Hygiene:**
   - Do **not** commit `.mseed`, `.sqlite`, `.venv`, raw server logs, secrets, local user paths, or third-party assets without verified licenses.
   - Keep `LICENSE` (Apache-2.0) scoped strictly to original QUAKE19 code; update `NOTICE`, `THIRD_PARTY_LICENSES.md`, and `DATA_SOURCES.md` whenever dependencies or data providers change.
   - Respect KOERI's non-commercial restriction and Open-Meteo's non-commercial free-tier boundary (`QUAKE19_ENABLE_WEATHER=0`).
4. **No Fabricated Metrics or History:** Never invent user counts, star counts, test pass counts, or scientific benchmarks. Report only verified outputs.

## Key Commands

```bash
# Run offline unit, calibration, quality, and API tests
python -m pytest

# Generate offline synthetic demo & calibration verification
python scripts/generate_synthetic_demo.py

# Start server in offline mode for local smoke testing
QUAKE19_OFFLINE=1 QUAKE19_ENABLE_WEATHER=0 python -m uvicorn app:app --host 127.0.0.1 --port 8719
```

## Review Checklist for PRs

- [ ] Offline `pytest` passes without requiring internet access
- [ ] No new `innerHTML` sinks with unescaped external API strings
- [ ] All new endpoints include explicit `data_origin` / provenance metadata where applicable
- [ ] No unverified third-party binaries, waveforms, or local absolute paths added
