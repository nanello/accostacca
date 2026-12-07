# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Explicit package verification using disposable data; no network or print jobs."""
def run(destination):
    import os,json,tempfile,traceback,sys
    from pathlib import Path
    result=dict(ok=False,frozen=bool(getattr(sys,'frozen',False)),checks=[])
    from app_paths import VERSION
    result['version']=VERSION
    def passed(name): result['checks'].append(name)
    try:
        with tempfile.TemporaryDirectory(prefix='AccostaCca-verifica-') as temporary:
            os.environ['ACCOSTA_DATA_DIR']=temporary
            import tkinter as tk
            from app_paths import data_dir,resource_dir
            from settings_store import save_connection,load_connection
            assert data_dir()==Path(temporary)
            save_connection('https://example.invalid/api-prenotazioni.php','package-check-secret',True)
            assert load_connection()['api_key']=='package-check-secret'
            assert 'package-check-secret' not in (data_dir()/'connessione.json').read_text()
            passed('Chiave Windows protetta e rilettura configurazione')
            save_connection(enabled=False)
            import config
            assert not config.API_URL and not config.API_KEY
            import certifi
            assert Path(certifi.where()).is_file()
            passed('Certificati HTTPS presenti e nessun endpoint di prova')
            root=tk.Tk(); root.withdraw(); errors=[]
            root.report_callback_exception=lambda *args:errors.append(str(args[0]))
            from setup_ui import SetupDialog
            first=SetupDialog(root)
            assert not first.enabled.get()
            first.password.insert(0,'package-password'); first.confirm.insert(0,'package-password'); first.save()
            assert first.completed
            passed('Primo avvio: configurazione locale e password amministratore')
            from reception_app import BookingApp
            app=BookingApp(root); app._print_booking=lambda *args:None
            assert app._section=='hourly'
            assert not app.hourly.store.rows() and not app.customers.store.rows() and not app.conventions.store.rows()
            with app.customers.store.connect() as db: assert db.execute('SELECT COUNT(*) FROM monthly_payments').fetchone()[0]==0
            assert not app.customers.store.operators()
            passed('Archivi nuovi vuoti: soste, clienti, mensili, dipendenti e convenzioni')
            from customer_export import save_customer_list
            import zipfile
            from xml.etree import ElementTree as ET
            sample=dict(code='00001',first_name='Test',last_name='Export',address='Via Test',mobile='00123',vehicles=[],monthly_cents=9000,billing_mode='calendar',starts_on='2026-11-01',active=True,notes='')
            exported=Path(temporary)/'export-check.xlsx'; save_customer_list(exported,[sample])
            with zipfile.ZipFile(exported) as archive:
                worksheet=ET.fromstring(archive.read('xl/worksheets/sheet1.xml'))
                cells=worksheet.findall('.//{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')
                assert any(cell.text=='00001' for cell in cells)
                assert any(cell.text=='00123' for cell in cells)
            assert app.customers.tree.heading('code')['command']
            passed('1.0.3: ordinamento codice ed esportazione Excel con zeri iniziali')
            import operating_settings
            from operating_ui import OperatingDialog
            from booking_checkout import Checkout
            operational=OperatingDialog(root,authorized=True)
            assert operational.collect()==operating_settings.DEFAULTS
            operational.destroy()
            assert app.hourly.store.enter('NEW110','piccola',now=1000)['grace_seconds']==300
            assert app.conventions.store.enter('CV110',now=1000)['convention_name']=='Convenzione'
            passed('1.1.0: pannello impostazioni, chiusura confermata e snapshot soste inclusi; valori iniziali invariati')


            app._new_booking(); editor=app._editor
            assert not editor.checkin_now.get() and editor.title()=='Nuovo B&B'
            assert editor.checkin_checkbox.master is not editor.save_button.master
            editor.variables['plate'].set('ab123cd'); editor.variables['model'].set('fiat panda')
            assert editor.variables['plate'].get()=='AB123CD' and editor.variables['model'].get()=='FIAT PANDA'; editor.close()
            app._customer_actor=dict(role='admin',name='Amministratore')
            app.customers.new_customer(); editor=app._editor
            assert 'first_name' in editor.variables and 'last_name' in editor.variables
            editor.close(); app.customers.open_overdue(); assert app._editor is not None; app._editor.close()
            passed('1.0.1: Nuovo B&B, casella visibile in alto, maiuscoli, nomi separati e Scaduti admin')
            passed('Moduli prenotazioni e calendario date inclusi')
            from customer_card import card_image
            import receipt
            sample=dict(code='00001',name='Verifica',starts_on='2026-11-01',billing_mode='calendar')
            card_image(sample)
            sample=dict(code='GP-2026-TEST123456',status='checkin',name='Verifica',plate='TEST',model='Test',date_in='2026-11-18',date_out='2026-11-20',time_in='10:00',time_out='10:00',language='it')
            receipt.render(sample)
            row=app.hourly.store.enter('','piccola',now=100000)
            assert row['plate']=='0000001'; app.hourly.store.close(row['code'],now=103600)
            row=app.conventions.store.enter('',now=100000); receipt.render(app.conventions.store.receipt_data(row))
            app.conventions.store.close(row['code'],now=105401)
            app.conventions.store.delete(row['code']); assert app.conventions.store.get(row['code']) is None
            receipt.render(dict(_monthly_payment=True,customer_name='Verifica',billing_mode='calendar',period_start='2026-11-01',period_end='2026-11-30',recorded_by='Amministratore',recorded_at='2026-11-18T10:00:00'))
            passed('Logo, tessera, ticket prenotazione, orario, convenzione e mensile')
            assert receipt.SETTINGS.parent==data_dir()
            assert app.archive.path.parent==data_dir()
            assert app.hourly.store.path.parent==data_dir() and app.customers.store.path.parent==data_dir()
            assert app.conventions.store.path.parent==data_dir()
            assert data_dir()!=resource_dir()
            passed('Tutti i dati scrivibili sono separati dalle risorse del programma')
            # Exercise migration in the frozen runtime, using a legacy schema in a disposable directory.
            import sqlite3
            from contextlib import closing
            legacy=data_dir()/'legacy'; legacy.mkdir()
            with closing(sqlite3.connect(legacy/'anagrafica-clienti.sqlite3')) as db:
                db.executescript('''CREATE TABLE customers(id INTEGER PRIMARY KEY AUTOINCREMENT,code TEXT UNIQUE,name TEXT NOT NULL,address TEXT NOT NULL,mobile TEXT NOT NULL,notes TEXT NOT NULL DEFAULT '',billing_mode TEXT NOT NULL,starts_on TEXT NOT NULL,first_end_on TEXT NOT NULL,monthly_cents INTEGER NOT NULL,active INTEGER NOT NULL DEFAULT 1,inactive_on TEXT,revision INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
                INSERT INTO customers(code,name,address,mobile,billing_mode,starts_on,first_end_on,monthly_cents,created_at,updated_at) VALUES('00001','Mario Rossi','Via Test','','calendar','2026-10-01','2026-10-31',9000,'2026-10-01','2026-10-01');
                CREATE TABLE monthly_payments(id INTEGER PRIMARY KEY AUTOINCREMENT,customer_id INTEGER NOT NULL,period_start TEXT NOT NULL,period_end TEXT NOT NULL,due_cents INTEGER NOT NULL,amount_cents INTEGER NOT NULL,paid_on TEXT NOT NULL,recorded_at TEXT NOT NULL,UNIQUE(customer_id,period_start));
                INSERT INTO monthly_payments(customer_id,period_start,period_end,due_cents,amount_cents,paid_on,recorded_at) VALUES(1,'2026-10-01','2026-10-31',9000,9000,'2026-10-01','2026-10-01T10:00:00');''')
            from customer_store import CustomerStore,periods_for,month_date
            migrated=CustomerStore(legacy); client=migrated.get(1)
            assert client['first_name']=='Mario' and client['last_name']=='Rossi' and client['code']=='00001'
            assert migrated.periods(1,2026)[0]['payment']['amount_cents']==9000
            assert len(list((legacy/'backup-aggiornamenti').glob('*.sqlite3')))==1
            schedule=periods_for(dict(billing_mode='rolling',starts_on='2026-10-15',first_end_on='2026-11-14'),2026)
            assert [start.isoformat() for start,end in schedule][:3]==['2026-10-15','2026-11-15','2026-12-15']
            passed('Migrazione 1.0.0: backup, nomi separati e pagamenti conservati; rinnovi sullo stesso giorno mensile')
            root.update_idletasks(); root.destroy()
            assert not errors,errors
            from datetime import datetime
            from local_bookings import LocalBookingStore,LocalBookingClient
            value=operating_settings.load();value['local_bookings']=True;operating_settings.save(value)
            store=LocalBookingStore(clock=lambda:datetime(2026,12,1,10))
            sample=dict(request_key='package-local-test',name='Cliente locale',email='',phone='3331234567',plate='LO123CA',model='Veicolo',language='it',parking_type='daily',vehicle_type='piccola',date_in='2026-12-01',time_in='10:00',date_out='2026-12-02',time_out='10:00')
            created=store.create(sample);active=store.advance(created['id'],'confermata');paid=store.checkout(active['id'],store.checkout_preview(active['id']))
            assert paid['status']=='pagato' and paid['price']=='25.00' and paid['_closure_email_status']=='local'
            root=tk.Tk();root.withdraw();app=BookingApp(root)
            assert app.local_bookings and isinstance(app.api,LocalBookingClient)
            dialog=OperatingDialog(root,authorized=True)
            assert str(dialog.daily) in dialog.tabs.tabs() and dialog.collect()['local_bookings']
            dialog.destroy();root.destroy()
            passed('1.2.0: prenotazioni SQLite, tariffe giornaliere condizionali, calcolo e chiusura locali senza rete')
        result['ok']=True
    except Exception: result['error']=traceback.format_exc()
    Path(destination).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return 0 if result['ok'] else 1
