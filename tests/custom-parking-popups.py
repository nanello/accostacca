# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Two-step custom entry: no record or print before confirming the price."""
from pathlib import Path
import sys,types,tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='')
import tkinter as tk
from tkinter import ttk
from hourly_parking import HourlyParking
from hourly_store import HourlyStore

def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)
def button(dialog,text): return next(w for w in descendants(dialog) if isinstance(w,ttk.Button) and str(w['text'])==text)
def entry(dialog): return next(w for w in descendants(dialog) if isinstance(w,ttk.Entry))

with tempfile.TemporaryDirectory() as directory:
    root=tk.Tk(); root.withdraw(); printed=[]
    app=types.SimpleNamespace(root=root,_editor=None,_scan_busy=False,_printing=False,_show_section=lambda section:None,_print_booking=printed.append,notify=lambda *args:None)
    with patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(directory)): frame=HourlyParking(root,app)
    frame.new_entry('personalizzato'); first=app._editor
    assert len([w for w in descendants(first) if isinstance(w,ttk.Entry)])==1
    entry(first).insert(0,'?'); button(first,'Conferma targa').invoke()
    assert app._editor==first and not frame.store.rows() and not printed
    entry(first).delete(0,'end'); entry(first).insert(0,'AB123CD'); button(first,'Conferma targa').invoke()
    second=app._editor
    assert second!=first and not first.winfo_exists() and not frame.store.rows() and not printed
    entry(second).insert(0,'-5'); button(second,'Conferma prezzo e stampa').invoke()
    assert app._editor==second and not frame.store.rows() and not printed
    entry(second).delete(0,'end'); entry(second).insert(0,'17,50'); button(second,'Conferma prezzo e stampa').invoke()
    assert app._editor is None and len(printed)==1
    assert frame.store.rows()[0]['fixed_cents']==1750 and printed[0]['fixed_cents']==1750
    frame.new_entry('personalizzato'); entry(app._editor).insert(0,'EF456GH'); button(app._editor,'Conferma targa').invoke()
    button(app._editor,'Annulla').invoke()
    assert app._editor is None and len(frame.store.rows())==1 and len(printed)==1
    root.destroy()
print('Sequential plate/price dialogs, validation, final-only save/print and cancellation passed')
