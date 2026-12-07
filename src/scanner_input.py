# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Recognize fast keyboard-wedge scans before the normal Return bindings."""
import re
import time
import tkinter as tk
from api import extract_code

class ScannerInput:
    def __init__(self,app,clock=time.monotonic):
        self.app=app; self.clock=clock; self.reset()
        self.tag='GarageScanner:'+str(app.root)
        app.root.bind_class(self.tag,'<KeyPress>',self.key)
        self.attach(app.root)

    def attach(self,widget):
        if self.tag not in widget.bindtags(): widget.bindtags((self.tag,)+widget.bindtags())
        for child in widget.winfo_children(): self.attach(child)

    def reset(self):
        self.buffer=''; self.times=[]; self.widget=None; self.original=None

    def key(self,event):
        app=self.app; widget=event.widget
        if app._editor or app._scan_busy or widget.winfo_toplevel()!=app.root:
            self.reset(); return
        if event.state & (0x4|0x20000): self.reset(); return
        now=self.clock()
        if event.keysym in ('Return','KP_Enter'):
            code=extract_code(self.buffer)
            valid=code and re.fullmatch(r'(?:GP|OR|CV)-[0-9]{4}-[A-Z0-9]{10}|[0-9]{5,}',code)
            fast=len(self.times)>=5 and (now-self.times[0])/len(self.times)<=.09 and now-self.times[-1]<=.18
            original=self.original; target=self.widget; self.reset()
            if valid and fast:
                if original is not None:
                    try:
                        target.delete(0,'end')
                        scanner_entries=[app.scan_entry,app.hourly.scan_entry,app.customers.scan_entry]
                        if hasattr(app,'conventions'): scanner_entries.append(app.conventions.scan_entry)
                        if target not in scanner_entries: target.insert(0,original)
                    except tk.TclError: pass
                app.root.after_idle(lambda value=code:app._dispatch_scan(value))
                return 'break'
            return
        character=event.char
        if not character or not character.isprintable():
            if event.keysym not in ('Shift_L','Shift_R','Caps_Lock'): self.reset()
            return
        if widget!=self.widget or (self.times and now-self.times[-1]>.18): self.reset()
        if not self.times:
            self.widget=widget
            try: self.original=widget.get()
            except (AttributeError,tk.TclError,TypeError): self.original=None
        self.buffer+=character; self.times.append(now)
        if len(self.buffer)>64: self.reset()
