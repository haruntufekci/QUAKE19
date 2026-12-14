# Quickstart Guide

## Supported & Verified Environments

| Platform | Status | Notes |
|---|---|---|
| **Windows 10/11 (x64 CPU, Python 3.12)** | **Verified** | Primary development and test platform; includes `launcher.py`, `START_QUAKE19.ps1`, and `STOP_QUAKE19.ps1` |
| **Linux / macOS (Python 3.12)** | **Experimental (Not Yet Verified)** | Core FastAPI + ObsPy engine is pure Python, but has not yet been end-to-end verified on Linux/macOS. Use `uvicorn app:app --host 127.0.0.1 --port 8719` |

## 1. Clean Installation (Windows PowerShell)

```powershell
git clone <repository-url>
cd QUAKE19_OSS

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For development and running tests:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## 2. Offline Synthetic Demo & Calibration Verification (No Internet Required)

Generate deterministic synthetic waveforms (`SYNTHETIC_TEST` provenance), verify physical calibration deconvolution, and create an offline replay manifest without contacting external seismic servers:

```powershell
.\.venv\Scripts\python.exe scripts\generate_synthetic_demo.py
```

Run the server in strictly offline mode:

```powershell
$env:QUAKE19_OFFLINE = "1"
$env:QUAKE19_ENABLE_WEATHER = "0"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8719
```

Open `http://127.0.0.1:8719/` in your browser. Press `Ctrl+C` to stop cleanly.

## 3. Fetching Official Provider Metadata & Optional Historical Data

Raw third-party waveforms are **not** bundled in this repository. To download official StationXML metadata directly from GEOFON and EarthScope (and optionally KOERI under Boğaziçi University's non-commercial academic terms):

```powershell
# Fetch open GEOFON + EarthScope StationXML metadata into data/metadata/
.\.venv\Scripts\python.exe scripts\fetch_provider_data.py --metadata-only

# Optional: also fetch 2023-02-06 Pazarcik M7.8 IU.ANTO waveform from EarthScope (CC BY 4.0)
.\.venv\Scripts\python.exe scripts\fetch_provider_data.py --historical-earthscope

# Optional (non-commercial academic use only — see DATA_SOURCES.md):
.\.venv\Scripts\python.exe scripts\fetch_provider_data.py --metadata-only --include-koeri
```

## 4. Standard Local Execution (Windows)

QUAKE19 runs **only while you open it** and stops all network connections, threads, and SQLite WAL cleanly when closed:

- **Launcher (recommended):**
  ```powershell
  .\.venv\Scripts\python.exe launcher.py
  ```
- **PowerShell Start / Stop scripts:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File START_QUAKE19.ps1
  powershell -ExecutionPolicy Bypass -File STOP_QUAKE19.ps1
  ```

## 5. Runtime Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `QUAKE19_OFFLINE` | `0` | Set to `1` to disable live SeedLink/WebSocket/FDSN connections (offline demo & CI) |
| `QUAKE19_ENABLE_WEATHER` | `1` | Set to `0` to disable Open-Meteo `/api/weather` (required for commercial deployments; see `DATA_SOURCES.md`) |

## 6. Running Automated Offline Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```
