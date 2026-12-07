# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Independent local daily bookings: integer pricing, snapshots and transactional checkout."""
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime,timedelta
from decimal import Decimal,InvalidOperation
import sqlite3,json,secrets,string,hashlib,re,threading
from app_paths import data_dir
import operating_settings as settings

EDITABLE={'name','email','phone','plate','model','note','date_in','time_in','date_out','time_out','price','language'}
PERIOD={'date_in','time_in','date_out','time_out'}
ARCHIVE_SCOPE='accosta-local-bookings:v1'

def money(value):
    try:
        amount=Decimal(str(value).replace(',','.'))
        if not amount.is_finite() or amount<0 or amount>Decimal('99999999.99') or amount!=amount.quantize(Decimal('.01')):raise ValueError()
        return int(amount*100)
    except (InvalidOperation,ValueError):raise ValueError('Importo non valido: usa al massimo due decimali.') from None

def formatted(cents):return f'{cents//100}.{cents%100:02d}'

def stamp(day,clock):
    if not isinstance(day,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day) or not isinstance(clock,str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',clock):raise ValueError('Data o ora non valida.')
    try:return datetime.fromisoformat(day+'T'+clock)
    except ValueError:raise ValueError('Data o ora non valida.') from None

def price_for(start,end,tariff):
    seconds=int((end-start).total_seconds())
    if seconds<0:raise ValueError('La partenza non può precedere l’arrivo.')
    days=max(1,seconds//86400)
    excess=max(0,seconds-days*86400-tariff['grace_minutes']*60)
    hours=(excess+3599)//3600
    supplement=min(hours*tariff['extra_cents'],tariff['extra_cap_cents'])
    cents=days*tariff['cents']+supplement
    if cents>9999999999:raise ValueError('Periodo o importo eccessivo.')
    detail=f"{days} × 24 ore a EUR {formatted(tariff['cents'])}"
    if hours:detail+=f" + {hours} ore o frazioni oltre {tariff['grace_minutes']} min di tolleranza: EUR {formatted(supplement)} (massimo EUR {formatted(tariff['extra_cap_cents'])})"
    return formatted(cents),detail

class LocalBookingStore:
    def __init__(self,directory=None,clock=datetime.now):
        self.directory=Path(directory) if directory is not None else data_dir();self.directory.mkdir(parents=True,exist_ok=True)
        self.path=self.directory/'prenotazioni-locali.sqlite3';self.clock=clock
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE NOT NULL,request_key TEXT UNIQUE NOT NULL,request_payload TEXT NOT NULL,payload TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0)')
    @contextmanager
    def connect(self,write=False):
        db=sqlite3.connect(self.path,timeout=15);db.row_factory=sqlite3.Row
        try:
            if write:db.execute('BEGIN IMMEDIATE')
            yield db;db.commit()
        except BaseException:db.rollback();raise
        finally:db.close()
    def now(self):return self.clock().replace(second=0,microsecond=0)
    def _record(self,db,booking_id):
        record=db.execute('SELECT * FROM bookings WHERE id=?',(booking_id,)).fetchone()
        if record is None:raise ValueError('Prenotazione locale non trovata.')
        return record
    def _row(self,record):
        row=json.loads(record['payload']);row.update(id=record['id'],code=record['code'],_revision=record['revision'],local_booking=True)
        return row
    def _save(self,db,record,row):
        row=dict(row);row.pop('_revision',None);row['updated_at']=self.clock().isoformat(timespec='seconds')
        db.execute('UPDATE bookings SET payload=?,revision=revision+1 WHERE id=?',(json.dumps(row,ensure_ascii=False,sort_keys=True),record['id']))
        return self._row(self._record(db,record['id']))
    def get(self,booking_id):
        with self.connect() as db:return self._row(self._record(db,booking_id))
    def by_code(self,code):
        with self.connect() as db:
            record=db.execute('SELECT * FROM bookings WHERE code=?',(str(code).upper(),)).fetchone()
            if record is None:raise ValueError('Prenotazione non trovata nell’archivio locale. Verifica la modalità selezionata.')
            return self._row(record)
    def all(self):
        with self.connect() as db:return [self._row(r) for r in db.execute('SELECT * FROM bookings ORDER BY id')]
    def _tariff(self,category):
        value=settings.load(self.directory)
        rate=next((r for r in value['daily_rates'] if r['id']==category and r['enabled']),None)
        if rate is None:raise ValueError('Tariffa giornaliera non disponibile. Verifica le impostazioni.')
        return dict(rate,grace_minutes=value['daily_grace_minutes'],extra_cents=value['daily_extra_cents'],extra_cap_cents=value['daily_extra_cap_cents'])
    def _validate(self,data,allow_zero=False):
        from booking_editor import normalized
        values=dict(data)
        for key in ('date_in','date_out'):
            # Validate the API's canonical date before translating for the UI validator.
            stamp(values.get(key),values.get('time_'+key[5:]))
            values[key]=datetime.strptime(values[key],'%Y-%m-%d').strftime('%d/%m/%Y')
        equal=allow_zero and values['date_in']==values['date_out'] and values['time_in']==values['time_out']
        if equal:
            end=stamp(data['date_out'],data['time_out'])+timedelta(minutes=1)
            values.update(date_out=end.strftime('%d/%m/%Y'),time_out=end.strftime('%H:%M'))
        result=normalized(values)
        if equal:result.update(date_out=data['date_out'],time_out=data['time_out'])
        return result
    def _calculate(self,row,allow_zero=False):
        start=stamp(row['date_in'],row['time_in']);end=stamp(row['date_out'],row['time_out'])
        if end<start or (end==start and not allow_zero):raise ValueError('La partenza deve essere successiva all’arrivo.')
        if row['vehicle_type']=='personalizzato':return formatted(money(row['price'])),'Importo fisso concordato'
        return price_for(start,end,row['_tariff'])
    def quote(self,data):
        if data.get('parking_type','daily')!='daily':raise ValueError('Le prenotazioni locali sono giornaliere.')
        row=dict(data)
        if data.get('booking_id'):
            original=self.get(data['booking_id'])
            if row.get('vehicle_type')!=original['vehicle_type']:raise ValueError('La categoria della prenotazione non può cambiare.')
            row=dict(original,**{k:v for k,v in data.items() if k in PERIOD})
        elif row.get('vehicle_type')!='personalizzato':row['_tariff']=self._tariff(row.get('vehicle_type'))
        price,details=self._calculate(row)
        return dict(price=price,price_details=details)
    def create(self,data):
        data=dict(data);data.pop('action',None);data['language']=data.pop('lang',data.get('language','it'))
        request=data.pop('request_key','')
        if not isinstance(request,str) or not 1<=len(request)<=100:raise ValueError('Identificativo richiesta mancante o non valido.')
        allowed=EDITABLE|{'vehicle_type','parking_type'}
        if set(data)-allowed:raise ValueError('Campi prenotazione non consentiti.')
        if data.get('parking_type','daily')!='daily':raise ValueError('Sono disponibili solo prenotazioni giornaliere.')
        values=self._validate(data)
        original=json.dumps(values,sort_keys=True,ensure_ascii=False)
        with self.connect(write=True) as db:
            existing=db.execute('SELECT * FROM bookings WHERE request_key=?',(request,)).fetchone()
            if existing:
                if existing['request_payload']!=original:raise ValueError('Questa richiesta è già stata usata per dati diversi.')
                return self._row(existing)
            row=dict(values,status='confermata',parking_type='daily',local_booking=True,_email_status='local',created_at=self.clock().isoformat(timespec='seconds'))
            if row['vehicle_type']!='personalizzato':row['_tariff']=self._tariff(row['vehicle_type'])
            row['price'],row['price_details']=self._calculate(row)
            row['scheduled_date_out']=row['date_out'];row['scheduled_time_out']=row['time_out']
            while True:
                code='GP-'+str(self.now().year)+'-'+''.join(secrets.choice(string.ascii_uppercase+string.digits) for _ in range(10))
                if not db.execute('SELECT 1 FROM bookings WHERE code=?',(code,)).fetchone():break
            cursor=db.execute('INSERT INTO bookings(code,request_key,request_payload,payload) VALUES(?,?,?,?)',(code,request,original,json.dumps(row,sort_keys=True,ensure_ascii=False)))
            return self._row(self._record(db,cursor.lastrowid))
    def edit(self,booking_id,changes,expected):
        if not isinstance(changes,dict) or set(changes)-EDITABLE:raise ValueError('Modifica non consentita.')
        with self.connect(write=True) as db:
            record=self._record(db,booking_id);row=self._row(record)
            for key,value in expected.items():
                if key not in EDITABLE|{'status'}:raise ValueError('Controllo di modifica non valido.')
                a=str(row.get(key) or '');b=str(value or '')
                different=money(a or '0')!=money(b or '0') if key=='price' else a!=b
                if different:raise ValueError('La prenotazione è cambiata. Cercala nuovamente prima di modificarla.')
            merged=dict(row,**changes)
            validated=self._validate({k:v for k,v in merged.items() if k in EDITABLE|{'vehicle_type','parking_type'}},allow_zero=row['status']=='pagato')
            row.update(validated)
            if row['status']=='checkin' and stamp(row['date_in'],row['time_in'])>self.now():raise ValueError('L’arrivo effettivo non può essere futuro.')
            if row['vehicle_type']!='personalizzato' or PERIOD.intersection(changes):row['price'],row['price_details']=self._calculate(row,allow_zero=row['status']=='pagato')
            else:row['price']=formatted(money(row['price']));row['price_details']='Importo fisso concordato'
            if row['status']!='pagato':
                row['scheduled_date_out']=row['date_out'];row['scheduled_time_out']=row['time_out']
            elif PERIOD.intersection(changes):
                end=stamp(row['date_out'],row['time_out'])
                if end>self.now():raise ValueError('Il pagamento non può essere futuro.')
                row['paid_at']=end.isoformat(timespec='minutes')
            return self._save(db,record,row)
    def advance(self,booking_id,expected_status):
        if expected_status=='checkin':return self.checkout(booking_id,self.checkout_preview(booking_id))
        if expected_status!='confermata':raise ValueError('Prenotazione già chiusa o stato non valido.')
        with self.connect(write=True) as db:
            record=self._record(db,booking_id);row=self._row(record)
            if row['status']!=expected_status:raise ValueError('Stato già cambiato. Cerca nuovamente la prenotazione.')
            row['_before_checkin']={k:row[k] for k in ('date_in','time_in')}
            row.update(status='checkin',date_in=self.now().strftime('%Y-%m-%d'),time_in=self.now().strftime('%H:%M'))
            if stamp(row['date_out'],row['time_out'])>self.now():row['price'],row['price_details']=self._calculate(row)
            return self._save(db,record,row)
    def undo_arrival(self,booking_id):
        with self.connect(write=True) as db:
            record=self._record(db,booking_id);row=self._row(record)
            if row['status']!='checkin':raise ValueError('Puoi annullare solo un arrivo in sosta.')
            row.update(row.pop('_before_checkin',{}));row['status']='confermata';row['price'],row['price_details']=self._calculate(row)
            return self._save(db,record,row)
    def _preview(self,row,effective_at=None):
        when=self.now() if effective_at is None else stamp(effective_at[:10],effective_at[11:]) if isinstance(effective_at,str) and len(effective_at)==16 and effective_at[10]=='T' else None
        if when is None or when>self.now():raise ValueError('Scegli una data e ora di pagamento valide, non future.')
        if row['status']!='checkin':raise ValueError('La prenotazione non è più in sosta.')
        candidate=dict(row,date_out=when.strftime('%Y-%m-%d'),time_out=when.strftime('%H:%M'))
        price,details=self._calculate(candidate,allow_zero=True)
        try:planned=self._calculate(row)[0]
        except ValueError:planned=None
        signature=hashlib.sha256(json.dumps(dict(row=row,effective_at=when.isoformat(timespec='minutes'),price=price),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        return dict(booking=row,price=price,price_details=details,planned_price=planned,effective_at=when.isoformat(timespec='minutes'),signature=signature)
    def checkout_preview(self,booking_id,effective_at=None):return self._preview(self.get(booking_id),effective_at)
    def checkout(self,booking_id,quote):
        with self.connect(write=True) as db:
            record=self._record(db,booking_id);row=self._row(record);fresh=self._preview(row,quote.get('effective_at'))
            if fresh['signature']!=quote.get('signature') or fresh['price']!=quote.get('price'):raise ValueError('Il totale o la prenotazione sono cambiati. Cerca nuovamente la prenotazione.')
            when=fresh['effective_at'];row.update(status='pagato',date_out=when[:10],time_out=when[11:],price=fresh['price'],price_details=fresh['price_details'],paid_at=when,payment_recorded_at=self.clock().isoformat(timespec='seconds'),_closure_email_status='local')
            return self._save(db,record,row)

class LocalBookingClient:
    """Callback-compatible adapter: all database work runs outside the Tk thread."""
    is_local=True
    def __init__(self,dispatch=lambda fn:fn(),directory=None):self.dispatch=dispatch;self.store=LocalBookingStore(directory)
    def _call(self,fn,callback=None,error_callback=None):
        def run():
            try:result=fn()
            except Exception as error:
                if error_callback:self.dispatch(lambda message=str(error):error_callback(message))
            else:
                if callback:self.dispatch(lambda value=result:callback(value))
        threading.Thread(target=run,daemon=True).start()
    def get_all(self,callback,error_callback=None):self._call(self.store.all,callback,error_callback)
    def get_by_id(self,booking_id,callback,error_callback=None):self._call(lambda:self.store.get(booking_id),callback,error_callback)
    def get_by_code(self,code,callback,error_callback=None):self._call(lambda:self.store.by_code(code),callback,error_callback)
    def create(self,data,callback=None,error_callback=None):self._call(lambda:self.store.create(dict(data)),callback,error_callback)
    def quote(self,data,callback=None,error_callback=None):self._call(lambda:self.store.quote(dict(data)),callback,error_callback)
    def edit(self,booking_id,changes,expected,callback=None,error_callback=None):self._call(lambda:self.store.edit(booking_id,dict(changes),dict(expected)),callback,error_callback)
    def advance(self,booking_id,expected_status,callback=None,error_callback=None):self._call(lambda:self.store.advance(booking_id,expected_status),callback,error_callback)
    def update(self,booking_id,data,callback=None,error_callback=None):
        if data=={'status':'confermata'}:self._call(lambda:self.store.undo_arrival(booking_id),callback,error_callback)
        elif error_callback:self.dispatch(lambda:error_callback('Usa Dettagli / Modifica per modificare una prenotazione locale.'))
    def checkout_preview(self,booking_id,effective_at=None,callback=None,error_callback=None):self._call(lambda:self.store.checkout_preview(booking_id,effective_at),callback,error_callback)
    def checkout(self,booking_id,quote,callback=None,error_callback=None):self._call(lambda:self.store.checkout(booking_id,dict(quote)),callback,error_callback)
