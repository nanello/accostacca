# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Walk-in checkbox creates once, checks in safely and prints only after success."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime,timedelta
import sys,types,copy,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='test',REFRESH_INTERVAL=30)
from reception_app import BookingApp
from hourly_store import HourlyStore
from customer_store import CustomerStore
from local_store import LocalArchive

class API:
    def __init__(self,dispatch):
        self.creates=[]; self.advances=[]; self.failure=None; self.return_status='confermata'; self.rows=[]
    def get_all(self,callback,error_callback): callback(copy.deepcopy(self.rows))
    def quote(self,data,callback,error_callback): callback(dict(price='25.00',price_details='1gg'))
    def create(self,data,callback,error_callback):
        self.creates.append(copy.deepcopy(data))
        if self.failure=='create': error_callback('Creazione fallita'); return
        booking=dict(data,id=len(self.creates),code=f'GP-2026-TEST{len(self.creates):06d}',status=self.return_status,price=data.get('price','25.00'),language=data['lang'])
        self.rows.append(booking); callback(copy.deepcopy(booking))
    def advance(self,id,expected_status,callback,error_callback):
        self.advances.append((id,expected_status))
        if self.failure=='advance': error_callback('Arrivo fallito'); return
        assert expected_status=='confermata'
        booking=next(row for row in self.rows if row['id']==id)
        booking.update(status='checkin',date_in=datetime.now().strftime('%Y-%m-%d'),time_in=datetime.now().strftime('%H:%M:00'))
        callback(copy.deepcopy(booking))

with TemporaryDirectory() as folder:
    root=tk.Tk(); root.withdraw()
    with patch('reception_app.APIClient',API),patch('reception_app.LocalArchive',lambda endpoint:LocalArchive('test',folder)),patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(folder)),patch('customer_ui.CustomerStore',lambda *args:CustomerStore(folder)):
        app=BookingApp(root)
    prints=[]; app._print_booking=prints.append; app.notify=lambda *args:None
    def form():
        app._new_booking(); editor=app._editor
        for key,value in dict(name='Cliente test',plate='AB123CD',model='Fiat',phone='3331234567').items(): editor.variables[key].set(value)
        return editor
    editor=form(); assert not editor.checkin_now.get()
    editor._request_quote(); editor.save()
    assert app.current_booking['status']=='confermata' and not prints and not app.api.advances
    editor=form(); editor.variables['date_in'].set((datetime.now()+timedelta(days=2)).strftime('%d/%m/%Y'))
    editor.checkin_checkbox.invoke()
    assert editor.variables['date_in'].get()==datetime.now().strftime('%d/%m/%Y')
    assert all(str(widget.cget('state'))=='disabled' for widget in editor.arrival_fields)
    editor._request_quote(); editor.save()
    assert app.current_booking['status']=='checkin' and len(prints)==1 and prints[0]['status']=='checkin'
    assert app.api.advances==[(2,'confermata')] and app.api.creates[-1]['date_in']==datetime.now().strftime('%Y-%m-%d')
    assert not app._scan_busy and app._editor is None
    editor=form(); editor.checkin_checkbox.invoke(); editor.variables['vehicle_type'].set('Personalizzato'); editor.variables['price'].set('42.00'); editor.save()
    assert prints[-1]['price']=='42.00' and len(prints)==2
    editor=form(); editor.checkin_checkbox.invoke(); app.api.return_status='checkin'; editor._request_quote(); editor.save()
    assert len(prints)==2 and len(app.api.advances)==2, 'Retried create must not close an already checked-in booking'
    app.api.return_status='confermata'; app.api.failure='create'
    editor=form(); editor.checkin_checkbox.invoke(); editor._request_quote(); editor.save()
    assert app._editor is editor and not editor.saving and len(prints)==2 and len(app.api.advances)==2
    editor.close(); app.api.failure='advance'
    editor=form(); editor.checkin_checkbox.invoke(); editor._request_quote()
    with patch('reception_app.messagebox.showerror') as error: editor.save()
    assert error.called and app.current_booking['status']=='confermata' and len(prints)==2 and not app._scan_busy
    app.api.failure=None; app._edit_booking(); editor=app._editor
    assert not hasattr(editor,'checkin_checkbox'), 'Flag belongs only to new bookings'
    editor.close(); root.destroy()
print('Unchecked creation, actual arrival, fixed price, single entry print, retry guard and create/check-in failure recovery passed')
