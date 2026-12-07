# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Wheel routing over form fields and dynamically rebuilt month buttons."""
from pathlib import Path
import sys,types
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='')
import tkinter as tk
from tkinter import ttk
from customer_ui import enable_wheel
root=tk.Tk(); root.withdraw()
canvas=tk.Canvas(root,height=100); canvas.pack()
body=ttk.Frame(canvas); canvas.create_window(0,0,window=body)
field=ttk.Entry(body); field.pack()
attach=enable_wheel(canvas,body); canvas.configure(scrollregion=(0,0,300,3000))
field.event_generate('<MouseWheel>',delta=-120)
assert canvas.yview()[0]>0, 'Scroll over a form field'
canvas.yview_moveto(0)
field.event_generate('<MouseWheel>',delta=-60)
assert canvas.yview()[0]==0
field.event_generate('<MouseWheel>',delta=-60)
assert canvas.yview()[0]>0, 'Accumulate high-resolution wheel deltas'
button=ttk.Button(body,text='Pagamento mensile'); button.pack(); attach(body)
previous=canvas.yview()[0]; button.event_generate('<MouseWheel>',delta=-120)
assert canvas.yview()[0]>previous, 'New payment buttons inherit wheel handling'
other=tk.Canvas(root,height=100); other.pack(); other.configure(scrollregion=(0,0,300,3000))
other_body=ttk.Frame(other); other.create_window(0,0,window=other_body)
second=ttk.Button(other_body,text='Altra finestra'); second.pack(); enable_wheel(other,other_body)
previous=canvas.yview(); second.event_generate('<MouseWheel>',delta=-120)
assert other.yview()[0]>0 and canvas.yview()==previous, 'Only the hovered area scrolls'
other.destroy()
previous=canvas.yview()[0]; button.event_generate('<MouseWheel>',delta=120)
assert canvas.yview()[0]<previous, 'Closing another scroll area preserves this binding'
root.destroy()
print('Form fields, dynamic month cards, high-resolution wheel and isolated cleanup passed')
