"""QUAKE19 IGNITION 002 — yerel API ve WebSocket (Gorev 023).
Servis yalnizca 127.0.0.1 uzerinden erisilebilir (yerel calistirma zorunlu).
Geriye uyumlu: /api/status eski alanlari korur. Tum yanitlarda kaynak, kimlik,
UTC zaman, birim, kalibrasyon durumu, veri kokeni bulunur.
"""
import asyncio, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from engine import config
from engine.worker import LiveEngine
from engine.replay import ReplayEngine, SPEEDS, HIST_SPEEDS

ROOT = config.ROOT
engine = LiveEngine()
replay_engine = ReplayEngine(engine.registry)
replay_engine.set_inventory(engine.inventory)


@asynccontextmanager
async def lifespan(app):
    engine.start()
    try:
        yield
    finally:
        replay_engine.stop()
        engine.shutdown()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


def _require_channel(nslc):
    if nslc not in engine.channels:
        raise HTTPException(404, f'Bilinmeyen kanal: {nslc}')
    return nslc


# ---------------- REST API ----------------

@app.get('/api/status')
def status():
    """Genel durum (geriye uyumlu) + tum kanal ozetleri."""
    return engine.snapshot()


@app.get('/api/channels')
def channels():
    """Kanonik kanal sicili + canli saglik (Gorev 005)."""
    return {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'connection': engine.connection_status,
            'channels': [engine.channel_public(n) for n in sorted(engine.channels)]}


@app.get('/api/channels/{nslc:path}')
def channel_detail(nslc: str):
    _require_channel(nslc)
    return engine.channel_public(nslc)


@app.get('/api/seismogram')
def seismogram(nslc: str, seconds: int = Query(60, ge=5, le=3600),
               mode: str = Query('RAW', pattern='^(RAW|NORMALIZED|VELOCITY|ACCELERATION|DISPLACEMENT)$')):
    """Ring buffer'dan gercek sismogram (Gorev 016)."""
    _require_channel(nslc)
    out = engine.seismogram(nslc, seconds, mode)
    if out is None:
        raise HTTPException(404, 'Veri yok')
    return out


@app.get('/api/spectrogram')
def spectrogram(nslc: str, seconds: int = Query(120, ge=10, le=600)):
    """Talep bazli spektrogram (Gorev 017) — tum istasyonlar icin surekli calismaz."""
    _require_channel(nslc)
    return engine.spectrogram(nslc, seconds)


@app.get('/api/latency')
def latency():
    """Gecikme istatistikleri (Gorev 007): P50/P95/P99/maks + olcum penceresi."""
    return {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'channels': engine.latency_all()}


@app.get('/api/quality')
def quality(nslc: str = None, limit: int = Query(100, ge=1, le=1000)):
    """Veri kalite olaylari (Gorev 011)."""
    return {'events': engine.quality_events(nslc, limit)}


@app.get('/api/motion')
def motion(limit: int = Query(50, ge=1, le=100)):
    """STA/LTA sismik hareket olaylari. Deprem siniflandirmasi DEGILDIR.
    Halka konumu istasyon konumudur (olcumun yapildigi yer), episantr degildir."""
    return {'method': 'STA/LTA (STA 1s, LTA 30s, esik 5.0, dead time 15s)',
            'classification': 'UNCLASSIFIED_MOTION',
            'note': 'olay konumu istasyon konumudur; episantr belirlenmez',
            'events': list(engine.motion_events)[-limit:]}


@app.get('/api/connections')
def connections(limit: int = Query(50, ge=1, le=500)):
    """Baglanti olaylari: baglanma, kopma, yeniden baglanma, backoff."""
    return {'events': engine.connection_events(limit)}


@app.get('/api/calibration')
def calibration():
    """Fiziksel kalibrasyon durumlari (Gorev 008-010)."""
    out = {}
    for nslc, ch in engine.channels.items():
        out[nslc] = {'response_present': ch['response_present'],
                     'input_units': ch['input_units'],
                     'output_units': ch['output_units'],
                     'sensitivity': ch['sensitivity'],
                     'epoch': ch['epoch_start'], 'calibration': ch.get('calibration')}
    return {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'channels': out}


@app.get('/api/archive')
def archive():
    """SDS arsiv kapsami, disk durumu, kotа politigi (Gorev 018/019)."""
    s = engine.archive.summary()
    s['packets_registered'] = engine.registry.packet_count()
    return s


@app.get('/api/inventory')
def inventory():
    """Ulusal istasyon envanteri (IGNITION 003): KO/GE/TL/IJ metadata, durumlar.
    Sayilar gercek FDSN sorgularindan uretilir; sabit gosterimlik deger yoktur."""
    import json
    p = config.DATA / 'national_inventory.json'
    if not p.exists():
        raise HTTPException(404, 'Ulusal envanter henuz olusturulmadi')
    return json.loads(p.read_text(encoding='utf-8'))


@app.get('/api/corum')
def corum():
    """Corum pilotu: KO adaylari, AFAD tarihsel adaylari, leave-one-out."""
    import json
    p = config.DATA / 'corum_pilot.json'
    if not p.exists():
        raise HTTPException(404, 'Corum pilotu henuz olusturulmadi')
    return json.loads(p.read_text(encoding='utf-8'))


_EQ_CACHE = {'t': 0.0, 'data': None}


def _afad_events(hours):
    """AFAD apiv2 (yerel resmi katalog). Tarihler UTC (KOERI ile capraz kontrol edildi)."""
    import urllib.request, json, time
    url = 'https://deprem.afad.gov.tr/apiv2/event/filter?limit=200'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 QUAKE19-local'})
    with urllib.request.urlopen(req, timeout=30) as r:
        rows = json.load(r)
    cutoff = time.time() - hours * 3600
    out = []
    for e in rows:
        try:
            from obspy import UTCDateTime
            t = UTCDateTime(e['date'] + 'Z') if not str(e['date']).endswith('Z') else UTCDateTime(e['date'])
        except Exception:
            continue
        if t.timestamp < cutoff:
            continue
        out.append({'id': 'AFAD-' + str(e.get('eventID')), 'utc': str(t),
                    'lat': float(e['latitude']), 'lon': float(e['longitude']),
                    'depth_km': float(e['depth']), 'magnitude': float(e['magnitude']),
                    'mag_type': e.get('type') or 'ML',
                    'place': (e.get('location') or '').strip(),
                    'url': f"https://deprem.afad.gov.tr/event-detail/{e.get('eventID')}"})
    return out, 'AFAD (yerel resmi katalog)'


def _koeri_events(hours):
    """Kandilli lst0.asp. Sayfa YEREL SAAT (TSI=UTC+3) gosterir; UTC'ye cevrilir."""
    import urllib.request, re, time, datetime as dt
    url = 'http://www.koeri.boun.edu.tr/scripts/lst0.asp'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 QUAKE19-local'})
    with urllib.request.urlopen(req, timeout=30) as r:
        txt = r.read().decode('cp1254', errors='replace')  # KOERI sayfasi Turkce kodlama
    cutoff = time.time() - hours * 3600
    out = []
    for line in txt.splitlines():
        m = re.match(r'\s*(\d{4})\.(\d{2})\.(\d{2})\s+(\d{2}):(\d{2}):(\d{2})\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(-\.-|[\d.]+)\s+([\d.]+)\s+(-\.-|[\d.]+)\s+(.*)', line)
        if not m:
            continue
        try:
            y, mo, d, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
            local = dt.datetime(y, mo, d, hh, mm, ss, tzinfo=dt.timezone(dt.timedelta(hours=3)))
            utc = local.astimezone(dt.timezone.utc)
        except ValueError:
            continue
        if utc.timestamp() < cutoff:
            continue
        place = m.group(13).strip()
        place = re.sub(r'\s+(İlksel|Ilksel|REVIZE\w*|---).*$', '', place).strip()
        out.append({'id': f'KO-{y}{mo:02d}{d:02d}{hh:02d}{mm:02d}{ss:02d}',
                    'utc': utc.strftime('%Y-%m-%dT%H:%M:%S') + 'Z',
                    'lat': float(m.group(7)), 'lon': float(m.group(8)),
                    'depth_km': float(m.group(9)), 'magnitude': float(m.group(11)),
                    'mag_type': 'ML', 'place': place,
                    'url': 'http://www.koeri.boun.edu.tr/scripts/lst0.asp'})
    return out, 'Kandilli (KOERI, yerel katalog; saatler UTC ye cevrildi)'


def _fdsn_events(hours, minmag, name, base):
    import urllib.request, urllib.parse, time
    q = urllib.parse.urlencode({
        'starttime': time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(time.time() - hours * 3600)),
        'endtime': time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(time.time())),
        'minlatitude': 35.0, 'maxlatitude': 43.0, 'minlongitude': 25.0, 'maxlongitude': 45.0,
        'minmagnitude': minmag, 'orderby': 'time', 'format': 'text', 'limit': 200})
    req = urllib.request.Request(base + '?' + q, headers={'User-Agent': 'QUAKE19-local'})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode('utf-8', 'replace')
    out = []
    for line in body.splitlines():
        if not line or line.startswith('#'):
            continue
        p = line.split('|')
        if len(p) < 13:
            continue
        out.append({'id': p[0], 'utc': p[1], 'lat': float(p[2]), 'lon': float(p[3]),
                    'depth_km': float(p[4]), 'magnitude': float(p[10]), 'mag_type': p[9],
                    'place': p[12], 'url': ''})
    return out, name


@app.get('/api/earthquakes')
def earthquakes(hours: int = Query(12, ge=1, le=24), minmag: float = Query(2.0, ge=0.0, le=7.0)):
    """Son N saatteki depremler. Kaynak onceligi: AFAD (yerel) -> Kandilli (yerel)
    -> EMSC -> USGS. Ilk VERI donduren kaynak kullanilir (mukerrer olay gosterilmez).
    5 dk onbellek. Konumlar saglayicinin cozumudur."""
    import time
    now = time.time()
    if (_EQ_CACHE['data'] is not None and now - _EQ_CACHE['t'] < 10
            and _EQ_CACHE['data'].get('_hours') == hours):
        return {k: v for k, v in _EQ_CACHE['data'].items() if k != '_hours'}
    attempts = []
    events, used = [], None
    # yerel kataloglar: hangisinin en yeni olayi daha tazeyse onu kullan
    local = []
    for fn in (_afad_events, _koeri_events):
        try:
            evs, name = fn(hours)
            attempts.append({'source': name, 'count': len(evs)})
            if evs:
                from obspy import UTCDateTime as _U
                newest = max(_U(e['utc']) for e in evs)
                local.append((newest, evs, name))
        except Exception as exc:
            attempts.append({'source': fn.__name__, 'error': str(exc)[:150]})
    if local:
        local.sort(key=lambda x: x[0], reverse=True)
        events, used = local[0][1], local[0][2] + ' (en taze yerel katalog)'
    else:
        for name, base in (('EMSC', 'https://www.seismicportal.eu/fdsnws/event/1/query'),
                           ('USGS', 'https://earthquake.usgs.gov/fdsnws/event/1/query')):
            try:
                evs, n2 = _fdsn_events(hours, minmag, name, base)
                attempts.append({'source': name, 'count': len(evs)})
                if evs:
                    events, used = evs, name
                    break
            except Exception as exc:
                attempts.append({'source': name, 'error': str(exc)[:150]})
    out = {'events': events, 'count': len(events), 'hours': hours, 'minmag': minmag,
           'source': used or 'ERISILEMEDI', 'attempts': attempts,
           'bbox': 'Turkiye cevresi (35-43N, 25-45E)',
           'note': ('AFAD/Kandilli yerel katalogu (oncelikli) veya EMSC/USGS. Kucuk olaylar eksik olabilir. '
                    'Konumlar saglayicinin cozumudur, QUAKE19 tarafindan yeniden hesaplanmaz. Saatler UTC.'),
           'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    _EQ_CACHE['t'] = now
    _EQ_CACHE['data'] = dict(out, _hours=hours)
    return out


@app.get('/api/system')
def system():
    """Sistem kaynaklari (Gorev 027) — olculmus degerler."""
    return engine.snapshot().get('system')


_WEATHER_CACHE = {'t': 0.0, 'data': None}
_WMO_TR = {0: 'Açık', 1: 'Az bulutlu', 2: 'Parçalı bulutlu', 3: 'Bulutlu', 45: 'Sis', 48: 'Kırağılı sis',
           51: 'Hafif çisenti', 53: 'Çisenti', 55: 'Yoğun çisenti', 56: 'Dondurucu çisenti', 57: 'Dondurucu çisenti',
           61: 'Hafif yağmur', 63: 'Yağmur', 65: 'Şiddetli yağmur', 66: 'Dondurucu yağmur', 67: 'Dondurucu yağmur',
           71: 'Hafif kar', 73: 'Kar', 75: 'Yoğun kar', 77: 'Kar taneleri', 80: 'Hafif sağanak', 81: 'Sağanak',
           82: 'Şiddetli sağanak', 85: 'Kar sağanağı', 86: 'Yoğun kar sağanağı', 95: 'Gök gürültülü fırtına',
           96: 'Dolu ile fırtına', 99: 'Şiddetli dolu fırtınası'}


@app.get('/api/weather')
def weather():
    """Corum anlik hava durumu (baglam bilgisi; sismik olcum DEGILDIR).
    Open-Meteo ucretsiz API yalniz ticari olmayan kullanim icindir (CC-BY 4.0);
    QUAKE19_ENABLE_WEATHER=0 ile devre disi birakilabilir."""
    if not config.ENABLE_WEATHER:
        return {'disabled': True, 'source': 'Open-Meteo',
                'note': 'Weather context disabled via QUAKE19_ENABLE_WEATHER=0.'}
    import urllib.request, json, time
    now = time.time()
    if _WEATHER_CACHE['data'] is not None and now - _WEATHER_CACHE['t'] < 600:
        return _WEATHER_CACHE['data']
    url = ('https://api.open-meteo.com/v1/forecast?latitude=40.54596&longitude=34.93675'
           '&current=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code'
           '&timezone=Europe%2FIstanbul')
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'QUAKE19-local'}),
                                    timeout=20) as r:
            d = json.load(r)
        cur = d.get('current', {})
        code = cur.get('weather_code')
        out = {'place': 'Çorum merkez', 'lat': 40.54596, 'lon': 34.93675,
               'temperature_c': cur.get('temperature_2m'),
               'apparent_c': cur.get('apparent_temperature'),
               'humidity_pct': cur.get('relative_humidity_2m'),
               'wind_kmh': cur.get('wind_speed_10m'),
               'weather_code': code,
               'condition': _WMO_TR.get(code, f'WMO {code}'),
               'utc': (cur.get('time', '') + 'Z') if cur.get('time') else None,
               'source': 'Open-Meteo (acik API)',
               'note': 'Baglam bilgisidir; sismik olcum degildir. MGM servisine erisilemedi (HTTP 500).',
               'requested_url': 'https://mgm.gov.tr/tahmin/il-ve-ilceler.aspx?il=Corum'}
        _WEATHER_CACHE['t'] = now
        _WEATHER_CACHE['data'] = out
        return out
    except Exception as exc:
        return {'error': str(exc), 'source': 'Open-Meteo', 'place': 'Çorum merkez'}


@app.post('/api/shutdown')
async def shutdown():
    """Yalnizca launcher ile calisirken: uvicorn'u graceful kapatir (lifespan -> engine.shutdown).
    Butun kaynaklar (SeedLink, WS, FDSN poller, SQLite, arsiv) kontrollu kapanir."""
    import threading
    srv = getattr(app.state, 'server', None)
    if srv is None:
        raise HTTPException(503, 'Kapanis kontrolu yalniz launcher penceresi ile calisirken kullanilabilir')
    threading.Timer(0.5, lambda: setattr(srv, 'should_exit', True)).start()
    return {'shutting_down': True}


# ---------------- Replay (Gorev 020) ----------------

@app.post('/api/replay/start')
async def replay_start(body: dict):
    nslc = body.get('nslc')
    _require_channel(nslc)
    speed = body.get('speed', 1.0)
    session, err = replay_engine.start(nslc, body.get('start_utc'), body.get('end_utc'), speed,
                                       _replay_broadcast)
    if err:
        raise HTTPException(400, err)
    return session.info()


@app.post('/api/replay/stop')
def replay_stop():
    return {'stopped': replay_engine.stop()}


@app.get('/api/replay/status')
def replay_status():
    s = replay_engine.status()
    return s if s else {'status': 'NONE'}


@app.get('/api/replay/available')
def replay_available(nslc: str):
    _require_channel(nslc)
    return {'nslc': nslc, 'segments': replay_engine.available(nslc),
            'speeds': list(SPEEDS)}


# ---------------- Tarihsel olay / coklu istasyon replay (IGNITION 005) ----------------

@app.get('/api/historical/events')
def historical_events():
    """Olay sicili + gerçek tarihsel kayıt kapsamı (manifest)."""
    import json
    evp = config.DATA / 'event_registry.json'
    manp = config.DATA / 'historical_manifest.json'
    out = {'events': [], 'records': [], 'speeds': list(HIST_SPEEDS)}
    if evp.exists():
        out['events'] = json.loads(evp.read_text(encoding='utf-8')).get('events', [])
    if manp.exists():
        man = json.loads(manp.read_text(encoding='utf-8'))
        out['records'] = [{'nslc': r['nslc'], 'utc_start': r['utc_start'], 'utc_end': r['utc_end'],
                           'sampling_rate': r['sampling_rate'], 'response_epoch_matched': r['response_epoch_matched'],
                           'sha256': r['sha256'][:16], 'provider': r['provider']}
                          for r in man['records']]
        out['window'] = man.get('window')
        out['event'] = man.get('event')
    return out


@app.post('/api/historical/replay/start')
async def historical_replay_start(body: dict):
    nslcs = body.get('nslcs') or []
    if not nslcs:
        raise HTTPException(400, 'nslcs bos olamaz')
    sess, err = replay_engine.start_historical(nslcs, body.get('start_utc'), body.get('end_utc'),
                                               float(body.get('speed', 1.0)), _replay_broadcast)
    if err:
        raise HTTPException(400, err)
    return sess.info()


@app.post('/api/historical/replay/stop')
def historical_replay_stop():
    return {'stopped': replay_engine.stop_historical()}


@app.get('/api/historical/replay/status')
def historical_replay_status():
    s = replay_engine.historical_status()
    return s if s else {'status': 'NONE'}


# ---------------- WebSocket ----------------

REPLAY_SUBS = set()
LOOP = None


def _replay_broadcast(frame):
    """Replay thread'inden WS abonelerine guvenli gonderim."""
    if LOOP is None or not REPLAY_SUBS:
        return
    msg = _json_dumps(frame)

    async def _push():
        dead = []
        for ws in list(REPLAY_SUBS):
            try:
                await asyncio.wait_for(ws.send_text(msg), timeout=2.0)
            except Exception:
                dead.append(ws)
        for ws in dead:
            REPLAY_SUBS.discard(ws)

    asyncio.run_coroutine_threadsafe(_push(), LOOP)


def _json_dumps(obj):
    import json
    return json.dumps(obj, ensure_ascii=False)


@app.websocket('/ws')
async def ws(websocket: WebSocket, mode: str = 'live'):
    """Canli durum ya da replay akisi. Yavas istemci 2 s gecikirse dusurulur;
    canli motor bloke edilmez (Gorev 023)."""
    global LOOP
    await websocket.accept()
    if LOOP is None:
        LOOP = asyncio.get_running_loop()
    try:
        if mode == 'replay':
            REPLAY_SUBS.add(websocket)
            await websocket.send_text(_json_dumps(
                {'type': 'replay_hello', 'note': 'REPLAY modu — tarihsel kayıt akışı'}))
            while True:
                await asyncio.sleep(1.0)  # replay frame'leri _replay_broadcast ile gelir
                s = replay_engine.status()
                if s and s['status'] in ('COMPLETED', 'STOPPED', 'NO_DATA', 'ERROR'):
                    await websocket.send_text(_json_dumps({'type': 'replay_end', 'status': s['status']}))
                    break
        else:
            while True:
                await asyncio.wait_for(websocket.send_text(_json_dumps(engine.snapshot())), timeout=2.0)
                await asyncio.sleep(1.0)
    except (WebSocketDisconnect, asyncio.TimeoutError, Exception):
        pass
    finally:
        REPLAY_SUBS.discard(websocket)


# ---------------- Statik kok (kokpit) ----------------
app.mount('/', StaticFiles(directory=str(ROOT / 'static'), html=True), name='static')
