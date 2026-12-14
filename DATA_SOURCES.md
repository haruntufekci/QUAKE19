# Data Sources, Attribution, and Redistribution Boundaries

QUAKE19 is a **client-side scientific observation and analysis tool**. It does **not** claim ownership of any third-party seismic waveforms, earthquake catalogs, administrative boundaries, or meteorological feeds, and it enforces a **fail-closed redistribution policy**: raw third-party seismic waveforms (`*.mseed`) and runtime databases (`*.sqlite`) are **not redistributed** in this repository.

## 1. Seismic Waveform & Metadata Providers

| Network / Provider | Protocol Used | DOI / Reference | Terms & Licensing | Redistribution in This Repo |
|---|---|---|---|---|
| **GEOFON (GE)** — GFZ German Research Centre for Geosciences | TCP SeedLink (`geofon.gfz.de:18000`) & FDSNWS | DOI: `10.14470/TR560404` · https://geofon.gfz.de/ | Open Access / FAIR; DOI citation required | **No waveforms bundled.** Fetched directly by user at runtime or via `scripts/fetch_provider_data.py` |
| **EarthScope / IRIS GSN (IU)** | WebSocket SeedLink (`wss://rtserve.earthscope.org/seedlink`) & FDSNWS | DOI: `10.7914/SN/IU` · https://service.earthscope.org/ | **CC BY 4.0** (attribution required) | **No waveforms bundled.** Fetched directly by user at runtime or via `scripts/fetch_provider_data.py` |
| **KOERI / Kandilli Observatory (KO)** — Boğaziçi University | Delayed FDSNWS dataselect (`eida.koeri.boun.edu.tr`) & catalog (`lst0.asp`) | DOI: `10.7914/SN/KO` · https://eida.koeri.boun.edu.tr/ | Open academic/EIDA access; **commercial use prohibited without written permission from Boğaziçi University Rectorate**. Continuous automated polling terms remain unverified; polling is conservatively rate-limited. | **Strictly excluded (fail-closed).** Users may optionally fetch directly from KOERI for personal/academic use via `scripts/fetch_provider_data.py --include-koeri` |
| **GeoShake (GW)** | Metadata reference only | https://api.geoshake.org/fdsnws/station/1/ | Uncalibrated MEMS accelerometers; not mixed with calibrated broadband feeds | Metadata reference only |
| **AFAD (TU/TK)** | Public earthquake event catalog API (`deprem.afad.gov.tr/apiv2/event/filter`) | https://deprem.afad.gov.tr/ | Public event catalog query; TDVMS waveform service was unreachable during testing | Live query only; no data redistributed |
| **USGS & EMSC** | FDSN Event Web Services | https://earthquake.usgs.gov/ · https://www.seismicportal.eu/ | USGS Public Domain; EMSC open event catalog (attribution required) | Event metadata (`data/event_registry.json`) cites USGS event IDs & URLs |

> [!IMPORTANT]
> **Not all seismological data in Türkiye is open data.** Users deploying QUAKE19 in institutional, commercial, or public-facing environments are solely responsible for verifying and complying with each seismic network's data policy and rate limits.

## 2. Geographic & Contextual Data Providers

| Dataset / Service | Usage in QUAKE19 | License & Conditions | Notes |
|---|---|---|---|
| **Natural Earth 1:50m** (`static/countries.geojson`) | World country coastlines | **Public Domain** | https://www.naturalearthdata.com/about/terms-of-use/ |
| **geoBoundaries** (`static/turkiye_il.geojson`, `static/turkiye_ilce.geojson`) | Türkiye ADM1 (81 provinces) & ADM2 (973 districts) | **CC BY 4.0** | Runfola et al. (2020), *PLoS ONE* 15(4): e0231866 · https://www.geoboundaries.org/ |
| **Open-Meteo API** (`/api/weather`) | Optional local meteorological context (not seismic data) | **CC BY 4.0 — Free tier is NON-COMMERCIAL USE ONLY** | Set `QUAKE19_ENABLE_WEATHER=0` to disable in commercial deployments or when offline. https://open-meteo.com/en/terms |

## 3. Data Provenance Tags

Every data object in QUAKE19 is tagged with an explicit provenance label (`engine/config.py`):
- `LIVE_OBSERVED` — Real-time SeedLink / WS SeedLink observation
- `ARCHIVE_OBSERVED` — Delayed FDSN archive waveform
- `CALIBRATED_DERIVED` — Physical ground motion (`m/s`, `m/s²`, `m`) derived via StationXML response deconvolution
- `REPLAY_OBSERVED` — Deterministic replay of previously archived real waveforms
- `SYNTHETIC_TEST` — Artificially generated waveforms for calibration verification and offline demo (never written to real SDS archives)
- `METADATA_ONLY` — Station metadata without verified live waveform stream
- `UNKNOWN` — Unverified or incomplete state
