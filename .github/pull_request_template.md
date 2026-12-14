## Summary
Briefly describe the change and link any related issue (`Closes #...`).

## Checklist
- [ ] Offline `pytest` passes (`QUAKE19_OFFLINE=1 QUAKE19_ENABLE_WEATHER=0 python -m pytest`)
- [ ] Data-provenance isolation is preserved (`LIVE_OBSERVED` / `ARCHIVE_OBSERVED` / `REPLAY_OBSERVED` / `SYNTHETIC_TEST`)
- [ ] No raw third-party waveforms (`.mseed`), SQLite DBs, secrets, or local absolute paths committed
- [ ] No deterministic earthquake prediction or official early-warning claims introduced
- [ ] `NOTICE` / `THIRD_PARTY_LICENSES.md` / `DATA_SOURCES.md` updated if dependencies or providers changed
