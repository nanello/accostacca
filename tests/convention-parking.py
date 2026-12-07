# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Convention stays: isolated data, exact threshold, entry ticket and no checkout print."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,types,time,tkinter as tk
from tkinter import ttk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='test',REFRESH_INTERVAL=30)
from convention_store import ConventionStore,exceeded
from hourly_store import HourlyStore
from customer_store import CustomerStore
from local_store import LocalArchive
from api import extract_code
from reception_app import BookingApp
import receipt,zxingcpp

def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)

with TemporaryDirectory() as folder:
    store=ConventionStore(folder)
    a=store.enter('',now=100000); assert a['plate']=='0000001'
    assert not exceeded(a,105400) and exceeded(a,105400.01)
    closed,changed=store.close(a['code'],now=105400); assert changed and not exceeded(closed)
    repeated,changed=store.close(a['code'],now=200000); assert not changed and repeated==closed
    b=ConventionStore(folder).enter('',now=200000); assert b['plate']=='0000002'
    closed,changed=store.close(b['code'],now=205400.01); assert changed and exceeded(closed)
    assert exceeded(ConventionStore(folder).get(b['code']))
    c=store.enter('ab 123 cd',now=300000)
    try: store.enter('AB123CD',now=300001)
    except ValueError: pass
    else: raise AssertionError('Duplicate active plate accepted')
    try: store.close(c['code'],now=299999)
    except ValueError: pass
    else: raise AssertionError('Clock reversal accepted')
    assert not HourlyStore(folder).rows(), 'Convention must not enter the paid hourly list'
    assert extract_code(c['code'].replace('-',"'"))==c['code']
    image=receipt.render(store.receipt_data(c))
    assert image.width==576 and image.height<700
    decoded={result.text for result in zxingcpp.read_barcodes(image)}
    assert c['code'] in decoded and len(decoded)==1
    image.save(Path(__file__).resolve().parents[1]/'release/anteprima-convenzione.png')

class API:
    def __init__(self,dispatch): self.reads=0
    def get_all(self,callback,error_callback): self.reads+=1; callback([])
    def get_by_code(self,code,callback,error_callback): callback(None)

with TemporaryDirectory() as folder:
    root=tk.Tk(); root.withdraw()
    with patch('reception_app.APIClient',API),patch('reception_app.LocalArchive',lambda endpoint:LocalArchive('test',folder)),patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(folder)),patch('customer_ui.CustomerStore',lambda *args:CustomerStore(folder)):
        app=BookingApp(root)
    printed=[]; notices=[]; app._print_booking=printed.append; app.notify=lambda *args:notices.append(args)
    app.convention_button.invoke()
    assert app._section=='conventions' and app.conventions.filters.winfo_manager()=='pack'
    assert not app.hourly.filters.winfo_manager() and app.convention_button.cget('text')=='Convenzione F9'
    section=app.conventions
    section.new_entry(); dialog=app._editor
    button=next(w for w in descendants(dialog) if isinstance(w,ttk.Button) and w.cget('text')=='Registra ingresso e stampa')
    button.invoke()
    assert app._editor is None and len(printed)==1 and printed[0]['_convention_ticket']
    row=section.store.rows()[0]; assert row['plate']=='0000001' and section.selected['code']==row['code']
    section.scan(code=row['code'],advance=False); assert section.store.get(row['code'])['ended_at'] is None
    with patch('convention_store.time.time',return_value=row['started_at']+5401):
        app._show_section('bookings'); app.scan_entry.insert(0,row['code'].replace('-',"'")); app._on_scan(advance=True)
    assert app._section=='conventions' and len(printed)==1, 'Convention checkout must never print'
    assert section.view.get()=='active' and section.store.get(row['code'])['over_limit']==1
    section.view_menu.current(1); section.change_view()
    assert section.tree.item(row['code'],'tags')==('over',) and 'OLTRE LIMITE' in section.tree.item(row['code'],'values')
    section.scan(code=row['code']); assert len(printed)==1
    fresh=section.store.enter('CD456EF'); section.view.set('active'); section.selected=fresh; section.refresh()
    with patch('convention_parking.messagebox.askyesno',return_value=True): section.close_selected()
    assert section.store.get(fresh['code'])['ended_at'] is not None and len(printed)==1
    routed=[]; original=app._dispatch_scan; app._dispatch_scan=lambda code,**kwargs:routed.append((code,kwargs))
    section.scan(code='OR-2026-ABC123DE45',advance=False)
    assert routed==[('OR-2026-ABC123DE45',dict(advance=False))]
    app._dispatch_scan=original
    ordinary=app.hourly.store.enter('IJ456KL','piccola')
    section.scan(code=ordinary['code'],advance=False)
    assert app._section=='hourly' and app.hourly.store.get(ordinary['code'])['ended_at'] is None and len(printed)==1
    fresh=section.store.enter('EF789GH'); app._show_section('hourly'); app.hourly.scan(code=fresh['code'])
    assert section.store.get(fresh['code'])['ended_at'] is not None and len(printed)==1
    fresh=section.store.enter('GH123IJ'); app._show_section('bookings'); app._dispatch_scan(fresh['code'])
    assert app._section=='conventions' and section.store.get(fresh['code'])['ended_at'] is not None
    root.destroy()
print('Convention persistence, optional plate, 90-minute boundary, barcode, F9 entry, cross-section scans, history flag and silent checkout passed')
