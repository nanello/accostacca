# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Read-only monthly overview, independent of the main list's filters."""
import calendar
from datetime import date,datetime
import tkinter as tk
from tkinter import ttk

MONTHS=('Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno','Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre')
STATES={'confermata':('Prenotate','#174e78'),'checkin':('In sosta','#17603b'),'pagato':('Pagate','#a32626'),'cancellata':('Cancellate','#666666')}

class FilterEntry(ttk.Entry):
    def __init__(self,parent,variable):
        super().__init__(parent,textvariable=variable,width=23,font=('Segoe UI',13),style='BookingFilter.TEntry')
        ttk.Style(self).configure('BookingFilter.TEntry',padding=(6,4))
        self.hint=tk.Label(self,text='Nome, targa, codice',fg='#647080',bg='white',font=('Segoe UI',13),cursor='xterm',borderwidth=0,highlightthickness=0,padx=0,pady=0,anchor='w')
        def update(*args):
            if not variable.get() and self.focus_get()!=self: self.hint.place(x=8,y=4,relwidth=1,width=-16,relheight=1,height=-8)
            else: self.hint.place_forget()
        self.hint.bind('<Button-1>',lambda e:self.focus_set())
        self.bind('<FocusIn>',update); self.bind('<FocusOut>',update)
        trace=variable.trace_add('write',update)
        self.bind('<Destroy>',lambda e:variable.trace_remove('write',trace) if e.widget==self else None)
        update()

def bookings_on(rows,day):
    result=[]
    for booking in rows:
        try:
            start=date.fromisoformat(str(booking.get('date_in','')))
            end=date.fromisoformat(str(booking.get('date_out','')))
        except ValueError: continue
        if start<=day<=end: result.append(booking)
    order={'checkin':0,'confermata':1,'pagato':2,'cancellata':3}
    return sorted(result,key=lambda b:(order.get(b.get('status'),4),str(b.get('time_in') or ''),str(b.get('name') or '')))

class BookingCalendar(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app.root); self.app=app; self.closed=False; self.loading=False; self.timer=None
        self.rows=list(app.all_bookings); self.day=date.today(); self.month=self.day.replace(day=1); self.focus_id=None
        self.title('Calendario Prenotazioni'); self.transient(app.root)
        width=min(1600,self.winfo_screenwidth()-40); height=min(1000,self.winfo_screenheight()-80)
        self.geometry(f'{width}x{height}'); self.minsize(min(1050,width),min(700,height))
        header=ttk.Frame(self,padding=12); header.pack(fill='x')
        ttk.Button(header,text='‹ Mese precedente',command=lambda:self.move(-1)).pack(side='left')
        self.heading=tk.StringVar(); ttk.Label(header,textvariable=self.heading,font=('Segoe UI',23,'bold')).pack(side='left',padx=20)
        ttk.Button(header,text='Mese successivo ›',command=lambda:self.move(1)).pack(side='left')
        ttk.Button(header,text='Oggi',command=self.today).pack(side='right',padx=4)
        self.refresh_button=ttk.Button(header,text='Aggiorna',command=self.refresh); self.refresh_button.pack(side='right',padx=4)
        self.all_button=ttk.Button(header,text='Mostra tutte',command=self.show_all,state='disabled'); self.all_button.pack(side='right',padx=4)
        legend=ttk.Frame(self,padding=(12,0,12,8)); legend.pack(fill='x')
        for label,color in STATES.values(): ttk.Label(legend,text='● '+label,foreground=color,font=('Segoe UI',14,'bold')).pack(side='left',padx=10)
        self.info=tk.StringVar(value='Tutte le prenotazioni, incluse quelle archiviate sul PC. Seleziona un giorno per i dettagli.')
        ttk.Label(self,textvariable=self.info,wraplength=1300,padding=(14,3)).pack(fill='x')
        panes=ttk.Panedwindow(self,orient='horizontal'); panes.pack(fill='both',expand=True,padx=12,pady=8)
        self.grid_area=ttk.Frame(panes); panes.add(self.grid_area,weight=3)
        side=ttk.Frame(panes,padding=(12,0)); panes.add(side,weight=2)
        self.day_title=tk.StringVar(); ttk.Label(side,textvariable=self.day_title,font=('Segoe UI',19,'bold'),wraplength=550).pack(anchor='w',pady=8)
        self.day_summary=tk.StringVar(); ttk.Label(side,textvariable=self.day_summary,wraplength=550).pack(anchor='w',pady=4)
        table=ttk.Frame(side); table.pack(fill='both',expand=True,pady=8)
        columns=('status','plate','name','total')
        self.tree=ttk.Treeview(table,columns=columns,show='headings',selectmode='browse')
        for key,label,width in zip(columns,('Stato','Targa','Cliente','Totale €'),(115,115,200,100)):
            self.tree.heading(key,text=label); self.tree.column(key,width=width,minwidth=90)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview); scroll.pack(side='right',fill='y')
        horizontal=ttk.Scrollbar(table,orient='horizontal',command=self.tree.xview); horizontal.pack(side='bottom',fill='x')
        self.tree.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set); self.tree.pack(fill='both',expand=True)
        for status,(_,color) in STATES.items(): self.tree.tag_configure(status,foreground=color)
        self.detail=tk.Text(side,height=8,font=('Segoe UI',13),wrap='word',state='disabled',relief='flat',padx=8,pady=8); self.detail.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>',self.show_booking)
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda e:self.close())
        self.render(); self.refresh(); self.timer=self.after(30000,self.tick)

    def close(self):
        self.closed=True
        if self.timer: self.after_cancel(self.timer)
        self.destroy()

    def tick(self):
        self.refresh(); self.timer=self.after(30000,self.tick)

    def refresh(self):
        if self.loading or self.closed: return
        self.loading=True; self.refresh_button.configure(state='disabled')
        revision=self.app._revision
        def success(rows):
            if self.closed: return
            self.loading=False; self.refresh_button.configure(state='normal')
            if revision!=self.app._revision: self.refresh(); return
            if not isinstance(rows,list): failure('Risposta del calendario non valida.'); return
            self.rows=[b for b in rows if isinstance(b,dict) and b.get('id')]
            self.info.set('Aggiornato alle '+datetime.now().strftime('%H:%M')+' · Tutte le prenotazioni, incluse le archiviate. Ogni sosta appare dal giorno di arrivo a quello di uscita incluso.')
            self.render()
        def failure(message):
            if self.closed: return
            self.loading=False; self.refresh_button.configure(state='normal'); self.info.set('Aggiornamento non riuscito: '+str(message)+' · I dati mostrati possono non essere aggiornati.')
        self.app.api.get_all(callback=success,error_callback=failure)

    def move(self,offset):
        absolute=self.month.year*12+self.month.month-1+offset; year,month=divmod(absolute,12)
        if not 1900<=year<=9998: return
        self.month=date(year,month+1,1); self.day=self.month; self.render()

    def today(self): self.day=date.today(); self.month=self.day.replace(day=1); self.render()

    def focused_booking(self):
        return next((b for b in self.rows if str(b['id'])==self.focus_id),None)

    def show_all(self):
        self.focus_id=None
        self.tree.selection_remove(*self.tree.selection())
        self.render()

    def render(self):
        focused=self.focused_booking()
        if not focused: self.focus_id=None
        self.all_button.configure(state='normal' if focused else 'disabled')
        calendar_rows=[focused] if focused else self.rows
        self.heading.set(f'{MONTHS[self.month.month-1]} {self.month.year}')
        for widget in self.grid_area.winfo_children(): widget.destroy()
        for column,name in enumerate(('Lun','Mar','Mer','Gio','Ven','Sab','Dom')):
            self.grid_area.columnconfigure(column,weight=1,uniform='days')
            ttk.Label(self.grid_area,text=name,anchor='center',font=('Segoe UI',14,'bold')).grid(row=0,column=column,sticky='ew',pady=4)
        weeks=calendar.Calendar(firstweekday=0).monthdatescalendar(self.month.year,self.month.month)
        for row in range(1,7): self.grid_area.rowconfigure(row,weight=1 if row<=len(weeks) else 0,uniform='weeks' if row<=len(weeks) else '')
        self.cells={}; self.day_colors={}
        for row,week in enumerate(weeks,1):
            for column,day in enumerate(week):
                selected=day==self.day; outside=day.month!=self.month.month
                background='#dbeaf5' if selected else '#f0f2f4' if outside else 'white'
                rows=bookings_on(calendar_rows,day)
                if focused: background=STATES.get(focused.get('status'),('', '#666666'))[1] if rows else '#f0f2f4' if outside else 'white'
                self.day_colors[day]=background
                cell=tk.Frame(self.grid_area,bg=background,highlightthickness=2,highlightbackground='#214A62' if selected else '#d6dfe5',cursor='hand2')
                cell.grid(row=row,column=column,sticky='nsew',padx=2,pady=2)
                tk.Label(cell,text=str(day.day)+(' ●' if day==date.today() else ''),font=('Segoe UI',14,'bold'),bg=background,fg='white' if focused and rows else '#78818a' if outside else '#152b3b',anchor='w').pack(fill='x',padx=6,pady=(3,0))
                counts={status:sum(b.get('status')==status for b in rows) for status in STATES}
                self.cells[day]=counts
                for status,(label,color) in STATES.items():
                    if counts[status]: tk.Label(cell,text=f'{counts[status]} {label.lower()}',font=('Segoe UI',11,'bold'),bg=background,fg='white' if focused else color,anchor='w').pack(fill='x',padx=6)
                for widget in (cell,*cell.winfo_children()): widget.bind('<Button-1>',lambda e,value=day:self.select_day(value))
        self.render_day()

    def select_day(self,day): self.day=day; self.month=day.replace(day=1); self.render()

    def render_day(self):
        self.day_title.set(self.day.strftime('%d/%m/%Y'))
        focused=self.focused_booking()
        rows=[focused] if focused else bookings_on(self.rows,self.day); self.day_rows={str(b['id']):b for b in rows}
        self.day_summary.set('Solo '+focused['code']+' · Mostra tutte ripristina il calendario completo.' if focused else f'{len(rows)} prenotazioni · Seleziona una riga per evidenziare solo la sua sosta.')
        selected=self.tree.selection(); self.tree.delete(*self.tree.get_children())
        for booking in rows:
            status=booking.get('status',''); label={'confermata':'Prenotata','checkin':'In sosta','pagato':'Pagata','cancellata':'Cancellata'}.get(status,status)
            self.tree.insert('','end',iid=str(booking['id']),values=(label,str(booking.get('plate','') or '').upper(),booking.get('name',''),f"{float(booking.get('price') or 0):.2f}"),tags=(status,))
        if focused: self.tree.selection_set(str(focused['id']))
        elif selected and self.tree.exists(selected[0]): self.tree.selection_set(selected[0])
        self.show_booking()

    def show_booking(self,event=None):
        selected=self.tree.selection(); booking=self.day_rows.get(selected[0]) if selected else None
        if booking and str(booking['id'])!=self.focus_id:
            self.focus_id=str(booking['id']); self.render(); return
        text='Seleziona una prenotazione. Questa finestra consulta i dati senza modificare stati o pagamenti.'
        if booking:
            text=f"{booking['code']}\n{booking.get('name','')} · {str(booking.get('plate','') or '').upper()} · {str(booking.get('model','') or '').upper()}\nArrivo: {self.app._fmt_datetime(booking.get('date_in'),booking.get('time_in'))}\nUscita: {self.app._fmt_datetime(booking.get('date_out'),booking.get('time_out'))}\nTotale: € {float(booking.get('price') or 0):.2f}\n{booking.get('note') or ''}"
        self.detail.configure(state='normal'); self.detail.delete('1.0','end'); self.detail.insert('1.0',text); self.detail.configure(state='disabled')
