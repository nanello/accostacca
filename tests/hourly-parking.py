# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,time,types
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='unused',API_KEY='test',REFRESH_INTERVAL=30)
from hourly_store import HourlyStore,charge,CATEGORIES
from api import extract_code
import receipt

for seconds,hours in [(0,1),(1,1),(3599,1),(3600,1),(3899,1),(3900,1),(3900.01,2),(7200,2),(7500,2),(7501,3),(11100,3),(11101,4),(86400,24)]:
    for _,rate,_ in CATEGORIES.values(): assert charge(1000,1000+seconds,rate)==(hours,hours*rate),(seconds,rate)
try: charge(100,99,300)
except ValueError: pass
else: raise AssertionError('Backward PC clock must block checkout')
assert extract_code("OR'2026'ABC123DE45\\")=='OR-2026-ABC123DE45'
with TemporaryDirectory() as folder:
    store=HourlyStore(folder); start=time.time()-3900
    row=store.enter('ab 123-cd','piccola',now=start)
    assert row['plate']=='AB123CD' and row['code'].startswith('OR-')
    assert HourlyStore(folder).get(row['code'])==row, 'Entry persists after reopening'
    try: store.enter('AB123CD','grande')
    except ValueError: pass
    else: raise AssertionError('Duplicate active plate accepted')
    try: store.close(row['code'],now=start-1)
    except ValueError: pass
    assert store.get(row['code'])['ended_at'] is None
    entry_data=store.receipt_data(row); assert entry_data['local_hourly'] and entry_data['date_out']==''
    paid,changed=store.close(row['code'],now=start+3900)
    assert changed and paid['amount_cents']==300 and paid['charged_hours']==1
    again,changed=store.close(row['code'],now=start+8000)
    assert not changed and again==paid, 'Repeated scan does not re-charge or change saved time'
    assert not store.rows() and len(store.rows(paid=True))==1
    assert store.enter('AB123CD','furgone')['rate_cents']==500
    removable=store.enter('DEL123','motorino')
    store.delete(removable['code']); assert store.get(removable['code']) is None
    with store.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM deleted_stays WHERE code=?',(removable['code'],)).fetchone()[0]==1
    assert store.enter('DEL123','piccola')['plate']=='DEL123'
    paid_data=store.receipt_data(paid); assert paid_data['price']==3 and paid_data['status']=='pagato'
    try:
        import zxingcpp
    except ImportError: pass
    else:
        assert row['code'] in {code.text for code in zxingcpp.read_barcodes(receipt.render(entry_data))}
    # UI flow uses only the local store. No booking API object exists in this fake app.
    import tkinter as tk
    from hourly_parking import HourlyParking
    from unittest.mock import patch
    root=tk.Tk(); root.withdraw(); printed=[]; notices=[]
    app=types.SimpleNamespace(root=root,_editor=None,_scan_busy=False,_show_section=lambda name:None,
        _print_booking=lambda data:printed.append(data),notify=lambda *args:notices.append(args))
    with patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(folder)): frame=HourlyParking(root,app)
    local=frame.store.enter('ZZ999YY','motorino',now=time.time()-60)
    assert frame.scan_frame.winfo_manager()=='pack' and frame.view_menu.current()==0
    frame.scan(code=local['code'],advance=False)
    assert not printed and frame.store.get(local['code'])['ended_at'] is None, 'Cerca only consults'
    frame.scan(code=local['code']); assert len(printed)==1 and printed[0]['price']==2
    assert frame.view_menu.current()==0 and frame.view.get()=='active', 'Checkout keeps the active view'
    frame.view_menu.current(0); frame.select_view(); assert frame.view.get()=='active'
    frame.view_menu.current(1); frame.select_view(); assert frame.view.get()=='paid'
    frame.scan(code=local['code'],advance=False)
    frame.scan(code=local['code']); assert len(printed)==1
    routed=[]; app.scan_entry=tk.Entry(root)
    app._on_scan=lambda **kwargs:routed.append((app.scan_entry.get(),kwargs['advance']))
    frame.scan(code='GP-2026-ABC123DE45'); assert len(printed)==1
    assert routed==[('GP-2026-ABC123DE45',True)]
    with patch('hourly_parking.messagebox.askyesno',return_value=False): frame.delete_selected()
    assert frame.store.get(local['code']) is not None
    with patch('hourly_parking.messagebox.askyesno',return_value=True): frame.delete_selected()
    assert frame.store.get(local['code']) is None
    frame.new_entry('grande'); assert frame._plate_dialog and app._editor is frame._plate_dialog
    frame._plate_dialog.event_generate('<Escape>'); frame._plate_dialog.destroy(); app._editor=None
    root.destroy()
print('Hourly tariffs/grace boundaries, persistence, duplicate plates/scans, clock reversal, receipts and isolated local UI passed')
