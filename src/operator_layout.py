# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
import operating_settings as operating
"""Stable operator layout: actions are outside the expanding booking list."""
import tkinter as tk
from tkinter import ttk
from datetime import datetime
from hourly_parking import HourlyParking
from customer_ui import CustomerSection
from convention_parking import ConventionParking

BG='#edf2f6'; ACCENT='#214A62'; WHITE='#ffffff'; TEXT='#152b3b'
STATUS_COLORS={'confermata':'#174e78','checkin':'#17603b','pagato':'#6b3030'}
READY='Pronto · Scansione automatica · '+' · '.join(r['key']+' '+r['name'] for r in operating.active_rates() if r['key'])+' · F9 Convenzione'

def plain_function_key(event,callback):
    # Do not intercept Alt+F4 (Windows close) or Ctrl-modified function keys.
    # On Windows Tk's 0x0008 flag can be present for Num Lock; Alt is 0x20000.
    if event.state & (0x0004|0x20000): return None
    callback()
    return 'break'

def build(app):
    root=app.root
    style=ttk.Style(root); style.theme_use('clam'); style.configure('.',font=('Segoe UI',14))
    style.configure('TButton',padding=(14,14),font=('Segoe UI',14,'bold'))
    style.configure('Entrance.TButton',background='#17603b',foreground=WHITE)
    style.map('Entrance.TButton',background=[('disabled','#d1e5d9'),('pressed','#104c2e'),('active','#1f754b')],foreground=[('disabled','#66716b'),('!disabled',WHITE)])
    style.configure('Exit.TButton',background='#b32626',foreground=WHITE)
    style.map('Exit.TButton',background=[('disabled','#efd4d4'),('pressed','#8f1e1e'),('active','#d03333')],foreground=[('disabled','#786666'),('!disabled',WHITE)])
    root.option_add('*TCombobox*Listbox.font',('Segoe UI',20))
    root.option_add('*TCombobox*Listbox.selectBorderWidth',4)
    style.configure('TCombobox',font=('Segoe UI',20),arrowsize=28,padding=(8,5))
    style.configure('Nav.TButton',font=('Segoe UI',22,'bold'),padding=(20,18),background='#e1eaf0',foreground=TEXT)
    style.configure('Selected.Nav.TButton',font=('Segoe UI',22,'bold'),padding=(20,18),background=ACCENT,foreground=WHITE)
    style.map('Selected.Nav.TButton',background=[('active','#356079')],foreground=[('active',WHITE)])
    style.configure('Compact.Nav.TButton',font=('Segoe UI',13,'bold'),padding=(12,5),background='#e1eaf0',foreground=TEXT)
    style.configure('Header.TButton',font=('Segoe UI',12,'bold'),padding=(10,12))
    style.configure('Selected.Header.TButton',font=('Segoe UI',12,'bold'),padding=(10,12),background='#17603b',foreground=WHITE)
    style.configure('Filter.TCombobox',font=('Segoe UI',13),arrowsize=20,padding=(5,3))
    style.configure('HourlyQuick.TButton',font=('Segoe UI',13,'bold'),padding=(6,10))
    style.configure('Treeview',font=('Segoe UI',14),rowheight=44,background=WHITE,fieldbackground=WHITE,foreground=TEXT)
    style.configure('Treeview.Heading',font=('Segoe UI',13,'bold'),padding=(8,12))
    style.map('Treeview',background=[('selected',ACCENT)],foreground=[('selected',WHITE)])
    header=tk.Frame(root,bg=ACCENT,padx=14,pady=10); header.pack(fill='x')
    header.columnconfigure(1,weight=1)
    brand=tk.Frame(header,bg=ACCENT); brand.grid(row=0,column=0,sticky='w')
    tk.Label(brand,text=operating.load()['company']['name'],font=('Segoe UI',20,'bold'),fg=WHITE,bg=ACCENT).pack(side='left')
    tk.Label(brand,text='Prenotazioni locali' if app.local_bookings else 'Prenotazioni dal sito',font=('Segoe UI',10),fg=WHITE,bg=ACCENT).pack(side='bottom',anchor='w')
    app.clock_text=tk.StringVar()
    app.clock_label=tk.Label(header,textvariable=app.clock_text,font=('Consolas',22,'bold'),fg=WHITE,bg=ACCENT,anchor='center')
    app.clock_label.grid(row=0,column=1,sticky='nsew',padx=12)
    clock_timer=None
    def tick_clock():
        nonlocal clock_timer
        app.clock_text.set(datetime.now().strftime('%d/%m/%Y %H:%M:%S'))
        clock_timer=root.after(1000,tick_clock)
    def stop_clock(event):
        if event.widget==app.clock_label and clock_timer: root.after_cancel(clock_timer)
    app.clock_label.bind('<Destroy>',stop_clock)
    tick_clock()
    header_actions=tk.Frame(header,bg=ACCENT); header_actions.grid(row=0,column=2,sticky='e')
    app.convention_button=ttk.Button(header_actions,text='Convenzione F9',command=lambda:app._show_section('conventions'),style='Header.TButton'); app.convention_button.pack(side='left',padx=4)
    ttk.Button(header_actions,text='Nuovo B&B',command=app._new_booking,style='Header.TButton').pack(side='left',padx=4)
    app.calendar_button=ttk.Button(header_actions,text='Calendario Prenotazioni',command=app._open_calendar,style='Header.TButton'); app.calendar_button.pack(side='left',padx=4)
    app.customer_button=ttk.Button(header_actions,text='Anagrafica Clienti',command=lambda:app._show_section('customers'),style='Header.TButton')
    app.customer_button.pack(side='left',padx=4)
    ttk.Button(header_actions,text='Stampante',command=app._printer_settings,style='Header.TButton').pack(side='left',padx=4)
    from setup_ui import open_settings
    ttk.Button(header_actions,text='Impostazioni',command=lambda:open_settings(app),style='Header.TButton').pack(side='left',padx=4)
    def header_size(event):
        compact=event.width<brand.winfo_reqwidth()+app.clock_label.winfo_reqwidth()+header_actions.winfo_reqwidth()+56
        app.clock_label.grid_configure(columnspan=2 if compact else 1)
        header_actions.grid_configure(row=1 if compact else 0,column=0 if compact else 2,columnspan=3 if compact else 1)
    header.bind('<Configure>',header_size)
    nav=ttk.Frame(root,padding=(12,6)); nav.pack(fill='x')
    nav.columnconfigure(0,weight=1); nav.columnconfigure(1,weight=1)
    app._section='hourly'
    app.nav_buttons={}
    for column,(section,label) in enumerate([('hourly','Parcheggio orario'),('bookings','Prenotazioni')]):
        button=ttk.Button(nav,text=label,command=lambda value=section:app._show_section(value),style='Selected.Nav.TButton' if section=='hourly' else 'Nav.TButton')
        button.grid(row=0,column=column,sticky='ew',padx=4,pady=4); app.nav_buttons[section]=button
    status=ttk.Frame(root); status.pack(fill='x'); app.status_bar=status
    app.booking_filters=ttk.Frame(status,padding=(4,3)); app.booking_filters.pack(side='right')
    app.view=tk.StringVar(value='active')
    app.view_menu=ttk.Combobox(app.booking_filters,values=('Attive (0)','Storiche (0)'),state='readonly',width=13,font=('Segoe UI',13),style='Filter.TCombobox')
    app.view_menu.current(0); app.view_menu.pack(side='left',padx=4)
    app.view_menu.bind('<<ComboboxSelected>>',app._select_view)
    app.filter=tk.StringVar(); app.filter.trace_add('write',lambda *args:app._render_list())
    from booking_calendar import FilterEntry
    app.filter_entry=FilterEntry(app.booking_filters,app.filter); app.filter_entry.pack(side='left',padx=4)
    app.toast=tk.Label(status,text=READY,anchor='w',font=('Segoe UI',11,'bold'),bg='#dce8f1',fg=TEXT,padx=12,pady=6,wraplength=1200,justify='left'); app.toast.pack(side='left',fill='both',expand=True)
    app.toast.bind('<Configure>',lambda event:app.toast.configure(wraplength=max(200,event.width-32)))
    app.content=ttk.Frame(root); app.content.pack(fill='both',expand=True)
    app.bookings_panel=ttk.Frame(app.content,padding=(12,6)); app.bookings_panel.pack(fill='both',expand=True)
    parent=app.bookings_panel
    # These are reserved before the expanding table, so list size cannot hide them.
    app.action_frame=ttk.Frame(parent,padding=(0,6)); app.action_frame.pack(side='bottom',fill='x')
    buttons=[('btn_arrivo','Entrata',app._segna_arrivo),('btn_partenza','Uscita',app._segna_partenza),('btn_edit','Dettagli / Modifica',app._edit_booking),('btn_reprint','Ristampa',app._reprint),('btn_close','Archivia',app._close_local),('btn_riporta','Annulla Arrivo',app._riporta_confermata)]
    for index,(attribute,label,callback) in enumerate(buttons):
        button_style={'btn_arrivo':'Entrance.TButton','btn_partenza':'Exit.TButton'}.get(attribute,'TButton')
        button=ttk.Button(app.action_frame,text=label,command=callback,state='disabled',style=button_style)
        button.grid(row=index//3,column=index%3,sticky='ew',padx=4,pady=3)
        setattr(app,attribute,button)
    for column in range(3): app.action_frame.columnconfigure(column,weight=1)
    app.summary_frame=ttk.Frame(parent,padding=6); app.summary_frame.pack(side='bottom',fill='x')
    app.detail_label=tk.Text(app.summary_frame,height=3,font=('Segoe UI',14),wrap='word',bg=WHITE,fg=TEXT,relief='flat',padx=12,pady=8,state='disabled'); app.detail_label.pack(fill='x')
    app.scan_bar=ttk.Frame(parent,padding=(4,8))
    ttk.Label(app.scan_bar,text='Scansiona o inserisci il codice',font=('Segoe UI',14,'bold')).pack(side='left',padx=6)
    app.scan_entry=ttk.Entry(app.scan_bar,font=('Consolas',20)); app.scan_entry.pack(side='left',fill='x',expand=True,ipady=8)
    app.scan_entry.bind('<Return>',lambda event:app._on_scan(event,advance=True))
    app.scan_entry.bind('<Escape>',lambda event:app._hide_scan())
    ttk.Button(app.scan_bar,text='Cerca',command=app._on_scan).pack(side='left',padx=6)
    app.scan_bar.pack(fill='x',pady=6)
    app.list_area=ttk.Frame(parent); app.list_area.pack(fill='both',expand=True)
    table=ttk.Frame(app.list_area); table.pack(fill='both',expand=True)
    columns=('code','name','plate','arrival','departure','price','status')
    app.tree=ttk.Treeview(table,columns=columns,show='headings',selectmode='browse',height=8,style='Booking.Treeview')
    for key,label,width in zip(columns,('Codice','Cliente','Veicolo / Targa','Arrivo','Partenza','Totale €','Stato'),(220,180,210,165,165,100,115)):
        app.tree.heading(key,text=label); app.tree.column(key,width=width,minwidth=85)
    vertical=ttk.Scrollbar(table,orient='vertical',command=app.tree.yview); vertical.pack(side='right',fill='y')
    horizontal=ttk.Scrollbar(table,orient='horizontal',command=app.tree.xview); horizontal.pack(side='bottom',fill='x')
    app.tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set); app.tree.pack(fill='both',expand=True)
    app.tree.tag_configure('changed',background='#c7eddb',foreground='#123c27')
    for status,color in STATUS_COLORS.items(): app.tree.tag_configure(status,foreground=color)
    app.tree.bind('<<TreeviewSelect>>',app._on_tree_select); app.tree.bind('<Double-1>',app._double_click)
    app.hourly=HourlyParking(app.content,app)
    app.customers=CustomerSection(app.content,app)
    app.conventions=ConventionParking(app.content,app,directory=app.hourly.store.path.parent)
    root.bind('<F1>',lambda event:plain_function_key(event,app._open_scan))
    root.bind('<F9>',lambda event:plain_function_key(event,app.conventions.new_entry))
    for key,category in [(r['key'],r['id']) for r in operating.active_rates() if r['key']]:
        root.bind('<'+key+'>',lambda event,c=category:plain_function_key(event,lambda:app.hourly.new_entry(c)))
    app._show_detail('Seleziona una prenotazione · F1 per scansionare un codice.')
