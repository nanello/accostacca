# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Pre-widget scanner binding: routing, no double submit, normal typing and modal safety."""
from pathlib import Path
import sys,types,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='test')
from scanner_input import ScannerInput
root=tk.Tk(); root.withdraw(); search=tk.Entry(root); search.insert(0,'Mario')
scan=tk.Entry(root); hourly=tk.Entry(root); customer=tk.Entry(root)
button=tk.Button(root); calls=[]
app=types.SimpleNamespace(root=root,_editor=None,_scan_busy=False,scan_entry=scan,hourly=types.SimpleNamespace(scan_entry=hourly),customers=types.SimpleNamespace(scan_entry=customer),_dispatch_scan=calls.append)
now=[0.0]; scanner=ScannerInput(app,clock=lambda:now[0])
def send(text,widget=button,delay=.012):
    result=None
    for char in text:
        now[0]+=delay
        event=types.SimpleNamespace(widget=widget,char=char,keysym=char,state=0)
        result=scanner.key(event)
        if isinstance(widget,tk.Entry): widget.insert('end',char)
    now[0]+=delay
    result=scanner.key(types.SimpleNamespace(widget=widget,char='\r',keysym='Return',state=0))
    root.update_idletasks(); return result
assert send("GP'2026'79RH71EOZX")=='break' and calls==['GP-2026-79RH71EOZX']
assert send('OR-2026-ABC123DE45',search)=='break' and search.get()=='Mario'
assert calls[-1]=='OR-2026-ABC123DE45'
assert send("CV'2026'ABC123DE45")=='break' and calls[-1]=='CV-2026-ABC123DE45'
assert send('00001',customer)=='break' and calls[-1]=='00001' and not customer.get()
count=len(calls); assert send('GP-2026-ABC123DE45',delay=.25) is None and len(calls)==count
assert send('Mario Rossi') is None and len(calls)==count
app._editor=object(); assert send('00001') is None and len(calls)==count
app._editor=None; app._scan_busy=True; assert send('00001') is None and len(calls)==count
app._scan_busy=False
assert scanner.tag==button.bindtags()[0] and scanner.tag==scan.bindtags()[0]
# Actual Tk event ordering: a fast scan in a scanner entry must not also call its Return handler.
root.deiconify(); root.update(); scan.pack(); scan.focus_force(); root.update()
duplicates=[]; scan.bind('<Return>',lambda event:duplicates.append(True))
for char in 'GP-2026-ABC123DE45':
    now[0]+=.01
    scan.event_generate('<KeyPress>',keysym=char if char!='-' else 'minus')
now[0]+=.01; scan.event_generate('<KeyPress-Return>'); root.update()
assert calls[-1]=='GP-2026-ABC123DE45' and not duplicates
from reception_app import BookingApp
routed=[]
app._customers_unlocked=True
app._show_section=lambda section:routed.append(('section',section)) or True
app.customers.open_code=lambda code:routed.append(('customer',code,app._customers_unlocked))
app.hourly.scan=lambda **kwargs:routed.append(('hourly',kwargs))
app._on_scan=lambda **kwargs:routed.append(('booking',scan.get(),kwargs))
BookingApp._dispatch_scan(app,'00001')
assert routed[-1]==('customer','00001',False), 'Monthly scan must request a profile again'
BookingApp._dispatch_scan(app,'OR-2026-ABC123DE45')
assert routed[-1]==('hourly',dict(code='OR-2026-ABC123DE45',advance=True))
BookingApp._dispatch_scan(app,"GP'2026'79RH71EOZX")
assert routed[-1]==('booking','GP-2026-79RH71EOZX',dict(advance=True))
root.destroy()
print('Global rapid scan, apostrophes, filter restoration, client cards, slow typing, modal/busy guards and single Enter dispatch passed')
