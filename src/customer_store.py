# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local monthly customers, vehicles, billing periods and payment history."""
from pathlib import Path
from app_paths import data_dir
from contextlib import contextmanager,closing
from datetime import date,datetime,timedelta
from decimal import Decimal,InvalidOperation
import calendar,json,re,sqlite3
from hourly_store import plate_value

def money(value):
    try:
        amount=Decimal(str(value).replace(',','.'))
        if not amount.is_finite() or amount<=0 or amount>Decimal('999999.99') or amount!=amount.quantize(Decimal('.01')): raise InvalidOperation()
    except InvalidOperation: raise ValueError('Inserisci un importo mensile valido, maggiore di zero e con massimo due decimali.') from None
    return int(amount*100)

def month_date(base,offset,day=None):
    absolute=base.year*12+base.month-1+offset; year,month=divmod(absolute,12); month+=1
    return date(year,month,min(day or base.day,calendar.monthrange(year,month)[1]))

def periods_for(client,year):
    if not 1900<=year<=9998: raise ValueError('Anno non valido.')
    first=date.fromisoformat(client['starts_on']); until=date(year,12,31); beginning=date(year,1,1)
    result=[]
    if client['billing_mode']=='calendar':
        for month in range(1,13):
            start=date(year,month,1); end=month_date(start,1)-timedelta(days=1)
            if start>=first: result.append((start,end))
    else:
        # Renewal is an anniversary of the original day, never a 30-day block.
        # first_end_on is retained for historical compatibility, not as a new anchor.
        offset=max(0,(year-first.year)*12+1-first.month-1)
        while True:
            start=month_date(first,offset,first.day)
            if start>until: break
            end=month_date(first,offset+1,first.day)-timedelta(days=1)
            if end>=beginning: result.append((start,end))
            offset+=1
    return result

class CustomerStore:
    def __init__(self,directory=None):
        self.path=(Path(directory) if directory is not None else data_dir())/'anagrafica-clienti.sqlite3'
        if self.path.exists():
            # A normal connection lets SQLite recover a hot journal after a power loss.
            with closing(sqlite3.connect(self.path,timeout=5)) as existing:
                columns={row[1] for row in existing.execute('PRAGMA table_info(customers)')}
                if columns and not {'first_name','last_name'}.issubset(columns):
                    backups=self.path.parent/'backup-aggiornamenti'; backups.mkdir(exist_ok=True)
                    snapshot=backups/('anagrafica-prima-1.0.1-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
                    with closing(sqlite3.connect(snapshot)) as target: existing.backup(target)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS customers(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE,name TEXT NOT NULL,address TEXT NOT NULL,
                    mobile TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',billing_mode TEXT NOT NULL,
                    starts_on TEXT NOT NULL,first_end_on TEXT NOT NULL,monthly_cents INTEGER NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,inactive_on TEXT,revision INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS vehicles(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id INTEGER NOT NULL REFERENCES customers(id),plate TEXT NOT NULL,model TEXT NOT NULL DEFAULT '',UNIQUE(customer_id,plate));
                CREATE TABLE IF NOT EXISTS customer_fees(customer_id INTEGER NOT NULL REFERENCES customers(id),effective_on TEXT NOT NULL,amount_cents INTEGER NOT NULL,PRIMARY KEY(customer_id,effective_on));
                CREATE TABLE IF NOT EXISTS monthly_payments(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id INTEGER NOT NULL REFERENCES customers(id),period_start TEXT NOT NULL,period_end TEXT NOT NULL,due_cents INTEGER NOT NULL,amount_cents INTEGER NOT NULL,paid_on TEXT NOT NULL,recorded_at TEXT NOT NULL,UNIQUE(customer_id,period_start));
                CREATE TABLE IF NOT EXISTS customer_audit(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id INTEGER NOT NULL,action TEXT NOT NULL,payload TEXT NOT NULL,recorded_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS customer_operators(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1);
            ''')
            if 'recorded_by' not in [row['name'] for row in db.execute('PRAGMA table_info(monthly_payments)')]:
                db.execute('ALTER TABLE monthly_payments ADD COLUMN recorded_by TEXT')
                db.execute('ALTER TABLE monthly_payments ADD COLUMN operator_id INTEGER')
            columns={row['name'] for row in db.execute('PRAGMA table_info(customers)')}
            if not {'first_name','last_name'}.issubset(columns):
                if not db.in_transaction: db.execute('BEGIN IMMEDIATE')
                for field in ('first_name','last_name'):
                    if field not in columns: db.execute(f"ALTER TABLE customers ADD COLUMN {field} TEXT NOT NULL DEFAULT ''")
                for row in db.execute("SELECT id,name FROM customers WHERE first_name='' AND last_name=''").fetchall():
                    parts=row['name'].strip().split(maxsplit=1)
                    db.execute('UPDATE customers SET first_name=?,last_name=? WHERE id=?',(parts[0] if parts else '',parts[1] if len(parts)>1 else '',row['id']))

    def operators(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute('SELECT * FROM customer_operators WHERE active=1 ORDER BY name COLLATE NOCASE,id')]

    def add_operator(self,name):
        name=str(name).strip()
        if not name or len(name)>60 or name.casefold()=='amministratore': raise ValueError('Inserisci un nome dipendente valido, massimo 60 caratteri.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if any(row['name'].casefold()==name.casefold() for row in db.execute('SELECT name FROM customer_operators WHERE active=1')): raise ValueError('Questo nome è già presente.')
            db.execute('INSERT INTO customer_operators(name) VALUES(?)',(name,))

    def disable_operator(self,operator_id):
        with self.connect() as db: db.execute('UPDATE customer_operators SET active=0 WHERE id=?',(operator_id,))

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=5); db.row_factory=sqlite3.Row; db.execute('PRAGMA foreign_keys=ON')
        try:
            with db: yield db
        finally: db.close()

    def _audit(self,db,customer_id,action,payload):
        db.execute('INSERT INTO customer_audit(customer_id,action,payload,recorded_at) VALUES(?,?,?,?)',(customer_id,action,json.dumps(payload,ensure_ascii=False),datetime.now().isoformat(timespec='seconds')))

    def get(self,customer_id):
        with self.connect() as db:
            row=db.execute('SELECT * FROM customers WHERE id=?',(customer_id,)).fetchone()
            if not row: return None
            result=dict(row)
            result['vehicles']=[dict(plate=v['plate'].upper(),model=v['model'].upper()) for v in db.execute('SELECT plate,model FROM vehicles WHERE customer_id=? ORDER BY id',(customer_id,))]
            result['has_history']=bool(db.execute("SELECT 1 FROM customer_audit WHERE customer_id=? AND action='payment_recorded' LIMIT 1",(customer_id,)).fetchone())
            return result

    def by_code(self,code):
        if not re.fullmatch(r'[0-9]{5,}',str(code)): return None
        with self.connect() as db:
            row=db.execute('SELECT id FROM customers WHERE code=?',(f'{int(code):05d}',)).fetchone()
        return self.get(row['id']) if row else None

    def rows(self,active=True):
        with self.connect() as db:
            ids=[row['id'] for row in db.execute('SELECT id FROM customers WHERE active=? ORDER BY name COLLATE NOCASE,id',(int(active),))]
        return [self.get(customer_id) for customer_id in ids]

    def save(self,values,vehicles,customer_id=None,expected_revision=None):
        if 'first_name' in values or 'last_name' in values:
            first=str(values.get('first_name','')).strip(); last=str(values.get('last_name','')).strip()
        else:
            parts=str(values.get('name','')).strip().split(maxsplit=1)
            first=parts[0] if parts else ''; last=parts[1] if len(parts)>1 else ''
        name=' '.join(part for part in (first,last) if part)
        address=str(values.get('address','')).strip(); mobile=str(values.get('mobile','')).strip()
        notes=str(values.get('notes','')).strip(); mode=values.get('billing_mode','calendar')
        if not first or len(name)>150: raise ValueError('Inserisci il nome del cliente (nome e cognome: massimo 150 caratteri).')
        if not address or len(address)>300: raise ValueError('Inserisci l’indirizzo (massimo 300 caratteri).')
        if mobile and (not re.fullmatch(r'[+\d\s()./\-]{3,30}',mobile) or len(re.sub(r'\D','',mobile))<3): raise ValueError('Inserisci un numero di cellulare valido oppure lascia vuoto.')
        if len(notes)>3000: raise ValueError('Note troppo lunghe (massimo 3000 caratteri).')
        if mode not in ('calendar','rolling'): raise ValueError('Scegli mese intero oppure da data a data.')
        try:
            start=date.fromisoformat(values['starts_on'])
            if mode=='calendar': start=start.replace(day=1); end=month_date(start,1)-timedelta(days=1)
            else: end=date.fromisoformat(values['first_end_on'])
        except (ValueError,KeyError): raise ValueError('Date dell’abbonamento non valide.') from None
        if end<start or (end-start).days>62: raise ValueError('Il primo periodo deve terminare dopo l’inizio ed entro 62 giorni.')
        cents=money(values.get('monthly_amount',''))
        fleet=[]; seen=set()
        for vehicle in vehicles:
            plate=plate_value(vehicle.get('plate','')); model=str(vehicle.get('model','')).strip().upper()
            if plate in seen: raise ValueError('La stessa targa è stata inserita due volte.')
            if len(model)>100: raise ValueError('Modello veicolo troppo lungo.')
            seen.add(plate); fleet.append((plate,model))
        if not fleet: raise ValueError('Aggiungi almeno una vettura del cliente.')
        timestamp=datetime.now().isoformat(timespec='seconds')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if customer_id is None:
                if mode=='rolling': end=month_date(start,1)-timedelta(days=1)
                cursor=db.execute('INSERT INTO customers(name,address,mobile,notes,billing_mode,starts_on,first_end_on,monthly_cents,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',(name,address,mobile,notes,mode,start.isoformat(),end.isoformat(),cents,timestamp,timestamp))
                customer_id=cursor.lastrowid
                db.execute('UPDATE customers SET first_name=?,last_name=? WHERE id=?',(first,last,customer_id))
                db.execute('UPDATE customers SET code=? WHERE id=?',(f'{customer_id:05d}',customer_id))
                effective=start
            else:
                row=db.execute('SELECT * FROM customers WHERE id=?',(customer_id,)).fetchone()
                if not row: raise ValueError('Cliente non trovato.')
                if expected_revision is None or row['revision']!=expected_revision: raise ValueError('La scheda è cambiata. Riaprila prima di salvare.')
                history=db.execute("SELECT 1 FROM customer_audit WHERE customer_id=? AND action='payment_recorded' LIMIT 1",(customer_id,)).fetchone()
                if not history and mode=='rolling': end=month_date(start,1)-timedelta(days=1)
                if history and (mode!=row['billing_mode'] or start.isoformat()!=row['starts_on'] or end.isoformat()!=row['first_end_on']): raise ValueError('Modalità e decorrenza sono bloccate dopo il primo pagamento per conservare lo storico.')
                db.execute('UPDATE customers SET name=?,address=?,mobile=?,notes=?,billing_mode=?,starts_on=?,first_end_on=?,monthly_cents=?,revision=revision+1,updated_at=? WHERE id=?',(name,address,mobile,notes,mode,start.isoformat(),end.isoformat(),cents,timestamp,customer_id))
                db.execute('UPDATE customers SET first_name=?,last_name=? WHERE id=?',(first,last,customer_id))
                effective=start
                if history:
                    candidates=periods_for(dict(row),date.today().year)
                    current=next(((a,b) for a,b in candidates if a<=date.today()<=b),None)
                    if current:
                        effective=current[0]
                        if db.execute('SELECT 1 FROM monthly_payments WHERE customer_id=? AND period_start=?',(customer_id,effective.isoformat())).fetchone(): effective=current[1]+timedelta(days=1)
                    else: effective=max(start,date.today())
                if not history and (row['starts_on']!=start.isoformat() or row['billing_mode']!=mode or row['first_end_on']!=end.isoformat()): db.execute('DELETE FROM customer_fees WHERE customer_id=?',(customer_id,))
            previous=db.execute('SELECT amount_cents FROM customer_fees WHERE customer_id=? AND effective_on<=? ORDER BY effective_on DESC LIMIT 1',(customer_id,effective.isoformat())).fetchone()
            if previous is None or previous['amount_cents']!=cents:
                db.execute('INSERT INTO customer_fees(customer_id,effective_on,amount_cents) VALUES(?,?,?) ON CONFLICT(customer_id,effective_on) DO UPDATE SET amount_cents=excluded.amount_cents',(customer_id,effective.isoformat(),cents))
            db.execute('DELETE FROM vehicles WHERE customer_id=?',(customer_id,))
            db.executemany('INSERT INTO vehicles(customer_id,plate,model) VALUES(?,?,?)',[(customer_id,plate,model) for plate,model in fleet])
            self._audit(db,customer_id,'customer_saved',dict(name=name,billing_mode=mode,monthly_cents=cents))
        return self.get(customer_id)

    def overdue(self,today=None):
        today=today or date.today()
        with self.connect() as db:
            customers=[dict(row) for row in db.execute('SELECT * FROM customers WHERE starts_on<=? ORDER BY last_name COLLATE NOCASE,first_name COLLATE NOCASE,id',(today.isoformat(),))]
            paid={(row['customer_id'],row['period_start']) for row in db.execute('SELECT customer_id,period_start FROM monthly_payments')}
            paid_months={(customer_id,start[:7]) for customer_id,start in paid}
        result=[]
        for customer in customers:
            seen=set(); overdue=[]
            for year in range(date.fromisoformat(customer['starts_on']).year,today.year+1):
                for start,end in periods_for(customer,year):
                    if start in seen: continue
                    seen.add(start)
                    stopped=not customer['active'] and customer['inactive_on'] and start>date.fromisoformat(customer['inactive_on'])
                    settled=(customer['id'],start.isoformat()) in paid or (customer['billing_mode']=='rolling' and (customer['id'],start.isoformat()[:7]) in paid_months)
                    if start<today and not stopped and not settled:
                        overdue.append(dict(start=start.isoformat(),end=end.isoformat()))
            if overdue: result.append(dict(customer=customer,periods=sorted(overdue,key=lambda period:period['start'])))
        return result

    def periods(self,customer_id,year,today=None):
        customer=self.get(customer_id)
        if not customer: raise ValueError('Cliente non trovato.')
        today=today or date.today(); result=[]
        with self.connect() as db:
            fees=[dict(row) for row in db.execute('SELECT effective_on,amount_cents FROM customer_fees WHERE customer_id=? ORDER BY effective_on',(customer_id,))]
            payments={row['period_start']:dict(row) for row in db.execute('SELECT * FROM monthly_payments WHERE customer_id=?',(customer_id,))}
        for start,end in periods_for(customer,year):
            payment=payments.get(start.isoformat())
            if not payment and customer['billing_mode']=='rolling':
                payment=next((p for key,p in payments.items() if key[:7]==start.isoformat()[:7]),None)
            stopped=not customer['active'] and customer['inactive_on'] and start>date.fromisoformat(customer['inactive_on'])
            amount=next((fee['amount_cents'] for fee in reversed(fees) if fee['effective_on']<=start.isoformat()),customer['monthly_cents'])
            result.append(dict(start=payment['period_start'] if payment else start.isoformat(),end=payment['period_end'] if payment else end.isoformat(),renewal_on=(end+timedelta(days=1)).isoformat(),due_cents=payment['due_cents'] if payment else amount,payment=payment,
                state='paid' if payment else 'inactive' if stopped else 'due' if start<=today else 'future'))
        represented={period['payment']['id'] for period in result if period['payment']}
        for payment in payments.values():
            if payment['id'] not in represented and payment['period_start']<=date(year,12,31).isoformat() and payment['period_end']>=date(year,1,1).isoformat():
                next_due=month_date(date.fromisoformat(payment['period_start']),1,date.fromisoformat(customer['starts_on']).day)
                result.append(dict(start=payment['period_start'],end=payment['period_end'],renewal_on=next_due.isoformat(),due_cents=payment['due_cents'],payment=payment,state='paid'))
        return sorted(result,key=lambda period:period['start'])

    def record_payment(self,customer_id,period_start,paid_on=None,actor=None):
        paid_on=paid_on or date.today().isoformat()
        try: paid_date=date.fromisoformat(paid_on); start=date.fromisoformat(period_start)
        except ValueError: raise ValueError('Data di pagamento non valida.') from None
        if paid_date>date.today(): raise ValueError('Il pagamento non può avere una data futura.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            actor=actor or dict(role='admin',name='Amministratore')
            operator_id=None
            if actor.get('role')=='employee':
                operator=db.execute('SELECT * FROM customer_operators WHERE id=? AND active=1',(actor.get('id'),)).fetchone()
                if not operator: raise ValueError('Profilo dipendente non più attivo. Effettua nuovamente l’accesso.')
                recorded_by=operator['name']; operator_id=operator['id']
            elif actor.get('role')=='admin': recorded_by='Amministratore'
            else: raise ValueError('Profilo di accesso non valido.')
            customer=db.execute('SELECT * FROM customers WHERE id=?',(customer_id,)).fetchone()
            if not customer: raise ValueError('Cliente non trovato.')
            existing=db.execute('SELECT * FROM monthly_payments WHERE customer_id=? AND period_start=?',(customer_id,period_start)).fetchone()
            if not existing and customer['billing_mode']=='rolling':
                existing=db.execute('SELECT * FROM monthly_payments WHERE customer_id=? AND substr(period_start,1,7)=? ORDER BY period_start LIMIT 1',(customer_id,period_start[:7])).fetchone()
            if existing: return dict(existing),False
            periods=periods_for(dict(customer),start.year)
            period=next(((a,b) for a,b in periods if a==start),None)
            if period is None: raise ValueError('Periodo non valido per questo abbonamento.')
            if not customer['active'] and customer['inactive_on'] and start>date.fromisoformat(customer['inactive_on']): raise ValueError('Cliente disattivato per questo periodo.')
            fee=db.execute('SELECT amount_cents FROM customer_fees WHERE customer_id=? AND effective_on<=? ORDER BY effective_on DESC LIMIT 1',(customer_id,period_start)).fetchone()
            cents=fee['amount_cents'] if fee else customer['monthly_cents']
            db.execute('INSERT INTO monthly_payments(customer_id,period_start,period_end,due_cents,amount_cents,paid_on,recorded_at) VALUES(?,?,?,?,?,?,?)',(customer_id,period_start,period[1].isoformat(),cents,cents,paid_on,datetime.now().isoformat(timespec='seconds')))
            db.execute('UPDATE monthly_payments SET recorded_by=?,operator_id=? WHERE customer_id=? AND period_start=?',(recorded_by,operator_id,customer_id,period_start))
            payment=dict(db.execute('SELECT * FROM monthly_payments WHERE customer_id=? AND period_start=?',(customer_id,period_start)).fetchone())
            self._audit(db,customer_id,'payment_recorded',payment)
        return payment,True

    def undo_payment(self,customer_id,period_start):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT * FROM monthly_payments WHERE customer_id=? AND period_start=?',(customer_id,period_start)).fetchone()
            if not row: raise ValueError('Il periodo non risulta pagato.')
            self._audit(db,customer_id,'payment_cancelled',dict(row))
            db.execute('DELETE FROM monthly_payments WHERE id=?',(row['id'],))

    def set_active(self,customer_id,active,expected_revision):
        with self.connect() as db:
            changed=db.execute('UPDATE customers SET active=?,inactive_on=?,revision=revision+1,updated_at=? WHERE id=? AND revision=?',(int(active),None if active else date.today().isoformat(),datetime.now().isoformat(timespec='seconds'),customer_id,expected_revision)).rowcount
            if not changed: raise ValueError('La scheda è cambiata. Ricaricala prima di continuare.')
            self._audit(db,customer_id,'reactivated' if active else 'deactivated',{})
        return self.get(customer_id)
