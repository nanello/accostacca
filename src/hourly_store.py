# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local hourly parking, independent of the website and booking database."""
from pathlib import Path
from app_paths import data_dir
from datetime import datetime
import secrets
import sqlite3
import time
import math
import re
import json
from decimal import Decimal,InvalidOperation
from contextlib import contextmanager

import operating_settings as settings
CATEGORIES=settings.categories()

def fixed_money(value):
    try:
        amount=Decimal(str(value).replace(',','.'))
        if not amount.is_finite() or amount<0 or amount>Decimal('99999999.99') or amount!=amount.quantize(Decimal('.01')): raise InvalidOperation()
    except InvalidOperation: raise ValueError('Inserisci un importo fisso valido con massimo due decimali.') from None
    return int(amount*100)

def total(row,now):
    if row['ended_at'] is not None: return row['charged_hours'],row['amount_cents']
    if now<row['started_at']: raise ValueError('Controlla data e ora del PC: l’uscita precede l’ingresso.')
    if row.get('fixed_cents') is not None: return 0,row['fixed_cents']
    return charge(row['started_at'],now,row['rate_cents'],row.get('grace_seconds',300))

def charge(start,end,rate_cents,grace_seconds=300):
    if end<start: raise ValueError('L’orologio del PC precede l’ingresso. Controlla data e ora prima di chiudere.')
    seconds=end-start
    # First hour is always due; five minutes before every subsequent hour.
    hours=max(1,math.ceil((seconds-grace_seconds)/3600))
    return hours,hours*rate_cents

def plate_value(value):
    plate=re.sub(r'[\s-]+','',str(value)).upper()
    if not re.fullmatch(r'[A-Z0-9]{3,15}',plate): raise ValueError('Inserisci una targa valida, da 3 a 15 lettere o numeri.')
    return plate

class HourlyStore:
    def __init__(self,directory=None):
        self.path=(Path(directory) if directory is not None else data_dir())/'parcheggio-orario.sqlite3'
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS stays (
                code TEXT PRIMARY KEY,plate TEXT NOT NULL,category TEXT NOT NULL,
                rate_cents INTEGER NOT NULL CHECK(rate_cents>0),started_at REAL NOT NULL,
                ended_at REAL,charged_hours INTEGER,amount_cents INTEGER)''')
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS active_plate ON stays(plate) WHERE ended_at IS NULL')
            db.execute('CREATE TABLE IF NOT EXISTS deleted_stays(code TEXT PRIMARY KEY,deleted_at REAL NOT NULL,record_json TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS anonymous_plates(id INTEGER PRIMARY KEY AUTOINCREMENT)')
            if 'fixed_cents' not in [row['name'] for row in db.execute('PRAGMA table_info(stays)')]:
                db.execute('ALTER TABLE stays ADD COLUMN fixed_cents INTEGER')
            for name,definition in [('grace_seconds','INTEGER NOT NULL DEFAULT 300'),('tariff_name',"TEXT NOT NULL DEFAULT ''")]:
                if name not in [r['name'] for r in db.execute('PRAGMA table_info(stays)')]:db.execute('ALTER TABLE stays ADD COLUMN '+name+' '+definition)
            for previous in settings.DEFAULTS['rates']:
                db.execute("UPDATE stays SET tariff_name=? WHERE tariff_name='' AND category=?",(previous['name'],previous['id']))

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=5); db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    def enter(self,plate,category,now=None,fixed_amount=None):
        plate=plate_value(plate) if str(plate).strip() else ''
        config=settings.load(self.path.parent); tariff=settings.rate(category,self.path.parent)
        if not tariff or not tariff['enabled']:raise ValueError('Tariffa non disponibile.')
        fixed=fixed_money(fixed_amount) if tariff['kind']=='fixed' else None
        now=int(time.time() if now is None else now)
        code='OR-'+datetime.fromtimestamp(now).strftime('%Y')+'-'+''.join(secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') for _ in range(10))
        try:
            with self.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if not plate:
                    while True:
                        number=db.execute('INSERT INTO anonymous_plates DEFAULT VALUES').lastrowid
                        plate=f'{number:07d}'
                        if not db.execute('SELECT 1 FROM stays WHERE plate=? UNION ALL SELECT 1 FROM deleted_stays WHERE json_extract(record_json,\'$.plate\')=?',(plate,plate)).fetchone(): break
                db.execute('INSERT INTO stays(code,plate,category,rate_cents,started_at,fixed_cents,grace_seconds,tariff_name) VALUES(?,?,?,?,?,?,?,?)',
                           (code,plate,category,tariff['cents'] or 1,now,fixed,config['grace_minutes']*60 if config['grace_enabled'] else 0,tariff['name']))
        except sqlite3.IntegrityError:
            raise ValueError('Questa targa risulta già in sosta nel parcheggio orario.') from None
        return self.get(code)

    def get(self,code):
        with self.connect() as db:
            row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
        return dict(row) if row else None

    def rows(self,paid=False):
        with self.connect() as db:
            rows=db.execute('SELECT * FROM stays WHERE ended_at IS '+('NOT NULL' if paid else 'NULL')+' ORDER BY started_at DESC').fetchall()
        return [dict(row) for row in rows]

    def close(self,code,now=None):
        now=int(time.time() if now is None else now)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
            if row is None: raise ValueError('Ticket orario non trovato su questo PC.')
            if row['ended_at'] is not None: return dict(row),False
            hours,amount=total(dict(row),now)
            db.execute('UPDATE stays SET ended_at=?,charged_hours=?,amount_cents=? WHERE code=? AND ended_at IS NULL',(now,hours,amount,code))
        return self.get(code),True

    def receipt_data(self,row):
        start=datetime.fromtimestamp(row['started_at'])
        paid=row['ended_at'] is not None
        end=datetime.fromtimestamp(row['ended_at']) if paid else None
        label=row.get('tariff_name') or CATEGORIES.get(row['category'],('Tariffa precedente',0,''))[0]
        return dict(code=row['code'],plate=row['plate'],model=label,status='pagato' if paid else 'checkin',
                    date_in=start.strftime('%Y-%m-%d'),time_in=start.strftime('%H:%M:%S'),
                    date_out=end.strftime('%Y-%m-%d') if end else '',time_out=end.strftime('%H:%M:%S') if end else '',
                    price=(row['amount_cents'] or 0)/100,language='it',local_hourly=True,
                    grace_seconds=row.get('grace_seconds',300),rate_cents=row['rate_cents'],charged_hours=row['charged_hours'],fixed_cents=row.get('fixed_cents'),
                    price_details=('Importo fisso concordato' if row.get('fixed_cents') is not None else f"{row['charged_hours']} {'ora o frazione' if row['charged_hours']==1 else 'ore o frazioni'} × € {row['rate_cents']/100:.2f}" if paid else ''))

    def delete(self,code):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM stays WHERE code=?',(code,)).fetchone()
            if row is None: raise ValueError('Questo parcheggio è già stato eliminato.')
            db.execute('INSERT INTO deleted_stays(code,deleted_at,record_json) VALUES(?,?,?)',(code,int(time.time()),json.dumps(dict(row))))
            db.execute('DELETE FROM stays WHERE code=?',(code,))
