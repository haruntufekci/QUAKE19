"""QUAKE19 IGNITION 002 — yapilandirma.
Kanitlanmis abonelikler: test_pilot5.py (ARPR 3 bilesen + APE/KARP/THERA BHZ).
GE.ISP abonelikte kabul ediliyor ancak canli akis gozlenmedi (evidence/isp_seedlink_test.txt);
METADATA_ONLY olarak izlenir, canli veri gibi gosterilmez.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
METADATA = DATA / 'metadata'
SDS = DATA / 'SDS'
LOGS = ROOT / 'logs'
EVIDENCE = ROOT / 'evidence'


def _xml_path(filename: str) -> Path:
    preferred = METADATA / filename
    if preferred.exists():
        return preferred
    legacy = EVIDENCE / filename
    return legacy if legacy.exists() else preferred


INVENTORY_XML = _xml_path('stations_pilot5.xml')
KO_RESPONSE_XML = _xml_path('ko_corum_response.xml')

# Runtime environment flags (standalone & commercial-safe defaults)
OFFLINE_MODE = os.environ.get('QUAKE19_OFFLINE', '0') == '1'
ENABLE_WEATHER = os.environ.get('QUAKE19_ENABLE_WEATHER', '1') != '0'

# EarthScope (IU.ANTO, Ankara) — TCP 18000 engelli; resmi WebSocket yolu dogrulandi
EARTHSCOPE_WS_URL = 'wss://rtserve.earthscope.org/seedlink'
EARTHSCOPE_INVENTORY_XML = _xml_path('stations_anto.xml')
EARTHSCOPE_SUBSCRIPTIONS = [
    ('IU', 'ANTO', '00', 'BHZ'),   # canli dogrulandi (40 Hz)
    ('IU', 'ANTO', '10', 'BHZ'),   # canli dogrulandi (40 Hz)
]
POLLER_BASE = 'https://eida.koeri.boun.edu.tr'
POLLER_TARGETS = ['KO.CORM..HHZ', 'KO.OSMA..HHZ']
POLLER_LAG = 480        # sn: veri gecikmesi (olculdu: 7.3-7.9 dk gercek gecikme; 8 dk emniyet payi)
POLLER_INTERVAL = 60     # sn: sorgu araligi

# Abone olunacak kanallar: (ag, istasyon, konum, kanal)
SUBSCRIPTIONS = [
    ('GE', 'ARPR', '', 'BHE'),
    ('GE', 'ARPR', '', 'BHN'),
    ('GE', 'ARPR', '', 'BHZ'),
    ('GE', 'ARPR', '', 'SHZ'),
    ('GE', 'APE', '', 'BHZ'),
    ('GE', 'KARP', '', 'BHZ'),
    ('GE', 'THERA', '', 'BHZ'),
    # Abonelik kabul edilir; veri akisi gozlenmedi (METADATA_ONLY):
    ('GE', 'ISP', '00', 'BHZ'),
]

SEEDLINK_HOST = 'geofon.gfz.de'
SEEDLINK_PORT = 18000
SOURCE_NAME = 'GEOFON SeedLink'

# Durum esikleri (saniye) — ornek uctan olculen gercek yas
LIVE_AFTER = 30          # age <= 30 -> LIVE
DELAYED_AFTER = 120      # 30 < age <= 120 -> DELAYED; > 120 -> STALE
FUTURE_TOLERANCE = 10    # ornek zamani simdiden daha yeni olamaz

# Ring buffer
RING_SECONDS = 600       # kanal basina bellek penceresi
RING_MAX_POINTS = 60000

# Kalite esikleri
FLATLINE_TOL = 0.0
CLIP_RATIO = 0.98        # (max-min) / tam olcek
SPIKE_FACTOR = 20.0      # medyan mutlak sapmanin kati
DC_RATIO = 0.25

# Gecikme olcumu
LATENCY_MAX_SAMPLES = 1200

# Kalibrasyon
CALIB_INTERVAL = 30.0    # kanal basina fiziksel dogrulama penceresi (s)
CALIB_WINDOW = 180.0     # ring buffer'dan kullanilacak pencere (s)
EDGE_FRACTION = 0.15     # kenar artefakt: pencerenin bas/son kismi yayimlanmaz
WATER_LEVEL = 60.0
PREFILT = {  # ornekleme hizina gore (Hz) — Nyquist ve sensor bandina gore
    20.0: (0.05, 0.1, 8.0, 10.0),
    50.0: (0.05, 0.1, 20.0, 25.0),
}

# Arşiv / disk politigi (Gorev 019)
ARCHIVE_QUOTA_GB = 20.0
MIN_FREE_DISK_GB = 5.0
RETENTION_DAYS = 7
ARCHIVE_MIN_FREE_MB = 500  # SDS icin asagi sinir

# Sistem izleme
SYSTEM_INTERVAL = 30.0

# Veri kokeni etiketleri (Gorev 021)
ORIGIN_LIVE = 'LIVE_OBSERVED'
ORIGIN_CALIBRATED = 'CALIBRATED_DERIVED'
ORIGIN_NORMALIZED = 'NORMALIZED_DERIVED'
ORIGIN_REPLAY = 'REPLAY_OBSERVED'
ORIGIN_SYNTHETIC = 'SYNTHETIC_TEST'
ORIGIN_ARCHIVE = 'ARCHIVE_OBSERVED'
ORIGIN_METADATA = 'METADATA_ONLY'
ORIGIN_UNKNOWN = 'UNKNOWN'
