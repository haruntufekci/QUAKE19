"""QUAKE19 — Opt-In Provider Metadata & Historical Waveform Fetcher.

Downloads official FDSN StationXML metadata (and optional historical miniSEED
waveforms) directly from upstream seismic data centers onto the user's local
machine, respecting each provider's license and redistribution boundaries.

Raw waveforms fetched by this tool are stored under `data/metadata/` and
`data/historical/`, both of which are git-ignored.

Usage:
    python scripts/fetch_provider_data.py --metadata-only
    python scripts/fetch_provider_data.py --metadata-only --include-koeri
    python scripts/fetch_provider_data.py --historical-earthscope
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
META = DATA / 'metadata'
HIST = DATA / 'historical' / 'pazarcik_20230206'

UA = {'User-Agent': 'QUAKE19-OSS/0.1.0 (https://github.com)'}


def _download(url: str, dest: Path, timeout: int = 60) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = resp.read()
    dest.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def fetch_metadata(include_koeri: bool = False) -> None:
    META.mkdir(parents=True, exist_ok=True)

    # 1. GEOFON (GE) — Open Access / FAIR (DOI: 10.14470/TR560404)
    ge_url = (
        'https://geofon.gfz.de/fdsnws/station/1/query?'
        'net=GE&sta=ARPR,APE,KARP,THERA,ISP&cha=BHZ,BHN,BHE,SHZ&level=response&format=xml'
    )
    print('[GEOFON GE | DOI 10.14470/TR560404] Fetching StationXML...')
    sha = _download(ge_url, META / 'stations_pilot5.xml')
    print(f'  -> saved data/metadata/stations_pilot5.xml (sha256={sha[:12]}...)')

    # 2. EarthScope (IU.ANTO) — CC BY 4.0 (DOI: 10.7914/SN/IU)
    iu_url = (
        'https://service.earthscope.org/fdsnws/station/1/query?'
        'net=IU&sta=ANTO&loc=00,10&cha=BHZ&level=response&format=xml'
    )
    print('[EarthScope IU | CC BY 4.0 | DOI 10.7914/SN/IU] Fetching StationXML...')
    sha = _download(iu_url, META / 'stations_anto.xml')
    print(f'  -> saved data/metadata/stations_anto.xml (sha256={sha[:12]}...)')

    # 3. Optional KOERI (KO) — Non-commercial academic use only
    if include_koeri:
        print(
            '[KOERI KO | DOI 10.7914/SN/KO] NOTICE: Boğaziçi University KOERI data is '
            'restricted to non-commercial academic/research use without written permission.'
        )
        ko_url = (
            'https://eida.koeri.boun.edu.tr/fdsnws/station/1/query?'
            'net=KO&sta=CORM,OSMA&cha=HHZ&level=response&format=xml'
        )
        sha = _download(ko_url, META / 'ko_corum_response.xml')
        print(f'  -> saved data/metadata/ko_corum_response.xml (sha256={sha[:12]}...)')


def fetch_historical_earthscope() -> None:
    """Fetch 2023-02-06 M7.8 Pazarcik IU.ANTO.00.BHZ waveform from EarthScope (CC BY 4.0)."""
    HIST.mkdir(parents=True, exist_ok=True)
    start = '2023-02-06T01:17:00'
    end = '2023-02-06T01:27:00'
    q = urllib.parse.urlencode({
        'net': 'IU', 'sta': 'ANTO', 'loc': '00', 'cha': 'BHZ',
        'starttime': start, 'endtime': end,
    })
    wf_url = f'https://service.earthscope.org/fdsnws/dataselect/1/query?{q}'
    resp_url = f'https://service.earthscope.org/fdsnws/station/1/query?{q}&level=response&format=xml'

    print('[EarthScope IU | CC BY 4.0] Fetching 2023-02-06 Pazarcik M7.8 IU.ANTO.00.BHZ...')
    wf_path = HIST / 'IU.ANTO.00.BHZ.2023.037.mseed'
    resp_path = HIST / 'IU.ANTO.00.BHZ.2023.037.response.xml'
    wf_sha = _download(wf_url, wf_path)
    _download(resp_url, resp_path)

    manifest = {
        'event': {
            'key': 'pazarcik_20230206',
            'utc': '2023-02-06T01:17:34.342',
            'mag': 7.8,
            'lat': 37.2256,
            'lon': 37.0143,
        },
        'window': ['2023-02-06T01:17:00.000000Z', '2023-02-06T01:27:00.000000Z'],
        'records': [{
            'nslc': 'IU.ANTO.00.BHZ',
            'utc_start': '2023-02-06T01:17:00.000000Z',
            'utc_end': '2023-02-06T01:27:00.000000Z',
            'sampling_rate': 40.0,
            'provider': 'https://service.earthscope.org',
            'license': 'CC BY 4.0 (EarthScope IU, DOI 10.7914/SN/IU)',
            'format': 'miniSEED',
            'file': str(wf_path.relative_to(ROOT)),
            'response_file': str(resp_path.relative_to(ROOT)),
            'sha256': wf_sha,
            'data_origin': 'ARCHIVE_OBSERVED',
            'event_key': 'pazarcik_20230206',
        }],
    }
    (DATA / 'historical_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'  -> saved {wf_path.relative_to(ROOT)} (sha256={wf_sha[:12]}...)')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='QUAKE19 opt-in FDSN metadata and historical data fetcher.')
    parser.add_argument('--metadata-only', action='store_true', help='Fetch StationXML metadata into data/metadata/')
    parser.add_argument('--include-koeri', action='store_true',
                        help='Also fetch KOERI StationXML (non-commercial academic use only)')
    parser.add_argument('--historical-earthscope', action='store_true',
                        help='Fetch 2023-02-06 Pazarcik IU.ANTO.00.BHZ from EarthScope (CC BY 4.0)')
    args = parser.parse_args(argv)

    if not (args.metadata_only or args.historical_earthscope):
        parser.print_help()
        return 0

    if args.metadata_only:
        fetch_metadata(include_koeri=args.include_koeri)
    if args.historical_earthscope:
        fetch_historical_earthscope()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
