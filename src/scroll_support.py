# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
import tkinter as tk
from tkinter import ttk

def enable_wheel(canvas,content):
    """Route wheel events from canvas children without global mouse bindings."""
    tag='CustomerScroll:'+str(canvas)
    remainder=0
    canvas.configure(yscrollincrement=24)
    def wheel(event):
        nonlocal remainder
        # Text areas and vehicle lists retain their own scrolling when needed.
        if isinstance(event.widget,(tk.Text,tk.Listbox,ttk.Treeview)):
            first,last=event.widget.yview()
            if last-first<.999: return None
        if getattr(event,'num',None) in (4,5): steps=-3 if event.num==4 else 3
        else:
            remainder+=event.delta
            notches=int(remainder/120)
            remainder-=notches*120
            steps=-3*notches
        if steps: canvas.yview_scroll(steps,'units')
        return 'break'
    sequences=('<MouseWheel>','<Button-4>','<Button-5>')
    for sequence in sequences: canvas.bind_class(tag,sequence,wheel)
    def attach(widget):
        if tag not in widget.bindtags(): widget.bindtags((tag,)+widget.bindtags())
        for child in widget.winfo_children(): attach(child)
    def cleanup(event):
        if event.widget==canvas:
            for sequence in sequences: canvas.unbind_class(tag,sequence)
    canvas.bind('<Destroy>',cleanup,add='+')
    attach(canvas); attach(content)
    return attach
