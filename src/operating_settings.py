# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Versioned local operational settings. Website booking rates never live here."""
from pathlib import Path
from app_paths import data_dir,resource_dir
from settings_store import atomic_json
from copy import deepcopy
from datetime import datetime
import json,re,uuid,base64,io,hashlib
from urllib.parse import urlsplit
from PIL import Image

DEFAULTS=dict(schema=1,company=dict(name='ACCOSTA CCÀ',address='',phones='',hours_it='',hours_en='',qr_url='',logo=''),
 rates=[dict(id=k,name=n,cents=c,key=f,kind=t,enabled=True) for k,n,c,f,t in [('motorino','Motorino',200,'F4','hourly'),('piccola','Auto piccola',300,'F5','hourly'),('grande','Auto grande',400,'F6','hourly'),('furgone','Furgone',500,'F7','hourly'),('personalizzato','Personalizzato',0,'F8','fixed')]],
 grace_enabled=True,grace_minutes=5,conventions=[dict(id='base',name='Convenzione',minutes=90,enabled=True)],default_convention='base',
 print_hourly_exit=True,print_booking_exit=True,local_bookings=False,
 daily_rates=[dict(id=k,name=n,cents=c,enabled=True) for k,n,c in [('moto','Moto e scooter',1500),('piccola','Auto compatte',2500),('grande','Auto medie e grandi',3000),('lusso','Veicoli extra-large',5000)]],
 daily_grace_minutes=60,daily_extra_cents=200,daily_extra_cap_cents=1000,
 texts=dict(entry_it='TICKET INGRESSO',entry_en='ENTRY TICKET',exit_it='RIEPILOGO PAGAMENTO',exit_en='PAYMENT SUMMARY',entry_footer_it='',entry_footer_en='',exit_footer_it='Documento non fiscale',exit_footer_en='Not a fiscal receipt',monthly_title='',convention_stamp='Timbro struttura',convention_exit='Uscita struttura'))

def validate(value):
    if not isinstance(value,dict) or value.get('schema')!=1: raise ValueError('Formato impostazioni non supportato.')
    result=deepcopy(DEFAULTS);result.update(value)
    if set(result)!=set(DEFAULTS):raise ValueError('Campi impostazioni non validi.')
    for group in ['company','texts']:
        if not isinstance(result[group],dict) or set(result[group])!=set(DEFAULTS[group]):raise ValueError('Sezione impostazioni incompleta: '+group)
        for k,v in result[group].items():
            if not isinstance(v,str) or len(v)>1000 or any(ord(c)<32 and c not in '\n\t' for c in v):raise ValueError('Testo non valido: '+k)
    for key,limit in [('name',80),('address',200),('phones',120),('hours_it',300),('hours_en',300),('qr_url',500)]:
        if len(result['company'][key])>limit:raise ValueError('Testo troppo lungo: '+key)
    for key,value in result['texts'].items():
        if len(value)>(300 if 'footer' in key else 80):raise ValueError('Testo troppo lungo: '+key)
    if not result['company']['name'].strip():raise ValueError('Inserisci il nome azienda.')
    url=result['company']['qr_url'];parsed=urlsplit(url)
    if url and (parsed.scheme!='https' or not parsed.hostname or parsed.username):raise ValueError('Il link QR deve essere HTTPS oppure vuoto.')
    logo=result['company']['logo']
    if logo and not re.fullmatch(r'logo-[a-f0-9]{16}\.png',logo):raise ValueError('Logo non valido.')
    ids=set();keys=set()
    if not isinstance(result['rates'],list) or not 1<=len(result['rates'])<=30:raise ValueError('Inserisci da 1 a 30 tariffe.')
    for rate in result['rates']:
        if not isinstance(rate,dict) or set(rate)!={'id','name','cents','key','kind','enabled'}:raise ValueError('Tariffa incompleta.')
        if not isinstance(rate['id'],str) or not re.fullmatch('[a-z0-9_-]{1,60}',rate['id']) or rate['id'] in ids:raise ValueError('Identificativo tariffa duplicato o non valido.')
        ids.add(rate['id'])
        if not isinstance(rate['name'],str) or not 1<=len(rate['name'].strip())<=60:raise ValueError('Nome tariffa non valido.')
        if rate['kind'] not in ['hourly','fixed'] or type(rate['enabled']) is not bool:raise ValueError('Tipo tariffa non valido.')
        if type(rate['cents']) is not int or not 0<=rate['cents']<=99999999 or (rate['kind']=='hourly' and rate['cents']==0):raise ValueError('Importo tariffa non valido.')
        if rate['key'] and not re.fullmatch(r'F(?:[2-8]|1[0-2])',rate['key']):raise ValueError('Usa F2–F8, F10–F12 oppure nessun tasto. F1 e F9 sono riservati.')
        if rate['enabled'] and rate['key']:
            if rate['key'] in keys:raise ValueError('Due tariffe attive hanno lo stesso tasto: '+rate['key'])
            keys.add(rate['key'])
    if not any(r['enabled'] for r in result['rates']):raise ValueError('Lascia almeno una tariffa attiva.')
    if type(result['local_bookings']) is not bool:raise ValueError('Modalità prenotazioni non valida.')
    rates=result['daily_rates'];ids=set();names=set()
    if not isinstance(rates,list) or not 1<=len(rates)<=30:raise ValueError('Inserisci da 1 a 30 tariffe giornaliere.')
    for r in rates:
        if not isinstance(r,dict) or set(r)!={'id','name','cents','enabled'}:raise ValueError('Tariffa giornaliera incompleta.')
        if not isinstance(r['id'],str) or not re.fullmatch('[a-z0-9_-]{1,60}',r['id']) or r['id']=='personalizzato' or r['id'] in ids:raise ValueError('Identificativo giornaliero non valido.')
        ids.add(r['id'])
        if not isinstance(r['name'],str) or not 1<=len(r['name'].strip())<=60 or r['name'].strip().casefold() in names or r['name'].strip().casefold()=='personalizzato':raise ValueError('Nome tariffa giornaliera duplicato o non valido.')
        names.add(r['name'].strip().casefold())
        if type(r['cents']) is not int or not 1<=r['cents']<=99999999 or type(r['enabled']) is not bool:raise ValueError('Importo giornaliero non valido.')
    if not any(r['enabled'] for r in rates):raise ValueError('Lascia almeno una tariffa giornaliera attiva.')
    if type(result['daily_grace_minutes']) is not int or not 0<=result['daily_grace_minutes']<=180:raise ValueError('Tolleranza giornaliera: da 0 a 180 minuti.')
    for key in ['daily_extra_cents','daily_extra_cap_cents']:
        if type(result[key]) is not int or not 0<=result[key]<=99999999:raise ValueError('Supplemento giornaliero non valido.')
    for key in ['grace_enabled','print_hourly_exit','print_booking_exit']:
        if type(result[key]) is not bool:raise ValueError('Opzione non valida: '+key)
    if type(result['grace_minutes']) is not int or not 0<=result['grace_minutes']<=59:raise ValueError('Tolleranza: da 0 a 59 minuti.')
    conventions=result['conventions'];ids=set();names=set()
    if not isinstance(conventions,list) or not 1<=len(conventions)<=100:raise ValueError('Inserisci da 1 a 100 convenzioni.')
    for c in conventions:
        if not isinstance(c,dict) or set(c)!={'id','name','minutes','enabled'}:raise ValueError('Convenzione incompleta.')
        if not isinstance(c['id'],str) or not re.fullmatch('[a-z0-9_-]{1,60}',c['id']) or c['id'] in ids:raise ValueError('Identificativo convenzione non valido.')
        ids.add(c['id'])
        if not isinstance(c['name'],str) or not 1<=len(c['name'].strip())<=80 or type(c['minutes']) is not int or not 1<=c['minutes']<=10080 or type(c['enabled']) is not bool:raise ValueError('Nome o durata della convenzione non validi.')
        if c['name'].strip().casefold() in names:raise ValueError('Due convenzioni hanno lo stesso nome.')
        names.add(c['name'].strip().casefold())
    if not any(c['enabled'] and c['id']==result['default_convention'] for c in conventions):raise ValueError('Scegli una convenzione predefinita attiva.')
    return result

def load(directory=None):
    path=(Path(directory) if directory is not None else data_dir())/'impostazioni-operative.json'
    if not path.exists():return deepcopy(DEFAULTS)
    try:return validate(json.loads(path.read_text(encoding='utf-8')))
    except (ValueError,TypeError,KeyError) as e:raise ValueError('Impostazioni operative non leggibili. Ripristina un backup; nessuna tariffa predefinita è stata applicata automaticamente.') from e

def save(value,directory=None,recover=False):
    directory=Path(directory) if directory is not None else data_dir();value=validate(value);directory.mkdir(parents=True,exist_ok=True)
    path=directory/'impostazioni-operative.json'
    try:old=load(directory)
    except ValueError:
        if not recover:raise
        import shutil
        shutil.copy2(path,directory/('impostazioni-corrotte-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.json'))
        old=None
    if old is not None and path.exists():atomic_json(directory/'impostazioni-operative.precedenti.json',old)
    atomic_json(path,value)
    try:
        with (directory/'modifiche-impostazioni.jsonl').open('a',encoding='utf-8') as log:log.write(json.dumps(dict(at=datetime.now().isoformat(timespec='seconds'),actor='Amministratore',before=old,after=value),ensure_ascii=False)+'\n')
    except OSError:
        if old is not None:atomic_json(path,old)
        raise
    return value

def logo_path(directory=None):
    directory=Path(directory) if directory is not None else data_dir();name=load(directory)['company']['logo']
    return directory/name if name else resource_dir()/'receipt-logo.png'

def install_logo(path,directory=None):
    directory=Path(directory) if directory is not None else data_dir()
    with Image.open(path) as image:
        if image.width*image.height>16000000:raise ValueError('Logo troppo grande: massimo 16 megapixel.')
        image=image.convert('RGBA');image.thumbnail((1800,1200));buffer=io.BytesIO();image.save(buffer,format='PNG');data=buffer.getvalue()
    name='logo-'+hashlib.sha256(data).hexdigest()[:16]+'.png';(directory/name).write_bytes(data);return name

def export_file(destination,value,directory=None):
    value=validate(value);directory=Path(directory) if directory is not None else data_dir()
    image=(directory/value['company']['logo']).read_bytes() if value['company']['logo'] else None
    atomic_json(Path(destination),dict(format='garage-settings-1',settings=value,logo=base64.b64encode(image).decode() if image else None))

def import_file(source,directory=None):
    directory=Path(directory) if directory is not None else data_dir();blob=json.loads(Path(source).read_text(encoding='utf-8'))
    if blob.get('format')!='garage-settings-1':raise ValueError('File impostazioni non supportato.')
    value=validate(blob['settings'])
    if blob.get('logo'):
        content=base64.b64decode(blob['logo'],validate=True)
        value['company']['logo']=install_logo(io.BytesIO(content),directory)
    elif value['company']['logo']:raise ValueError('Il backup non contiene il logo.')
    return value

def rate(category,directory=None):return next((r for r in load(directory)['rates'] if r['id']==category),None)
def active_rates(directory=None):return [r for r in load(directory)['rates'] if r['enabled']]
def categories():return {r['id']:(r['name'],r['cents'],r['key']) for r in load()['rates']}
