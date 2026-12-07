# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Disposable monthly customer, barcode and scanner integration checks."""
from pathlib import Path
import sys,types,tempfile
from datetime import date,timedelta
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='unused',API_KEY='test',REFRESH_INTERVAL=30)
import tkinter as tk
from PIL import Image
import zxingcpp
import reception_app as ui
from customer_store import CustomerStore,periods_for,month_date
from customer_card import save_card
from hourly_store import HourlyStore
from local_store import LocalArchive
from api import extract_code
def grant(app,*args,**kwargs):
    app._customer_actor=dict(role='admin',name='Amministratore'); return True
authorization=patch('customer_access.ask_customer_access',side_effect=grant).start()
patch('customer_ui.ask_customer_access',side_effect=grant).start()

class API:
    def __init__(self,dispatch): self.reads=0
    def get_all(self,callback,error_callback): self.reads+=1; callback([])
    def get_by_code(self,*args,**kwargs): raise AssertionError('Customer lookup reached website')

def values(**extra):
    return dict(name='Mario Rossi',address='Via Test 5, Napoli',mobile='+39 3331234567',monthly_amount='150,00',billing_mode='calendar',starts_on=date.today().replace(day=1).isoformat(),**extra)
fleet=[dict(plate='AB123CD',model='Fiat Panda'),dict(plate='EF456GH',model='Fiat 500')]
with tempfile.TemporaryDirectory() as folder:
    store=CustomerStore(folder); first=store.save(values(),fleet)
    assert first['code']=='00001' and len(first['vehicles'])==2
    assert CustomerStore(folder).by_code('00001')['name']=='Mario Rossi'
    rolling=dict(billing_mode='rolling',starts_on='2024-01-31',first_end_on='2024-02-28')
    periods=periods_for(rolling,2024)
    assert periods[:3]==[(date(2024,1,31),date(2024,2,28)),(date(2024,2,29),date(2024,3,30)),(date(2024,3,31),date(2024,4,29))]
    assert all(a[1]+timedelta(days=1)==b[0] for a,b in zip(periods,periods[1:]))
    for day in (1,15,28,29,30,31):
        start=date(2024,1,day); end=month_date(start,1)-timedelta(days=1)
        sample=dict(billing_mode='rolling',starts_on=start.isoformat(),first_end_on=end.isoformat())
        combined=sorted(set(periods_for(sample,2024)+periods_for(sample,2025)))
        assert all(a[1]+timedelta(days=1)==b[0] for a,b in zip(combined,combined[1:]))
    current=store.periods(first['id'],date.today().year)[0]
    paid,changed=store.record_payment(first['id'],current['start']); assert changed and paid['amount_cents']==15000
    assert not store.record_payment(first['id'],current['start'])[1]
    changed_values=values(); changed_values['monthly_amount']='175'
    first=store.save(changed_values,fleet,first['id'],first['revision'])
    assert store.periods(first['id'],date.today().year)[0]['payment']['amount_cents']==15000
    next_start=date.fromisoformat(current['end'])+timedelta(days=1)
    assert next(p for p in store.periods(first['id'],next_start.year) if p['start']==next_start.isoformat())['due_cents']==17500
    try: store.save(changed_values,fleet,first['id'],0)
    except ValueError: pass
    else: raise AssertionError('Stale edit allowed')
    store.undo_payment(first['id'],current['start'])
    with store.connect() as db: assert db.execute("SELECT COUNT(*) FROM customer_audit WHERE action='payment_cancelled'").fetchone()[0]==1
    first=store.set_active(first['id'],False,first['revision'])
    second=store.save(values(),fleet); assert second['code']=='00002'
    assert store.by_code('00001')['active']==0
    card=Path(folder)/'card.png'; save_card(first,card)
    with Image.open(card) as image:
        assert image.size==(1004,650) and abs(image.info['dpi'][0]-300)<1
        assert '00001' in [item.text for item in zxingcpp.read_barcodes(image)]
    assert extract_code('00001\\')=='00001'
    root=tk.Tk(); root.withdraw()
    with patch.object(ui,'APIClient',API),patch.object(ui,'LocalArchive',lambda endpoint:LocalArchive('test',folder)),patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(folder)),patch('customer_ui.CustomerStore',lambda *args:store): app=ui.BookingApp(root)
    reads=app.api.reads
    monthly_prints=[]; app._print_booking=monthly_prints.append
    with store.connect() as db: before=db.execute('SELECT COUNT(*) FROM monthly_payments').fetchone()[0]; audits=db.execute('SELECT COUNT(*) FROM customer_audit').fetchone()[0]
    for _ in range(2):
        app._show_section('bookings'); app.scan_entry.insert(0,'00001\\'); app._on_scan(advance=True)
        assert app._section=='customers' and app.customers.selected['code']=='00001'
        assert app.customers.tabs.index(app.customers.tabs.select())==0 and app._editor is None
    app._show_section('hourly'); app.hourly.scan(code='00002',advance=True)
    assert app._section=='customers' and app.customers.selected['code']=='00002'
    app.customers.new_customer(); editor=app._editor
    for key,value in values().items():
        if key=='name' and 'first_name' in editor.variables:
            parts=value.split(maxsplit=1); editor.variables['first_name'].set(parts[0]); editor.variables['last_name'].set(parts[1] if len(parts)>1 else '')
        if key in editor.variables: editor.variables[key].set(value)
    editor.plate.set('JK789LM'); editor.save()
    assert app._editor is None and app.customers.selected['code']=='00003'
    app.customers.open_scan(); app.customers.scan_entry.insert(0,'00001'); app.customers.scan()
    assert app.customers.selected['code']=='00001' and app.customers.view.get()=='Disattivati'
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM monthly_payments').fetchone()[0]==before
        assert db.execute("SELECT COUNT(*) FROM customer_audit WHERE action='payment_recorded'").fetchone()[0]==1
    app.customers.open_code('00002')
    with patch.object(app.customers.tree,'identify_row',return_value=str(second['id'])):
        app.customers.double_click(types.SimpleNamespace(y=1))
    assert app._editor is not None and app._editor.customer['id']==second['id']
    app._editor.close()
    period=store.periods(second['id'],date.today().year)[0]
    app.customers.open_payment(period)
    with patch('customer_ui.messagebox.askyesno',return_value=False): app._editor.pay()
    assert store.periods(second['id'],date.today().year)[0]['payment'] is None
    with patch('customer_ui.messagebox.askyesno',return_value=True): app._editor.pay()
    assert app._editor is None and store.periods(second['id'],date.today().year)[0]['state']=='paid'
    root.destroy()
print('Local customer persistence, monthly anchors, fee history, duplicate protection, card decode and read-only scanner routing passed')
