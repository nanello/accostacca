# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Real local backend through booking UI/scanner/calendar, with no network or printer jobs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timedelta
from unittest.mock import patch
import os,sys,time,tkinter as tk
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
with TemporaryDirectory() as temporary,patch('requests.Session.request',side_effect=AssertionError('Network in local UI')):
 os.environ['ACCOSTA_DATA_DIR']=temporary
 import operating_settings as settings
 from setup_ui import SetupDialog
 from operating_ui import OperatingDialog
 from reception_app import BookingApp
 from local_store import LocalArchive
 from local_bookings import ARCHIVE_SCOPE
 import receipt
 root=tk.Tk();root.withdraw()
 with patch.object(receipt,'printers',return_value=[]):
  setup=SetupDialog(root);assert not setup.local.get()
  setup.local.set(True);setup.enabled.set(True);setup.url.set('');setup.key.set('')
  setup.password.insert(0,'local-test-password');setup.confirm.insert(0,'local-test-password');setup.save();assert setup.completed
 value=settings.load();assert value['local_bookings'] is True
 from settings_store import save_connection
 save_connection('https://example.invalid/api-prenotazioni.php','local-test-api-key',True)
 connection=Path(temporary)/'connessione.json';before_connection=connection.read_bytes()
 with patch.object(receipt,'printers',return_value=[]):
  setup=SetupDialog(root,authorized=True);setup.local.set(True);setup.enabled.set(False);setup.save();assert setup.completed
 assert connection.read_bytes()==before_connection,'Local mode erased the existing website credentials'
 value['daily_rates'].append(dict(id='daily-test',name='Tariffa test',cents=3300,enabled=True));value['print_booking_exit']=False;settings.save(value)
 dialog=OperatingDialog(root,authorized=True)
 assert str(dialog.daily) in dialog.tabs.tabs()
 dialog.local.set(False);dialog.toggle_local();assert str(dialog.daily) not in dialog.tabs.tabs()
 assert dialog.collect()['daily_rates'][-1]['name']=='Tariffa test'
 dialog.local.set(True);dialog.toggle_local();assert str(dialog.daily) in dialog.tabs.tabs()
 dialog.daily.tree.selection_set('daily-test');dialog.daily.move(-1);assert dialog.daily.data[-2]['id']=='daily-test'
 dialog.destroy()
 app=BookingApp(root);assert app.local_bookings and app.api.is_local and app.archive.path==LocalArchive(ARCHIVE_SCOPE).path
 now=[datetime.now().replace(second=0,microsecond=0)];app.api.store.clock=lambda:now[0]
 printed=[];app._print_booking=lambda row:printed.append(row)
 def pump(predicate,timeout=8):
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   root.update()
   if predicate():return
   time.sleep(.015)
  raise AssertionError('UI callback did not complete')
 app._new_booking();editor=app._editor
 assert editor.choices['vehicle_type']['Tariffa test']=='daily-test'
 for key,value in dict(name='Cliente locale',phone='3331234567',plate='ab123cd',model='ford focus',vehicle_type='Tariffa test').items():editor.variables[key].set(value)
 pump(lambda:editor._quote_ready==editor._quote_signature())
 assert editor.variables['price'].get()=='33.00'
 editor.save();pump(lambda:app._editor is None)
 assert len(app.api.store.all())==1
 booking=app.api.store.all()[0];assert booking['price']=='33.00' and not printed
 app.current_booking=booking;app._edit_booking();editor=app._editor
 end=now[0]+timedelta(days=2);editor.variables['date_out'].set(end.strftime('%d/%m/%Y'))
 pump(lambda:editor._quote_ready==editor._quote_signature());assert editor.variables['price'].get()=='66.00'
 editor.save();pump(lambda:app._editor is None)
 # Global scan from hourly selects bookings, enters and prints exactly once.
 app._show_section('hourly');app._dispatch_scan(booking['code'],advance=True)
 pump(lambda:not app._scan_busy and app.api.store.get(booking['id'])['status']=='checkin')
 assert app._section=='bookings' and len(printed)==1
 app._last_scan=(None,0);now[0]+=timedelta(days=3,hours=5)
 app._dispatch_scan(booking['code'],advance=True)
 pump(lambda:app._editor is not None)
 checkout=app._checkout;assert checkout.quote['price']=='107.00' and checkout.quote['planned_price']=='66.00'
 checkout.day.set(end.strftime('%d/%m/%Y'));checkout.clock.set(end.strftime('%H:%M'));checkout.recalculate()
 pump(lambda:checkout.quote is not None);assert checkout.quote['price']=='66.00'
 checkout.accept();pump(lambda:not app._scan_busy and app._editor is None)
 paid=app.api.store.get(booking['id']);assert paid['status']=='pagato' and paid['price']=='66.00'
 assert len(printed)==1 and app._payment_notice.winfo_exists()
 app._open_calendar();pump(lambda:getattr(app,'_calendar_window',None) is not None)
 assert app._calendar_window.winfo_exists()
 app._calendar_window.destroy();root.destroy()
 # Switching mode never imports or erases the SQLite booking archive.
 value=settings.load();value['local_bookings']=False;settings.save(value)
 from api import APIClient
 root=tk.Tk();root.withdraw();app=BookingApp(root)
 assert not app.local_bookings and isinstance(app.api,APIClient) and app.archive.path!=LocalArchive(ARCHIVE_SCOPE).path
 assert len(__import__('local_bookings').LocalBookingStore().all())==1
 root.destroy()
print('First-run local option, conditional tariffs, dynamic categories, live preview/edit, cross-section scan, local checkout correction, no-print total, calendar and mode separation passed')
