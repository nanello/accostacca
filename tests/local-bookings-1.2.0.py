# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local pricing boundaries, persistence, transactions, snapshots and offline adapter."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import datetime,timedelta
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from unittest.mock import patch
import os,sys,queue,time,sqlite3
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
with TemporaryDirectory() as temporary:
 os.environ['ACCOSTA_DATA_DIR']=temporary
 import operating_settings as settings
 from local_bookings import LocalBookingStore,LocalBookingClient,price_for,ARCHIVE_SCOPE
 from local_store import LocalArchive
 value=settings.load();value['local_bookings']=True;settings.save(value)
 old=deepcopy(value)
 for key in ['local_bookings','daily_rates','daily_grace_minutes','daily_extra_cents','daily_extra_cap_cents']:old.pop(key)
 assert settings.validate(old)['local_bookings'] is False
 now=[datetime(2026,12,1,10)];store=LocalBookingStore(clock=lambda:now[0])
 data=dict(name='Cliente Test',email='test@example.invalid',phone='3331234567',plate='ab123cd',model='ford focus',note='',language='it',parking_type='daily',vehicle_type='piccola',date_in='2026-12-01',time_in='10:00',date_out='2026-12-02',time_out='10:00',request_key='first')
 row=store.create(data);assert row['price']=='25.00' and row['plate']=='AB123CD' and row['_email_status']=='local'
 assert store.create(data)['id']==row['id'] and len(store.all())==1
 def rejected(fn):
  try:fn()
  except ValueError:return
  raise AssertionError('Invalid operation accepted')
 rejected(lambda:store.create(dict(data,name='Changed')))
 tariff=row['_tariff'];start=now[0]
 for duration,expected in [(timedelta(0),'25.00'),(timedelta(minutes=15),'25.00'),(timedelta(days=1),'25.00'),(timedelta(days=1,hours=1),'25.00'),(timedelta(days=1,hours=1,minutes=1),'27.00'),(timedelta(days=1,hours=8),'35.00'),(timedelta(days=2),'50.00')]:assert price_for(start,start+duration,tariff)[0]==expected
 rejected(lambda:price_for(start,start-timedelta(minutes=1),tariff))
 with ThreadPoolExecutor(max_workers=2) as pool:duplicates=list(pool.map(lambda _:store.create(dict(data,request_key='concurrent')),range(2)))
 assert duplicates[0]['id']==duplicates[1]['id'] and len(store.all())==2
 value['daily_rates'][1]['cents']=10000;value['daily_extra_cents']=700;settings.save(value)
 assert store.quote(dict(data,booking_id=row['id']))['price']=='25.00'
 fresh=store.create(dict(data,request_key='fresh'));assert fresh['price']=='100.00'
 active=store.advance(row['id'],'confermata');assert active['status']=='checkin'
 rejected(lambda:store.advance(row['id'],'confermata'))
 # Closing in the same minute still owes the first day; no duplicated payment.
 q=store.checkout_preview(row['id']);assert q['price']=='25.00'
 rejected(lambda:store.checkout(row['id'],dict(q,price='0.00')))
 rejected(lambda:store.checkout_preview(row['id'],'2026-12-01T10:01'))
 rejected(lambda:store.checkout_preview(row['id'],'2026-12-01T09:59'))
 changed=store.edit(row['id'],dict(note='New note'),dict(note=''))
 rejected(lambda:store.checkout(row['id'],q))
 rejected(lambda:store.edit(row['id'],dict(note='Stale'),dict(note='')))
 paid=store.checkout(row['id'],store.checkout_preview(row['id']));assert paid['status']=='pagato' and paid['paid_at']=='2026-12-01T10:00'
 rejected(lambda:store.checkout(row['id'],q));assert store.get(row['id'])['price']=='25.00'
 store.edit(row['id'],dict(note='Paid note'),dict(note='New note'))
 # Actual arrival changes the expected total; correction closes at the planned end.
 value=settings.DEFAULTS.copy();value=deepcopy(settings.DEFAULTS);value['local_bookings']=True;settings.save(value)
 corrected=store.create(dict(data,request_key='corrected'))
 now[0]=datetime(2026,12,1,5);corrected=store.advance(corrected['id'],'confermata');assert corrected['price']=='33.00'
 now[0]=datetime(2026,12,2,18)
 quote=store.checkout_preview(corrected['id']);assert quote['price']=='35.00' and quote['planned_price']=='33.00'
 quote=store.checkout_preview(corrected['id'],'2026-12-02T10:00');corrected=store.checkout(corrected['id'],quote)
 assert corrected['price']=='33.00' and corrected['time_out']=='10:00' and corrected['scheduled_time_out']=='10:00'
 assert corrected['payment_recorded_at'].startswith('2026-12-02T18:00')
 edited=store.edit(corrected['id'],dict(time_out='11:00'),dict(time_out='10:00'))
 assert edited['price']=='35.00' and edited['paid_at']=='2026-12-02T11:00'
 # Fixed prices stay fixed even across several days and later tariff changes.
 fixed=store.create(dict(data,request_key='fixed',vehicle_type='personalizzato',price='12.34',phone='',date_out='2026-12-08'))
 now[0]=datetime(2026,12,2,18);fixed=store.advance(fixed['id'],'confermata')
 now[0]=datetime(2026,12,9,18);fixed=store.checkout(fixed['id'],store.checkout_preview(fixed['id']));assert fixed['price']=='12.34'
 fixed=store.edit(fixed['id'],dict(price='15.00'),dict(price='12.34'));assert fixed['price']=='15.00'
 # Undo uses the pre-arrival date/time and recalculates with the stored tariff.
 undo=store.create(dict(data,request_key='undo'));undo=store.advance(undo['id'],'confermata');undo=store.undo_arrival(undo['id'])
 assert undo['status']=='confermata' and undo['date_in']=='2026-12-01' and undo['price']=='25.00'
 local=LocalArchive(ARCHIVE_SCOPE);remote=LocalArchive('https://example.invalid/api-prenotazioni.php');local.close(row['code'])
 assert not remote.contains(row['code']) and LocalArchive(ARCHIVE_SCOPE).contains(row['code'])
 assert LocalBookingStore().get(row['id'])['status']=='pagato'
 callbacks=queue.Queue();response=[];client=LocalBookingClient(dispatch=callbacks.put)
 with patch('requests.Session.request',side_effect=AssertionError('Network used in local mode')):
  client.get_all(callback=response.append,error_callback=lambda error:response.append(error))
  deadline=time.monotonic()+5
  while not response and time.monotonic()<deadline:
   try:callbacks.get(timeout=.1)()
   except queue.Empty:pass
 assert isinstance(response[0],list)
 with sqlite3.connect(store.path) as db:assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 db.close()
print('Local daily boundaries, snapshots, fixed prices, idempotency/concurrency, checkout corrections, stale guards, persistence, archive separation and zero-network adapter passed')
