"""QUAKE19 IGNITION 002 — SQLite sicil (Gorev 022).
Mevcut `packet` tablosu geriye uyumlu korunur; yeni tablolar migration ile eklenir.
Migration oncesi bir kez guvenli yedek alinir. Tek yazici + WAL.
Ham ornekler SQLite'a yazilmaz; miniSEED arsivde kalir.
"""
import sqlite3, threading, shutil, time
from pathlib import Path
from . import config

MIGRATION_FLAG = 'migration_002_done'


class Registry:
    def __init__(self, db_path=None):
        self.path = Path(db_path or (config.DATA / 'registry.sqlite'))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existing = self.path.exists()
        if existing:
            backup = self.path.with_name('registry_backup_pre_ignition002.sqlite')
            if not backup.exists():  # bir kez yedekle
                shutil.copy2(self.path, backup)
                self.backup_path = backup
            else:
                self.backup_path = backup
        else:
            self.backup_path = None
        self.lock = threading.Lock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=NORMAL')
        self._migrate(existing)

    def _migrate(self, existing):
        with self.lock:
            self.db.execute('''CREATE TABLE IF NOT EXISTS packet (
                sha TEXT PRIMARY KEY, channel TEXT, start_utc TEXT, end_utc TEXT,
                sds TEXT, received_epoch REAL)''')
            self.db.execute('''CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)''')
            done = self.db.execute('SELECT value FROM meta WHERE key=?', (MIGRATION_FLAG,)).fetchone()
            if not done:
                self.db.execute('''CREATE TABLE IF NOT EXISTS channel_state (
                    nslc TEXT PRIMARY KEY, status TEXT, last_end_utc TEXT,
                    last_data_epoch REAL, quality_flags TEXT, updated_epoch REAL)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS quality_event (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, utc TEXT, nslc TEXT,
                    code TEXT, detail TEXT)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS connection_event (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, utc TEXT, kind TEXT, detail TEXT)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS calibration_run (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, utc TEXT, nslc TEXT, mode TEXT,
                    ok INTEGER, unit TEXT, detail TEXT)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS system_health (
                    epoch REAL PRIMARY KEY, cpu REAL, ram REAL, disk_free REAL, sds_mb REAL)''')
                self.db.execute('''CREATE TABLE IF NOT EXISTS replay_session (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, nslc TEXT, start_utc TEXT,
                    end_utc TEXT, speed REAL, status TEXT, created_utc TEXT)''')
                self.db.execute('INSERT OR REPLACE INTO meta VALUES (?,?)', (MIGRATION_FLAG, time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
                self.db.commit()

    # --- yazma (tek yazici kilidi ile) ---
    def execute(self, sql, params=()):
        with self.lock:
            cur = self.db.execute(sql, params)
            self.db.commit()
            return cur

    def packet_seen(self, sha):
        with self.lock:
            return self.db.execute('SELECT 1 FROM packet WHERE sha=?', (sha,)).fetchone()

    def insert_packet(self, sha, channel, start_utc, end_utc, sds, received):
        with self.lock:
            self.db.execute('INSERT OR IGNORE INTO packet VALUES (?,?,?,?,?,?)',
                            (sha, channel, start_utc, end_utc, sds, received))
            self.db.commit()

    def log_quality(self, nslc, events):
        ts = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        with self.lock:
            self.db.executemany('INSERT INTO quality_event (utc,nslc,code,detail) VALUES (?,?,?,?)',
                                [(ts, nslc, c, d) for c, d in events])
            self.db.commit()

    def update_channel_state(self, nslc, status, last_end_utc, last_data_epoch, quality_flags):
        with self.lock:
            self.db.execute('INSERT OR REPLACE INTO channel_state VALUES (?,?,?,?,?,?)',
                            (nslc, status, last_end_utc, last_data_epoch, quality_flags, time.time()))
            self.db.commit()

    def log_connection(self, kind, detail):
        ts = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        with self.lock:
            self.db.execute('INSERT INTO connection_event (utc,kind,detail) VALUES (?,?,?)', (ts, kind, detail))
            self.db.commit()

    def log_calibration(self, nslc, mode, ok, unit, detail):
        ts = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        with self.lock:
            self.db.execute('INSERT INTO calibration_run (utc,nslc,mode,ok,unit,detail) VALUES (?,?,?,?,?,?)',
                            (ts, nslc, mode, 1 if ok else 0, unit, detail))
            self.db.commit()

    def log_system(self, cpu, ram, disk_free, sds_mb):
        with self.lock:
            self.db.execute('INSERT OR REPLACE INTO system_health VALUES (?,?,?,?,?)',
                            (time.time(), cpu, ram, disk_free, sds_mb))
            self.db.commit()

    def create_replay_session(self, nslc, start_utc, end_utc, speed):
        ts = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        with self.lock:
            cur = self.db.execute('INSERT INTO replay_session (nslc,start_utc,end_utc,speed,status,created_utc) VALUES (?,?,?,?,?,?)',
                                  (nslc, start_utc, end_utc, speed, 'RUNNING', ts))
            self.db.commit()
            return cur.lastrowid

    def finish_replay_session(self, sid, status):
        with self.lock:
            self.db.execute('UPDATE replay_session SET status=? WHERE id=?', (status, sid))
            self.db.commit()

    # --- okuma ---
    def query(self, sql, params=()):
        with self.lock:
            return self.db.execute(sql, params).fetchall()

    def integrity_check(self):
        with self.lock:
            return self.db.execute('PRAGMA integrity_check').fetchone()[0]

    def packet_count(self):
        with self.lock:
            return self.db.execute('SELECT COUNT(*) FROM packet').fetchone()[0]

    def close(self):
        with self.lock:
            self.db.commit()
            self.db.close()
