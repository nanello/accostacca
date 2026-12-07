# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Large booking form with date pickers, clear groups and fixed save/cancel."""
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from tkcalendar import DateEntry
from input_helpers import UppercaseEntry

def build(editor,initial):
    CHOICES=editor.choices
    screen=editor.winfo_screenwidth(),editor.winfo_screenheight()
    width=min(1120,screen[0]-60); height=min(880,screen[1]-80)
    root=editor.app.root
    x=max(0,root.winfo_rootx()+(root.winfo_width()-width)//2); y=max(0,root.winfo_rooty()+(root.winfo_height()-height)//2)
    editor.geometry(f'{width}x{height}+{x}+{y}'); editor.minsize(min(900,width),min(650,height)); editor.resizable(True,True)
    title=ttk.Frame(editor,padding=(20,12)); title.pack(fill='x')
    ttk.Label(title,text='Modifica prenotazione' if editor.booking else 'Nuovo B&B',font=('Segoe UI',22,'bold')).pack(anchor='w')
    if not editor.booking:
        style=ttk.Style(editor)
        style.configure('WalkIn.TCheckbutton',font=('Segoe UI',19,'bold'),padding=(16,16),background='#e5f4e8',foreground='#14532d',indicatorsize=28)
        style.map('WalkIn.TCheckbutton',background=[('selected','#bde5c6'),('active','#d0ecd6')])
        editor.checkin_checkbox=ttk.Checkbutton(title,text='CLIENTE GIÀ ARRIVATO\nRegistra entrata e stampa ticket',style='WalkIn.TCheckbutton',variable=editor.checkin_now,command=editor._checkin_mode)
        editor.checkin_checkbox.pack(fill='x',anchor='w',pady=(10,0))
    if editor.booking:
        ttk.Label(title,text=f"{editor.booking['code']} · {editor.booking['status'].upper()} (codice e stato di sola lettura)",font=('Segoe UI',13)).pack(anchor='w',pady=4)
    footer=ttk.Frame(editor,padding=(20,10)); footer.pack(side='bottom',fill='x')
    editor.quote_total=tk.StringVar()
    ttk.Label(footer,textvariable=editor.quote_total,font=('Segoe UI',20,'bold'),foreground='#17603b').pack(anchor='e',pady=5)
    editor.error=tk.StringVar()
    editor.error_label=ttk.Label(footer,textvariable=editor.error,foreground='#a32020',font=('Segoe UI',14),wraplength=max(200,width-40),justify='left')
    editor.error_label.pack(fill='x',anchor='w',pady=5)
    footer.bind('<Configure>',lambda event:editor.error_label.configure(wraplength=max(200,event.width-40)))
    editor.cancel=ttk.Button(footer,text='Annulla',command=editor.close); editor.cancel.pack(side='left')
    editor.save_button=ttk.Button(footer,text='Salva modifiche' if editor.booking else 'Crea prenotazione',command=editor.save); editor.save_button.pack(side='right')
    viewport=ttk.Frame(editor); viewport.pack(fill='both',expand=True)
    canvas=tk.Canvas(viewport,highlightthickness=0,bg='#edf2f6'); canvas.pack(side='left',fill='both',expand=True)
    scroll=ttk.Scrollbar(viewport,orient='vertical',command=canvas.yview); scroll.pack(side='right',fill='y'); canvas.configure(yscrollcommand=scroll.set)
    body=ttk.Frame(canvas,padding=18); window=canvas.create_window(0,0,anchor='nw',window=body)
    body.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda event:canvas.itemconfigure(window,width=event.width))
    body.columnconfigure(0,weight=1); body.columnconfigure(1,weight=1)
    client=ttk.LabelFrame(body,text='1 · Cliente e veicolo',padding=16)
    stay=ttk.LabelFrame(body,text='2 · Sosta e tariffa',padding=16)
    client.grid(row=0,column=0,sticky='nsew',padx=(0,10)); stay.grid(row=0,column=1,sticky='nsew',padx=(10,0))
    editor.variables={}; editor.price_entry=None; editor.arrival_fields=[]
    first=None
    for key,label in [('name','Nome e cognome'),('plate','Targa'),('model','Modello veicolo'),('phone','Telefono'),('email','Email (facoltativa)')]:
        ttk.Label(client,text=label,font=('Segoe UI',14)).pack(anchor='w',pady=(7,3))
        variable=tk.StringVar(value=str(initial.get(key) or '')); editor.variables[key]=variable
        entry=(UppercaseEntry if key in ('plate','model') else ttk.Entry)(client,textvariable=variable,font=('Segoe UI',18)); entry.pack(fill='x',ipady=7,pady=(0,5))
        if first is None: first=entry
    if not editor.booking:
        ttk.Label(client,text='Prenotazione locale: email conservata come contatto, senza invii automatici.' if getattr(editor.app.api,'is_local',False) else 'Se inserisci l’email, il cliente riceve la conferma nella lingua scelta.',wraplength=420,font=('Segoe UI',12)).pack(anchor='w',pady=6)
    for suffix,label in [('in','Arrivo'),('out','Partenza prevista')]:
        ttk.Label(stay,text=label,font=('Segoe UI',15,'bold')).pack(anchor='w',pady=(8,4))
        row=ttk.Frame(stay); row.pack(fill='x',pady=(0,8)); row.columnconfigure(0,weight=2); row.columnconfigure(1,weight=1)
        date_key='date_'+suffix; time_key='time_'+suffix
        variable=tk.StringVar(); editor.variables[date_key]=variable
        picker=DateEntry(row,textvariable=variable,date_pattern='dd/MM/yyyy',font=('Segoe UI',20),width=13)
        picker.grid(row=0,column=0,sticky='ew',ipady=7,padx=(0,12)); picker.set_date(datetime.strptime(initial[date_key],'%Y-%m-%d'))
        time_variable=tk.StringVar(value=str(initial[time_key])[:5]); editor.variables[time_key]=time_variable
        from time_entry import TimeEntry
        time_field=TimeEntry(row,textvariable=time_variable,font=('Segoe UI',18),width=7)
        time_field.grid(row=0,column=1,sticky='ew',ipady=7)
        if suffix=='in': editor.arrival_fields=[picker,time_field]
        ttk.Label(stay,text='Giorno / mese / anno                         Ora · HH:MM',font=('Segoe UI',11)).pack(anchor='w')
    if not editor.booking:
        for key,label in [('vehicle_type','Categoria veicolo')]:
            ttk.Label(stay,text=label,font=('Segoe UI',14)).pack(anchor='w',pady=(8,3))
            selected=next(label for label,value in CHOICES[key].items() if value==initial[key])
            variable=tk.StringVar(value=selected); editor.variables[key]=variable
            ttk.Combobox(stay,textvariable=variable,values=tuple(CHOICES[key]),state='readonly',font=('Segoe UI',20)).pack(fill='x',ipady=5)
        ttk.Label(stay,text='Prenotazione giornaliera',font=('Segoe UI',15,'bold')).pack(anchor='w',pady=(12,4))
    ttk.Label(stay,text='Prezzo € · fisso per Personalizzato',font=('Segoe UI',14)).pack(anchor='w',pady=(8,3))
    variable=tk.StringVar(value=str(initial.get('price') or ('0.00' if editor.booking else ''))); editor.variables['price']=variable
    editor.price_entry=ttk.Entry(stay,textvariable=variable,font=('Segoe UI',19)); editor.price_entry.pack(fill='x',ipady=7)
    ttk.Label(stay,text='Lingua cliente / ricevuta',font=('Segoe UI',14)).pack(anchor='w',pady=(8,3))
    language=tk.StringVar(value='English' if initial.get('language')=='en' else 'Italiano'); editor.variables['language']=language
    ttk.Combobox(stay,textvariable=language,values=tuple(CHOICES['language']),state='readonly',font=('Segoe UI',20)).pack(fill='x',ipady=5)
    editor.price_hint=tk.StringVar(value='')
    ttk.Label(stay,textvariable=editor.price_hint,wraplength=420,font=('Segoe UI',12)).pack(anchor='w',pady=8)
    if editor.booking:
        editor.variables['vehicle_type']=tk.StringVar(value=next(label for label,value in CHOICES['vehicle_type'].items() if value==initial['vehicle_type']))
        editor.variables['price'].trace_add('write',editor._fixed_preview)
        for key in ('date_in','time_in','date_out','time_out'): editor.variables[key].trace_add('write',lambda *args:editor._price_mode())
    else:
        editor.variables['vehicle_type'].trace_add('write',lambda *args:editor._price_mode())
        for key in ('date_in','time_in','date_out','time_out'): editor.variables[key].trace_add('write',lambda *args:editor._price_mode())
        editor.variables['price'].trace_add('write',editor._fixed_preview)
    notes=ttk.LabelFrame(body,text='Note (facoltative)',padding=12); notes.grid(row=1,column=0,columnspan=2,sticky='ew',pady=12)
    editor.notes=tk.Text(notes,height=3,font=('Segoe UI',15),wrap='word'); editor.notes.pack(fill='x'); editor.notes.insert('1.0',str(initial.get('note') or ''))
    editor._price_mode()
    if editor.booking and editor.booking.get('status')!='pagato' and editor.booking.get('vehicle_type')!='personalizzato':
        ttk.Label(body,text='La scansione finale ricalcola il totale sulla sosta effettiva.',font=('Segoe UI',12)).grid(row=2,column=0,columnspan=2,sticky='w')
    from customer_ui import enable_wheel
    enable_wheel(canvas,body)
    editor.after(80,first.focus_set)
