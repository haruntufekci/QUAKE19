"""QUAKE19 IGNITION 004 ADDENDUM 001 — EarthScope SeedLink WebSocket adaptoru.
TCP 18000 bu agdan erisilemedigi icin resmi WebSocket yolu kullanilir:
wss://rtserve.earthscope.org/seedlink (SLPROTO 3.1 uyumlu, dogrulandi).
Sinirlar: tek baglanti, DNS, keepalive 4 dk'dan sik degil, eski sunucu state yok.
"""
import asyncio, threading, time
import websockets
from . import config


class EarthScopeWSReader:
    def __init__(self, subscriptions, on_packet, on_event=None, stop=None):
        self.subs = subscriptions
        self.on_packet = on_packet
        self.on_event = on_event
        self.stop = stop or threading.Event()
        self.connected = False
        self.error = None
        self.packets = 0
        self.reconnects = 0

    def _ev(self, kind, detail):
        if self.on_event:
            try:
                self.on_event({'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                               'kind': kind, 'detail': detail})
            except Exception:
                pass

    async def _main(self):
        backoff = 2.0
        while not self.stop.is_set():
            try:
                async with websockets.connect(config.EARTHSCOPE_WS_URL, open_timeout=15) as w:
                    await w.send(b'HELLO\r')
                    await asyncio.wait_for(w.recv(), timeout=10)
                    n_subs = {}
                    for net, sta, loc, cha in self.subs:
                        if n_subs.get((net, sta)) is None:
                            await w.send(f'STATION {sta} {net}\r'.encode())
                            r1 = await asyncio.wait_for(w.recv(), timeout=10)
                            if r1.strip() != b'OK':
                                self._ev('EARTHSCOPE_STATION_REJECTED', f'{net}.{sta}')
                                continue
                            n_subs[(net, sta)] = True
                        await w.send(f'SELECT {loc}{cha}.D\r'.encode())
                        r2 = await asyncio.wait_for(w.recv(), timeout=10)
                        if r2.strip() != b'OK':
                            self._ev('EARTHSCOPE_SELECT_REJECTED', f'{net}.{sta}.{loc}.{cha}')
                    await w.send(b'DATA\r')
                    await asyncio.wait_for(w.recv(), timeout=10)
                    await w.send(b'END\r')
                    self.connected = True
                    self.error = None
                    backoff = 2.0
                    self._ev('EARTHSCOPE_CONNECTED', f'{config.EARTHSCOPE_WS_URL} ({len(self.subs)} secici, WS)')
                    while not self.stop.is_set():
                        msg = await asyncio.wait_for(w.recv(), timeout=240)  # keepalive < 4 dk
                        if isinstance(msg, str):
                            msg = msg.encode()
                        if len(msg) < 520 or not msg.startswith(b'SL'):
                            continue
                        self.packets += 1
                        try:
                            self.on_packet(msg[8:520])
                        except Exception as exc:
                            self._ev('EARTHSCOPE_PACKET_ERROR', str(exc))
            except Exception as exc:
                self.connected = False
                self.error = str(exc)
                self.reconnects += 1
                self._ev('EARTHSCOPE_DISCONNECT', str(exc))
                if self.stop.is_set():
                    break
                import random
                delay = min(300.0, backoff * (1 + random.uniform(0, 0.3)))
                backoff = min(backoff * 2, 300.0)
                self._ev('EARTHSCOPE_RECONNECT_WAIT', f'{delay:.1f} s')
                t0 = time.time()
                while time.time() - t0 < delay and not self.stop.is_set():
                    await asyncio.sleep(0.2)

    def run(self):
        asyncio.run(self._main())

    def start(self):
        t = threading.Thread(target=self.run, daemon=True)
        t.start()
        return t
