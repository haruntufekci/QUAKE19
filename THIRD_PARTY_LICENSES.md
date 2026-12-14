# Third-Party Licenses & Compatibility Audit

QUAKE19 original source code is licensed under **Apache-2.0**. This document records the verified license of every Python dependency (audited from `.dist-info/METADATA` in the reference environment) and every bundled static asset.

## 1. Python Dependencies (39 Audited Packages)

| Package | Audited Version | License | Compatibility with Apache-2.0 | Scope |
|---|---:|---|---|---|
| `annotated-doc` | 0.0.7 | MIT | Compatible | Core transitive |
| `annotated-types` | 0.8.0 | MIT | Compatible | Core transitive |
| `anyio` | 4.16.0 | MIT | Compatible | Core transitive |
| `certifi` | 2026.11.20 | MPL-2.0 | Compatible (file-level weak copyleft) | Core transitive |
| `charset-normalizer` | 3.5.3 | MIT | Compatible | Core transitive |
| `click` | 8.5.1 | BSD-3-Clause | Compatible | Core transitive |
| `contourpy` | 1.4.0 | BSD-3-Clause | Compatible | ObsPy/Matplotlib transitive |
| `cycler` | 0.12.1 | BSD-3-Clause (Matplotlib) | Compatible | ObsPy/Matplotlib transitive |
| `decorator` | 5.3.2 | BSD-2-Clause | Compatible | ObsPy transitive |
| `fastapi` | 0.165.2 | MIT | Compatible | Core runtime |
| `fonttools` | 4.69.1 | MIT | Compatible | Matplotlib transitive |
| `greenlet` | 3.5.6 | MIT AND PSF-2.0 | Compatible | SQLAlchemy transitive |
| `h11` | 0.16.0 | MIT | Compatible | Uvicorn transitive |
| `idna` | 3.21 | BSD-3-Clause | Compatible | Requests transitive |
| `kiwisolver` | 1.5.1 | BSD-3-Clause | Compatible | Matplotlib transitive |
| `lxml` | 6.2.1 | BSD-3-Clause | Compatible | ObsPy transitive |
| `matplotlib` | 3.11.2 | PSF-based (Matplotlib License) | Compatible | ObsPy transitive |
| `numpy` | 2.5.5 | BSD-3-Clause (with 0BSD/MIT/Zlib/CC0-1.0 notices) | Compatible | Core runtime |
| **`obspy`** | **1.5.2** | **GNU LGPL-3.0** | **Compatible as unmodified external library import** | **Core runtime** |
| `opentelemetry-api` | 1.46.1 | Apache-2.0 | Compatible | Transitive |
| `packaging` | 26.4 | Apache-2.0 OR BSD-2-Clause | Compatible | Core transitive |
| `pillow` | 13.0.0 | MIT-CMU | Compatible | Matplotlib transitive |
| `playwright` | 1.65.3 | Apache-2.0 | Compatible | Dev / E2E test only |
| `psutil` | 7.2.2 | BSD-3-Clause | Compatible | Core runtime (system health) |
| `pydantic` | 2.14.4 | MIT | Compatible | FastAPI transitive |
| `pydantic_core` | 2.50.5 | MIT | Compatible | Pydantic transitive |
| `pyparsing` | 3.3.3 | MIT | Compatible | Matplotlib transitive |
| `python-dateutil` | 4.0.0 | BSD-3-Clause | Compatible | Matplotlib transitive |
| `requests` | 2.34.2 | Apache-2.0 | Compatible | ObsPy/Core transitive |
| `scipy` | 1.18.1 | BSD-3-Clause | Compatible | ObsPy/Core runtime |
| `setuptools` | 84.2.1 | MIT | Compatible | Build/packaging |
| `SQLAlchemy` | 2.1.10 | MIT | Compatible | ObsPy transitive |
| `starlette` | 1.10.0 | BSD-3-Clause | Compatible | FastAPI transitive |
| `typing-inspection` | 0.4.5 | MIT | Compatible | Pydantic transitive |
| `typing_extensions` | 4.16.0 | PSF-2.0 | Compatible | Core transitive |
| `tzdata` | 2026.6 | Apache-2.0 | Compatible | Transitive |
| `urllib3` | 2.8.0 | MIT | Compatible | Requests transitive |
| `uvicorn` | 0.55.0 | BSD-3-Clause | Compatible | Core runtime |
| `websockets` | 17.4 | BSD-3-Clause | Compatible | Core runtime (EarthScope WS) |

### Note on ObsPy (LGPL-3.0)
QUAKE19 does not modify or vendor ObsPy source code; it imports `obspy` dynamically as a standard Python package dependency. Downstream distributors who freeze QUAKE19 into a single monolithic binary must ensure compliance with LGPL-3.0 relinking/source-availability requirements for ObsPy.

## 2. Bundled Static Assets

| Asset | Upstream Project | License | Attribution / Location |
|---|---|---|---|
| `static/maplibre-gl.js`, `static/maplibre-gl.css` | MapLibre GL JS 5.6.2 | BSD-3-Clause | `static/maplibre-LICENSE.txt` |
| `static/countries.geojson` | Natural Earth 1:50m | Public Domain | `NOTICE`, `DATA_SOURCES.md` |
| `static/turkiye_il.geojson`, `static/turkiye_ilce.geojson` | geoBoundaries (TUR ADM1 / ADM2) | CC BY 4.0 | `NOTICE`, `DATA_SOURCES.md` |
| `static/fonts/Open Sans Regular/*`, `Open Sans Semibold/*` | Open Sans (Steve Matteson) PBF glyphs | Apache-2.0 / OFL-1.1 | `NOTICE` |

## 3. Machine Learning Models

No machine learning model weights are bundled in this repository.
