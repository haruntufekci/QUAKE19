"""QUAKE19 IGNITION 002 — SeedLink istemcisi.
Coklu kanal aboneligi tek baglanti uzerinden (kanit: evidence/pilot5_test.txt).
Yeniden baglanma: exponential backoff + jitter, sinirli.
"""
import socket, time, random, threading
from collections import deque
from . import config

PACKET_SIZE = 520


class ConnectionEvent:
    def __init__(self, on_log=None):
        self.events = deque(maxlen=500)
        self.on_log = on_log

    def log(self, kind, detail):
        rec = {'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               'kind': kind, 'detail': detail}
        self.events.append(rec)
        if self.on_log:
            try:
                self.on_log(rec)
            except Exception:
                pass

    def recent(self, n=50):
        return list(self.events)[-n:]


class SeedLinkClient:
    """Tek baglanti, coklu istasyon/kanal aboneligi, kontrollu yeniden baglanma."""

    def __init__(self, subscriptions, on_connection_log=None):
        self.subs = subscriptions
        self.conn_events = ConnectionEvent(on_log=on_connection_log)
        self.attempt = 0          # ardisik basarisiz deneme sayisi
        self.backoff = 1.0        # s
        self.stop = threading.Event()
        self.connected_since = None

    def _connect(self):
        s = socket.create_connection((config.SEEDLINK_HOST, config.SEEDLINK_PORT), 15)
        s.settimeout(30)
        f = s.makefile('rb')
        for net, sta, loc, cha in self.subs:
            s.sendall(f'STATION {sta} {net}\r'.encode())
            if f.readline().strip() != b'OK':
                s.close(); raise RuntimeError(f'Station reddedildi: {sta}')
            sel = f'SELECT {loc}{cha}.D'
            s.sendall((sel + '\r').encode())
            if f.readline().strip() != b'OK':
                s.close(); raise RuntimeError(f'Secici reddedildi: {sel}')
        s.sendall(b'DATA\r')
        if f.readline().strip() != b'OK':
            s.close(); raise RuntimeError('DATA reddedildi')
        s.sendall(b'END\r')
        return s, f

    def stream(self):
        """Ham SeedLink paketleri (miniSEED payload) uretir. Sonsuz dongu degildir:
        hata durumunda geri doner; cagiran taraf backoff ile yeniden dener."""
        try:
            s, f = self._connect()
        except Exception as exc:
            self.conn_events.log('CONNECT_FAIL', str(exc))
            raise
        self.attempt = 0
        self.backoff = 1.0
        self.connected_since = time.time()
        self.conn_events.log('CONNECTED', f'{config.SEEDLINK_HOST}:{config.SEEDLINK_PORT}, {len(self.subs)} kanal aboneligi')
        try:
            while not self.stop.is_set():
                pkt = f.read(PACKET_SIZE)
                if len(pkt) != PACKET_SIZE or not pkt.startswith(b'SL'):
                    raise ValueError('Gecersiz SeedLink paketi')
                self.last_read = time.monotonic()
                yield pkt[8:]
        except (TimeoutError, socket.timeout):
            self.conn_events.log('TIMEOUT', '30 s paket yok')
            raise
        except (EOFError, OSError, ValueError) as exc:
            self.conn_events.log('DISCONNECT', str(exc))
            raise
        finally:
            try: s.close()
            except Exception: pass
            self.connected_since = None

    def next_backoff(self):
        """Exponential backoff + jitter (1..300 s), kontrolsuz dongu yok."""
        self.attempt += 1
        delay = min(300.0, self.backoff * (1.0 + random.uniform(0, 0.3)))
        self.backoff = min(self.backoff * 2.0, 300.0)
        self.conn_events.log('RECONNECT_WAIT', f'deneme {self.attempt}, {delay:.1f} s sonra')
        return delay
