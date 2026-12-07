# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""1.1.0 operating settings, snapshots, admin UI, convention default and nonmodal exit totals."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from unittest.mock import patch
import sys,os,types,tkinter as tk,sqlite3,json
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='',REFRESH_INTERVAL=3600)
with TemporaryDirectory() as temporary:
 os.environ['ACCOSTA_DATA_DIR']=temporary
 import operating_settings as settings
 from hourly_store import HourlyStore,total
 from convention_store import ConventionStore,exceeded
 defaults=settings.load();assert defaults==settings.DEFAULTS
 # A real pre-1.1.0 local stay retains its original price and gets default grace on migration.
 legacy_dir=Path(temporary)/'legacy';legacy_dir.mkdir()
 with sqlite3.connect(legacy_dir/'parcheggio-orario.sqlite3') as database:
  database.execute('CREATE TABLE stays(code TEXT PRIMARY KEY,plate TEXT NOT NULL,category TEXT NOT NULL,rate_cents INTEGER NOT NULL,started_at REAL NOT NULL,ended_at REAL,charged_hours INTEGER,amount_cents INTEGER,fixed_cents INTEGER)')
  database.execute("INSERT INTO stays VALUES('OR-OLD','OLD123','piccola',300,1000,NULL,NULL,NULL,NULL)")
 database.close()
 migrated=HourlyStore(legacy_dir).get('OR-OLD');assert migrated['rate_cents']==300 and migrated['grace_seconds']==300 and migrated['tariff_name']=='Auto piccola'
 assert total(migrated,4601)==(1,300)

 hourly=HourlyStore();old=hourly.enter('OL123DD','piccola',now=1000)
 conventions=ConventionStore();old_cv=conventions.enter('CV123AA',now=1000)
 value=deepcopy(defaults);value['rates'][1].update(cents=325,key='F10',name='Auto test');value['grace_enabled']=False
 value['rates'].append(dict(id='fixedtest',name='Fisso test',cents=1250,key='F11',kind='fixed',enabled=True))
 value['conventions'][0].update(name='Hotel A',minutes=45)
 value['conventions'].append(dict(id='hotel-b',name='Hotel B',minutes=120,enabled=True));value['default_convention']='hotel-b'
 value['company'].update(name='TEST GARAGE',address='Via di prova',phones='12345',qr_url='')
 value['print_booking_exit']=False;value['print_hourly_exit']=False
 settings.save(value)
 fresh=hourly.enter('NE123WW','piccola',now=1000)
 assert total(old,4601)==(1,300) and total(fresh,4601)==(2,650)
 assert old['grace_seconds']==300 and fresh['grace_seconds']==0
 fixed=hourly.enter('FI123XX','fixedtest',now=1000,fixed_amount='12.50');assert total(fixed,100000)==(0,1250)
 newcv=conventions.enter('',now=1000);assert newcv['convention_name']=='Hotel B' and newcv['limit_seconds']==7200
 assert not exceeded(newcv,6401) and exceeded(old_cv,6401)
 a=conventions.enter('',now=1000,convention_id='base');assert a['convention_name']=='Hotel A' and exceeded(a,3701)
 assert [newcv['plate'],a['plate']]==['0000001','0000002']
 invalid=deepcopy(value);invalid['rates'][1]['key']='F4'
 try:settings.save(invalid);raise AssertionError('duplicate key accepted')
 except ValueError:pass
 invalid['rates'][1]['key']='F9'
 try:settings.save(invalid);raise AssertionError('reserved key accepted')
 except ValueError:pass
 image=Image.new('RGB',(200,100),'white');ImageDraw.Draw(image).rectangle((10,10,190,90),fill='black');image.save(Path(temporary)/'source.png')
 value['company']['logo']=settings.install_logo(Path(temporary)/'source.png');settings.save(value)
 export=Path(temporary)/'export.json';settings.export_file(export,value)
 restored=settings.import_file(export);assert restored==value
 assert (Path(temporary)/'modifiche-impostazioni.jsonl').is_file() and (Path(temporary)/'impostazioni-operative.precedenti.json').is_file()
 from reception_app import BookingApp
 from operating_ui import OperatingDialog
 root=tk.Tk();root.withdraw();app=BookingApp(root)
 assert root.bind('<F10>') and root.bind('<F11>') and not root.bind('<F5>')
 parent=tk.Toplevel(root);parent.withdraw();parent.completed=False;parent.close=parent.destroy
 dialog=OperatingDialog(parent,authorized=True)
 assert dialog.collect()['rates'][1]['cents']==325
 dialog.star();dialog.close();parent.destroy()
 try:OperatingDialog(root,authorized=False);raise AssertionError('settings accessible without admin')
 except PermissionError:pass
 printed=[];app._print_booking=lambda row:printed.append(row)
 app._handle_exit(dict(code='OR-2026-TEST000001',plate='AB123CD',price='12.50',local_hourly=True,status='pagato'))
 assert not printed and app._payment_notice.winfo_exists() and root.grab_current() is None and app._editor is None
 app._handle_exit(dict(code='GP-2026-TEST000001',plate='AB123CD',price='40.00',status='pagato'))
 assert not printed and app._payment_notice.winfo_exists()
 # Search by vehicle is restricted to admin, including multiword matches.
 customer=app.customers.store.save(dict(first_name='Mario',last_name='Test',address='Via Test',mobile='',monthly_amount='90',billing_mode='calendar',starts_on='2026-12-01'),[dict(plate='FO123RD',model='FORD FOCUS')])
 app.hourly.new_entry('fixedtest')
 first=app._editor
 def all_children(widget):
  for child in widget.winfo_children():yield child;yield from all_children(child)
 from tkinter import ttk
 next(w for w in all_children(first) if isinstance(w,ttk.Button) and w.cget('text')=='Conferma targa').invoke()
 second=app._editor;assert any(isinstance(w,ttk.Entry) and w.get()=='12.50' for w in all_children(second))
 next(w for w in all_children(second) if isinstance(w,ttk.Button) and w.cget('text')=='Annulla').invoke()
 app._customer_actor=dict(role='admin',name='Admin');app.customers.refresh();app.customers.query.set('Ford Mario');assert len(app.customers.tree.get_children())==1
 app._customer_actor=dict(role='employee',name='Staff',id=1);app.customers.refresh();app.customers.query.set('Ford');assert not app.customers.tree.get_children()
 # Convention selector defaults to the starred hotel, and its name is printed.
 app.customers.query.set('');app.conventions.new_entry();entry=app._editor
 def descendants(widget):
  for child in widget.winfo_children():yield child;yield from descendants(child)
 from tkinter import ttk
 combo=next(w for w in descendants(entry) if isinstance(w,ttk.Combobox));assert combo.get()=='★ Hotel B'
 button=next(w for w in descendants(entry) if isinstance(w,ttk.Button) and w.cget('text')=='Registra ingresso e stampa');button.invoke()
 assert printed[-1]['convention_name']=='Hotel B' and printed[-1]['plate'].isdigit()
 import receipt
 captured=[];original=ImageDraw.ImageDraw.text
 def record(self,xy,text,*args,**kwargs):captured.append(str(text));return original(self,xy,text,*args,**kwargs)
 with patch.object(ImageDraw.ImageDraw,'text',record):receipt.render(printed[-1])
 assert 'Hotel B' in captured
 paid=dict(code='OR-2026-TEST000001',status='pagato',price=12.50,date_in='2026-12-01',time_in='10:00',date_out='2026-12-01',time_out='12:00',price_details='Test')
 with patch.object(ImageDraw.ImageDraw,'text',record):receipt.render(paid)
 assert 'TEST GARAGE' in captured
 root.destroy()
 # Corrupt files never silently revert prices; an explicit admin restore is required.
 settings_file=Path(temporary)/'impostazioni-operative.json';settings_file.write_text('{broken',encoding='utf-8')
 try:settings.load();raise AssertionError('Corrupt settings silently accepted')
 except ValueError:pass
 settings.save(value,recover=True);assert settings.load()['company']['name']=='TEST GARAGE'
 assert list(Path(temporary).glob('impostazioni-corrotte-*.json'))
print('1.1.0 settings validation, migration snapshots, configurable keys, fixed tariff, default convention/name on ticket, admin vehicle search, logo import/export and nonmodal no-print checkout passed.')
