# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local convention parking without prices, separate from other parking data."""
from pathlib import Path
from app_paths import data_dir
from contextlib import contextmanager
from datetime import datetime
import sqlite3,secrets,time
import operating_settings as settings
from hourly_store import plate_value

LIMIT_SECONDS=90*60

def elapsed(row,now=None):
    end=row['ended_at'] if row['ended_at'] is not None else (time.time() if now is None else now)
    return max(0,end-row['started_at'])

def exceeded(row,now=None):
    return bool(row['over_limit']) if row['ended_at'] is not None else elapsed(row,now)>row.get('limit_seconds',LIMIT_SECONDS)

class ConventionStore:
    def __init__(self,directory=None):
        self.path=(Path(directory) if directory is not None else data_dir())/'parcheggio-convenzioni.sqlite3'
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS stays(code TEXT PRIMARY KEY,plate TEXT NOT NULL,
                    started_at REAL NOT NULL,ended_at REAL,over_limit INTEGER NOT NULL DEFAULT 0);
                CREATE UNIQUE INDEX IF NOT EXISTS active_plate ON stays(plate) WHERE ended_at IS NULL;
                CREATE TABLE IF NOT EXISTS anonymous_plates(id INTEGER PRIMARY KEY AUTOINCREMENT);
                CREATE TABLE IF NOT EXISTS deleted_stays(code TEXT PRIMARY KEY,deleted_at REAL NOT NULL,record_json TEXT NOT NULL);
            ''')
            for name,definition in [('convention_id',"TEXT NOT NULL DEFAULT 'base'"),('convention_name',"TEXT NOT NULL DEFAULT 'Convenzione'"),('limit_seconds','INTEGER NOT NULL DEFAULT 5400')]:
                if name not in [r['name'] for r in db.execute('PRAGMA table_info(stays)')]:db.execute('ALTER TABLE stays ADD COLUMN '+name+' '+definition)

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=5); db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    def enter(self,plate='',now=None,convention_id=None):
        config=settings.load(self.path.parent);convention_id=convention_id or config['default_convention']
        convention=next((c for c in config['conventions'] if c['enabled'] and c['id']==convention_id),None)
        if not convention:raise ValueError('Convenzione non disponibile.')
        plate=plate_value(plate) if str(plate).strip() else ''
        now=time.time() if now is None else now
        code='CV-'+datetime.fromtimestamp(now).strftime('%Y')+'-'+''.join(secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(10))
        try:
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if not plate:
                    while True:
                        plate=f"{db.execute('INSERT INTO anonymous_plates DEFAULT VALUES').lastrowid:07d}"
                        if not db.execute('SELECT 1 FROM stays WHERE plate=?',(plate,)).fetchone(): break
                db.execute('INSERT INTO stays(code,plate,started_at,convention_id,convention_name,limit_seconds) VALUES(?,?,?,?,?,?)',(code,plate,now,convention_id,convention['name'],convention['minutes']*60))
        except sqlite3.IntegrityError: raise ValueError('Questa targa risulta già in sosta nella sezione Convenzione.') from None
        return self.get(code)

    def get(self,code):
        with self.connect() as db: row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
        return dict(row) if row else None

    def rows(self,closed=False):
        with self.connect() as db:
            return [dict(row) for row in db.execute('SELECT * FROM stays WHERE ended_at IS '+('NOT NULL' if closed else 'NULL')+' ORDER BY started_at DESC,code')]

    def close(self,code,now=None):
        now=time.time() if now is None else now
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
            if not row: raise ValueError('Ticket convenzione non trovato su questo PC.')
            if row['ended_at'] is not None: return dict(row),False
            if now<row['started_at']: raise ValueError('Controlla l’orologio del PC: l’uscita precede l’ingresso.')
            db.execute('UPDATE stays SET ended_at=?,over_limit=? WHERE code=?',(now,int(now-row['started_at']>row['limit_seconds']),code))
        return self.get(code),True

    def delete(self,code):
        import json
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
            if not row: raise ValueError('Convenzione già eliminata o non trovata.')
            db.execute('INSERT INTO deleted_stays(code,deleted_at,record_json) VALUES(?,?,?)',(code,time.time(),json.dumps(dict(row))))
            db.execute('DELETE FROM stays WHERE code=?',(code,))

    def receipt_data(self,row):
        return dict(_convention_ticket=True,code=row['code'],plate=row['plate'],started_at=row['started_at'],convention_name=row.get('convention_name','Convenzione'))
