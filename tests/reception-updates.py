# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,types,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='')
from hourly_store import HourlyStore
from booking_editor import BookingEditor
from time_entry import TimeEntry
with TemporaryDirectory() as folder:
    store=HourlyStore(folder)
    first=store.enter('','piccola'); assert first['plate']=='0000001'
    store.delete(first['code'])
    store=HourlyStore(folder)
    second=store.enter('','personalizzato',fixed_amount='12.50')
    assert second['plate']=='0000002' and second['fixed_cents']==1250
    assert store.enter('','motorino')['plate']=='0000003'
root=tk.Tk(); root.withdraw()
entry=TimeEntry(root); entry.insert(0,'1234'); entry._format(); assert entry.get()=='12:34'
entry.insert('end','a'); assert entry.get()=='12:34'
requests=[]
api=types.SimpleNamespace(quote=lambda data,callback,error_callback:requests.append((data,callback,error_callback)))
app=types.SimpleNamespace(root=root,api=api,_editor=None,_update_buttons=lambda:None,_focus_scanner=lambda:None)
booking=dict(id=1,code='GP-2026-ABC123DE45',status='confermata',name='Test',plate='AB123CD',phone='123456',model='Auto',date_in='2026-11-15',time_in='10:00',date_out='2026-11-18',time_out='10:00',vehicle_type='piccola',parking_type='daily',price='75.00')
editor=BookingEditor(app,booking); app._editor=editor
assert not requests and '75,00' in editor.quote_total.get()
editor.variables['time_out'].set('14:00'); editor._request_quote()
assert requests[-1][0]['time_out']=='14:00'
assert requests[-1][0]['booking_id']==booking['id'], 'Existing previews must identify the saved booking rate'
requests[-1][1](dict(price='84.00',price_details='3gg + extra'))
assert '84,00' in editor.quote_total.get()
editor.variables['time_out'].set('10:00')
assert editor.variables['price'].get()=='75.00'
editor.close()
booking.update(vehicle_type='personalizzato',price='42.00')
editor=BookingEditor(app,booking); app._editor=editor
editor.variables['time_out'].set('15:00')
assert editor.variables['price'].get()=='42.00' and '42,00' in editor.quote_total.get()
editor.close(); root.destroy()
print('Anonymous numbering persists, edited bookings preview rates, custom totals stay fixed, numeric time input passed')
