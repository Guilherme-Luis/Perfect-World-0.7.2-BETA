"""Tiny SQLite storage for accounts and characters."""
import sqlite3, time, threading
from .protocols import RoleInfo
from .octets import Writer, Reader

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
    userid   INTEGER PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    created  INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS roles(
    roleid   INTEGER PRIMARY KEY,
    userid   INTEGER NOT NULL,
    name     TEXT UNIQUE NOT NULL,
    info     BLOB NOT NULL,          -- marshalled RoleInfo
    exp      INTEGER NOT NULL DEFAULT 0,
    sp       INTEGER NOT NULL DEFAULT 0,
    money    INTEGER NOT NULL DEFAULT 0,
    deleted  INTEGER NOT NULL DEFAULT 0,
    ui_config   BLOB NOT NULL DEFAULT x'',
    help_states BLOB NOT NULL DEFAULT x'',
    blob_data   TEXT NOT NULL DEFAULT '{}'
);
"""

USERID_STEP = 16          # PW convention: roleid = userid + slot, userid multiple of 16
MAX_ROLES = 8


class DB:
    def __init__(self, path):
        self.c = sqlite3.connect(path, check_same_thread=False)
        self.c.executescript(SCHEMA)
        cols = {r[1] for r in self.c.execute('PRAGMA table_info(roles)')}
        for col, decl in (('ui_config', "BLOB NOT NULL DEFAULT x''"), ('help_states', "BLOB NOT NULL DEFAULT x''"),
                          ('blob_data', "TEXT NOT NULL DEFAULT '{}'")):
            if col not in cols:
                self.c.execute(f'ALTER TABLE roles ADD COLUMN {col} {decl}')
        self.c.commit()
        self.lock = threading.Lock()

    def get_or_create_account(self, username: str) -> int:
        with self.lock:
            row = self.c.execute('SELECT userid FROM accounts WHERE username=?', (username,)).fetchone()
            if row:
                return row[0]
            last = self.c.execute('SELECT MAX(userid) FROM accounts').fetchone()[0] or 1008
            userid = last + USERID_STEP
            self.c.execute('INSERT INTO accounts VALUES(?,?,?)', (userid, username, int(time.time())))
            self.c.commit()
            return userid

    def roles(self, userid):
        rows = self.c.execute('SELECT info FROM roles WHERE userid=? AND deleted=0 ORDER BY roleid', (userid,)).fetchall()
        return [RoleInfo.unmarshal(Reader(r[0])) for r in rows]

    def role(self, roleid):
        r = self.c.execute('SELECT info, exp, sp, money, userid FROM roles WHERE roleid=?', (roleid,)).fetchone()
        if not r:
            return None
        return RoleInfo.unmarshal(Reader(r[0])), {'exp': r[1], 'sp': r[2], 'money': r[3], 'userid': r[4]}

    def name_taken(self, name: str):
        return self.c.execute('SELECT 1 FROM roles WHERE name=?', (name,)).fetchone() is not None

    def create_role(self, userid, ri: RoleInfo, name: str):
        with self.lock:
            used = {r[0] for r in self.c.execute('SELECT roleid FROM roles WHERE userid=?', (userid,))}
            for slot in range(MAX_ROLES):
                if userid + slot not in used:
                    ri.roleid = userid + slot
                    break
            else:
                return None
            w = Writer(); ri.marshal(w)
            self.c.execute('INSERT INTO roles(roleid,userid,name,info) VALUES(?,?,?,?)', (ri.roleid, userid, name, w.bytes()))
            self.c.commit()
            return ri.roleid

    def save_role(self, ri: RoleInfo, **extra):
        with self.lock:
            w = Writer(); ri.marshal(w)
            self.c.execute('UPDATE roles SET info=? WHERE roleid=?', (w.bytes(), ri.roleid))
            for k, v in extra.items():
                if k in ('exp', 'sp', 'money'):
                    self.c.execute(f'UPDATE roles SET {k}=? WHERE roleid=?', (v, ri.roleid))
            self.c.commit()

    def get_blob(self, roleid, col):
        r = self.c.execute(f'SELECT {col} FROM roles WHERE roleid=?', (roleid,)).fetchone()
        return bytes(r[0]) if r else b''

    def set_blob(self, roleid, col, data):
        with self.lock:
            self.c.execute(f'UPDATE roles SET {col}=? WHERE roleid=?', (data, roleid))
            self.c.commit()

    def get_json(self, roleid):
        import json
        r = self.c.execute('SELECT blob_data FROM roles WHERE roleid=?', (roleid,)).fetchone()
        try:
            return json.loads(r[0]) if r and r[0] else {}
        except ValueError:
            return {}

    def set_json(self, roleid, data):
        import json
        with self.lock:
            self.c.execute('UPDATE roles SET blob_data=? WHERE roleid=?', (json.dumps(data), roleid))
            self.c.commit()

    def delete_role(self, roleid):
        with self.lock:
            self.c.execute('DELETE FROM roles WHERE roleid=?', (roleid,))
            self.c.commit()
