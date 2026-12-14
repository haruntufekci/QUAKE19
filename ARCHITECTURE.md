# QUAKE19 Architecture

## 1. Design Principles

1. **Single-Process Local Execution:** Runs locally on `127.0.0.1:8719` with zero external database servers, no background OS services, and deterministic graceful shutdown when closed (`launcher.py` / `STOP_QUAKE19.ps1`).
2. **Epistemic Data-Provenance Isolation:** Every trace, calibration output, and replay frame carries an immutable provenance label (`engine/config.py`):
   - `LIVE_OBSERVED` — Real-time SeedLink / WebSocket SeedLink stream
   - `ARCHIVE_OBSERVED` — Delayed FDSNWS dataselect stream
   - `CALIBRATED_DERIVED` — StationXML-deconvolved physical ground motion (`m/s`, `m/s²`, `m`)
   - `REPLAY_OBSERVED` — Deterministic replay of archived miniSEED waveforms
   - `SYNTHETIC_TEST` — Synthetic signals for calibration verification and offline demo (strictly isolated from SDS/SQLite live state)
   - `METADATA_ONLY` — Station metadata without verified live data
3. **Fail-Closed Data Redistribution:** Raw third-party waveforms and runtime databases are created locally at runtime (`data/SDS/`, `data/registry.sqlite`) and excluded from source distribution.

## 2. System Diagram

```mermaid
flowchart TB
    subgraph External["External Providers (Opt-In Runtime / Fetcher)"]
        GE["GEOFON SeedLink\ngeofon.gfz.de:18000"]
        IU["EarthScope WS SeedLink\nwss://rtserve.earthscope.org/seedlink"]
        KO["KOERI EIDA FDSNWS\neida.koeri.boun.edu.tr"]
        CAT["Event Catalogs\nAFAD · KOERI · EMSC · USGS"]
    end

    subgraph Core["QUAKE19 Engine (engine/)"]
        CFG["config.py\nThresholds, Provenance, Env Flags"]
        SL["seedlink.py"]
        ES["earthscope.py"]
        POL["poller.py"]
        WRK["worker.py (LiveEngine)"]
        QUAL["quality.py\n10 Signal Flags"]
        RB["ringbuffer.py\n600s Memory Window"]
        LAT["latency.py\nP50 / P95 / P99"]
        CAL["calibration.py\nObsPy Response Deconvolution"]
        MOT["motion.py\nSTA/LTA Trigger"]
        ARC["archive.py\nSDS MiniSEED + Quota"]
        REG["registry.py\nSQLite WAL Metadata"]
        REP["replay.py\nSDS & Historical Multi-Station"]
    end

    subgraph Interface["HTTP / WebSocket / UI"]
        APP["app.py (FastAPI)\n27 REST Endpoints + /ws"]
        LNCH["launcher.py\nLifecycle & Graceful Shutdown"]
        UI["static/index.html\nMapLibre GL JS 5.6.2 Cockpit"]
    end

    GE --> SL --> WRK
    IU --> ES --> WRK
    KO --> POL --> WRK
    CFG -.-> WRK
    WRK --> QUAL
    WRK --> RB
    WRK --> LAT
    WRK --> ARC --> REG
    RB --> CAL --> REG
    RB --> MOT
    ARC --> REP
    WRK --> APP
    REP --> APP
    CAT --> APP
    LNCH --> APP --> UI
```

## 3. Module Responsibilities

| Module | Lines | Responsibility |
|---|---:|---|
| `app.py` | ~485 | FastAPI server (`127.0.0.1:8719`), 27 REST routes, `/ws` live & replay WebSocket, graceful lifespan |
| `launcher.py` | ~155 | Local desktop/browser launcher; ensures app runs only while open and shuts down cleanly |
| `engine/worker.py` | ~485 | Central `LiveEngine` orchestrating ingestion, quality, ring buffer, calibration, archive, and health snapshots |
| `engine/replay.py` | ~347 | Single-channel SDS replay and synchronized multi-station historical event replay (`0.5×`–`60×`) |
| `engine/registry.py` | ~138 | Thread-safe SQLite WAL registry (`packet`, `channel_state`, `quality_event`, `connection_event`, `calibration_run`, `system_health`, `replay_session`) |
| `engine/calibration.py` | ~124 | StationXML response-epoch verification, deconvolution (`VEL`/`ACC`/`DISP`), edge-artifact trimming |
| `engine/archive.py` | ~120 | SDS directory writer, SHA-256 packet deduplication, disk quota (`20 GB`) and retention (`7 days`) enforcement |
| `engine/quality.py` | ~103 | Packet integrity checks: gap, overlap, duplicate, out-of-order, clipping, flatline, zero-fill, spike, DC offset, NaN/Inf |
| `engine/ringbuffer.py` | ~97 | Per-channel 600 s in-memory waveform window and coverage calculation |
| `engine/seedlink.py` | ~96 | Raw TCP SeedLink client with backoff reconnection |
| `engine/earthscope.py` | ~89 | Async WebSocket SeedLink (`SLPROTO 3.1`) client for EarthScope `IU.ANTO` |
| `engine/config.py` | ~105 | Central configuration, thresholds, provenance constants, and runtime flags (`QUAKE19_OFFLINE`, `QUAKE19_ENABLE_WEATHER`) |
| `engine/poller.py` | ~87 | Rate-limited FDSNWS dataselect poller for delayed KOERI archive channels |
| `engine/motion.py` | ~68 | STA/LTA ground-motion detector |
| `engine/latency.py` | ~37 | Sliding-window latency percentile meter (P50/P95/P99) |
| `static/index.html` | ~1,009 | Self-contained MapLibre GL JS cockpit (map, station inspector, seismogram, spectrogram, replay controls) |

## 4. REST & WebSocket Surface (`app.py`)

- **Live Telemetry:** `GET /api/status`, `/api/channels`, `/api/channels/{nslc}`, `/api/seismogram`, `/api/spectrogram`, `/api/latency`, `/api/quality`, `/api/motion`, `/api/connections`, `/api/calibration`, `/api/archive`, `/api/system`
- **Inventory & Catalogs:** `GET /api/inventory`, `/api/corum`, `/api/earthquakes`, `/api/weather` (optional)
- **Replay & Historical:** `POST /api/replay/start`, `POST /api/replay/stop`, `GET /api/replay/status`, `GET /api/replay/available`, `GET /api/historical/events`, `POST /api/historical/replay/start`, `POST /api/historical/replay/stop`, `GET /api/historical/replay/status`
- **Lifecycle:** `POST /api/shutdown` (localhost-only graceful shutdown)
- **Streaming:** `WS /ws` (live mode) and `WS /ws?mode=replay` (deterministic replay stream)
