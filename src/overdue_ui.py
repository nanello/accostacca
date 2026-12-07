# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Administrator-only overview of unpaid periods whose due date has passed."""
import tkinter as tk
from tkinter import ttk
from datetime import date
import sqlite3

MONTHS=('Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno','Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre')
def human(value): return date.fromisoformat(value).strftime('%d/%m/%Y')

class OverdueDialog(tk.Toplevel):
    def __init__(self,section):
        if not section.is_admin(): raise PermissionError('Scaduti è riservato all’amministratore.')
        super().__init__(section.app.root); self.section=section; section.app._editor=self
        self.title('Anagrafica · Scaduti'); self.transient(section.app.root)
        width=min(1250,self.winfo_screenwidth()-70); height=min(850,self.winfo_screenheight()-90)
        self.geometry(f'{width}x{height}'); self.minsize(min(width,900),min(height,600))
        heading=ttk.Frame(self,padding=16); heading.pack(fill='x')
        ttk.Label(heading,text='Scaduti · clienti e periodi non pagati',font=('Segoe UI',22,'bold')).pack(anchor='w')
        self.summary=tk.StringVar(); ttk.Label(heading,textvariable=self.summary,font=('Segoe UI',14)).pack(anchor='w',pady=6)
        tools=ttk.Frame(heading); tools.pack(fill='x')
        ttk.Label(tools,text='Cerca cliente:').pack(side='left')
        self.query=tk.StringVar(); ttk.Entry(tools,textvariable=self.query,font=('Segoe UI',17)).pack(side='left',fill='x',expand=True,padx=8,ipady=5)
        self.query.trace_add('write',lambda *args:self.render())
        ttk.Button(tools,text='Aggiorna',command=self.refresh).pack(side='right')
        buttons=ttk.Frame(self,padding=14); buttons.pack(side='bottom',fill='x')
        ttk.Button(buttons,text='Apri scadenziario cliente',command=self.open_customer).pack(side='left')
        ttk.Button(buttons,text='Chiudi',command=self.close).pack(side='right')
        self.details=tk.Text(self,height=5,font=('Segoe UI',14),state='disabled',wrap='word'); self.details.pack(side='bottom',fill='x',padx=16,pady=8)
        body=ttk.Frame(self,padding=(16,0)); body.pack(fill='both',expand=True)
        columns=('code','first_name','last_name','periods','due','mobile')
        self.tree=ttk.Treeview(body,columns=columns,show='headings',selectmode='browse')
        for key,title,size in zip(columns,('Codice','Nome','Cognome','Periodi scaduti','Prima scadenza','Cellulare'),(90,150,180,460,160,150)):
            self.tree.heading(key,text=title); self.tree.column(key,width=size,minwidth=80)
        vertical=ttk.Scrollbar(body,orient='vertical',command=self.tree.yview); vertical.pack(side='right',fill='y')
        horizontal=ttk.Scrollbar(body,orient='horizontal',command=self.tree.xview); horizontal.pack(side='bottom',fill='x')
        self.tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set); self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.choose); self.tree.bind('<Double-1>',lambda event:self.open_customer())
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda event:self.close()); self.grab_set(); self.refresh()

    def labels(self,row):
        if row['customer']['billing_mode']=='calendar':
            return [MONTHS[date.fromisoformat(period['start']).month-1]+' '+period['start'][:4] for period in row['periods']]
        from datetime import timedelta
        return [human(period['start'])+' → '+human((date.fromisoformat(period['end'])+timedelta(days=1)).isoformat()) for period in row['periods']]

    def refresh(self):
        if not self.section.is_admin(): return
        try: self.rows=self.section.store.overdue()
        except (ValueError,sqlite3.Error) as error:
            self.rows=[]; self.render(); self.summary.set('Impossibile caricare gli scaduti: '+str(error)); return
        self.render()

    def render(self):
        if not hasattr(self,'rows') or not self.section.is_admin(): return
        self.tree.delete(*self.tree.get_children()); query=self.query.get().strip().casefold(); count=0; periods=0
        for row in self.rows:
            customer=row['customer']
            if query and query not in ' '.join(str(customer.get(key) or '') for key in ('name','mobile','code')).casefold(): continue
            self.tree.insert('','end',iid=str(customer['id']),values=(customer['code'],customer['first_name'],customer['last_name'],', '.join(self.labels(row)),human(row['periods'][0]['start']),customer['mobile'] or '—'))
            count+=1; periods+=len(row['periods'])
        self.summary.set(f'{count} clienti · {periods} periodi non pagati con scadenza precedente a oggi. Inclusi gli eventuali arretrati dei clienti disattivati.')
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.configure(state='disabled')

    def selected(self):
        selection=self.tree.selection()
        return next((row for row in self.rows if selection and str(row['customer']['id'])==selection[0]),None)

    def choose(self,event=None):
        row=self.selected()
        if not row: return
        self.details.configure(state='normal'); self.details.delete('1.0','end')
        self.details.insert('1.0',row['customer']['name']+'\n'+', '.join(self.labels(row)))
        self.details.configure(state='disabled')

    def open_customer(self):
        if not self.section.is_admin(): return
        row=self.selected()
        if not row: return
        self.close(); self.section.open_code(row['customer']['code'])
        self.section.year.set(row['periods'][0]['start'][:4]); self.section.render_periods()

    def close(self): self.section.app._editor=None; self.destroy()
