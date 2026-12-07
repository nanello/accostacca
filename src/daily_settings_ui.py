# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Admin daily-price editor; displayed only when local bookings are enabled."""
import tkinter as tk
from tkinter import ttk
from decimal import Decimal,InvalidOperation
from copy import deepcopy
import uuid

def cents(text):
    try:
        value=Decimal(text.replace(',','.'))
        if not value.is_finite() or value<0 or value!=value.quantize(Decimal('.01')):raise ValueError()
        return int(value*100)
    except (InvalidOperation,ValueError):raise ValueError('Inserisci un importo valido con al massimo due decimali.') from None

class DailySettings(ttk.Frame):
    def __init__(self,parent,data):
        super().__init__(parent,padding=12);self.data=deepcopy(data['daily_rates'])
        rules=ttk.Frame(self);rules.pack(side='top',fill='x')
        ttk.Label(rules,text='Prezzo ogni 24 ore; prima giornata sempre dovuta.\nLe prenotazioni esistenti conservano la propria tariffa. Nessuna regola del sito viene applicata.',wraplength=800).pack(anchor='w',pady=6)
        self.fields={}
        for key,title in [('daily_grace_minutes','Tolleranza dopo le 24 ore (minuti, 0–180)'),('daily_extra_cents','Eccedenza € per ora o frazione dopo la tolleranza'),('daily_extra_cap_cents','Massimo supplemento € nel periodo residuo inferiore a 24 ore')]:
            row=ttk.Frame(rules);row.pack(fill='x',pady=3)
            ttk.Label(row,text=title).pack(side='left')
            var=tk.StringVar(value=str(data[key]) if key.endswith('minutes') else f'{data[key]/100:.2f}');self.fields[key]=var
            ttk.Entry(row,textvariable=var,width=9,font=('Segoe UI',14)).pack(side='right')
        controls=ttk.Frame(self);controls.pack(side='bottom',fill='x',pady=8)
        for i,(text,callback) in enumerate([('Nuova tariffa',self.new),('Modifica',self.edit),('Attiva / disattiva',self.toggle),('Sposta su',lambda:self.move(-1)),('Sposta giù',lambda:self.move(1))]):
            ttk.Button(controls,text=text,command=callback,style='Operating.TButton').grid(row=i//3,column=i%3,sticky='ew',padx=4,pady=4)
        for i in range(3):controls.columnconfigure(i,weight=1,uniform='daily')
        table=ttk.Frame(self);table.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(table,columns=('name','price','enabled'),show='headings',height=5)
        for key,title in [('name','Categoria'),('price','Prezzo / 24 ore'),('enabled','Attiva')]:self.tree.heading(key,text=title)
        bar=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview);bar.pack(side='right',fill='y');self.tree.configure(yscrollcommand=bar.set);self.tree.pack(fill='both',expand=True)
        self.tree.bind('<Double-1>',lambda e:self.edit());self.redraw()
    def redraw(self,selected=None):
        current=selected or next(iter(self.tree.selection()),None);self.tree.delete(*self.tree.get_children())
        for item in self.data:self.tree.insert('','end',iid=item['id'],values=(item['name'],f"€ {item['cents']/100:.2f}",'Sì' if item['enabled'] else 'No'))
        if current and self.tree.exists(current):self.tree.selection_set(current);self.tree.see(current)
    def selected(self):return next((r for r in self.data if r['id'] in self.tree.selection()),None)
    def toggle(self):
        item=self.selected()
        if item:item['enabled']=not item['enabled'];self.redraw()
    def move(self,offset):
        item=self.selected()
        if item is None:return
        index=self.data.index(item);target=index+offset
        if 0<=target<len(self.data):self.data[index],self.data[target]=self.data[target],self.data[index];self.redraw()
    def new(self):self.editor(None)
    def edit(self):
        item=self.selected()
        if item:self.editor(item)
    def editor(self,current):
        item=deepcopy(current) if current else dict(id='daily-'+uuid.uuid4().hex,name='',cents=2500,enabled=True)
        window=tk.Toplevel(self);window.title('Tariffa giornaliera');window.transient(self.winfo_toplevel())
        body=ttk.Frame(window,padding=20);body.pack(fill='both',expand=True)
        name=tk.StringVar(value=item['name']);amount=tk.StringVar(value=f"{item['cents']/100:.2f}");error=tk.StringVar()
        for title,var in [('Nome categoria',name),('Prezzo € ogni 24 ore',amount)]:
            ttk.Label(body,text=title).pack(anchor='w');ttk.Entry(body,textvariable=var,font=('Segoe UI',18),width=30).pack(fill='x',pady=8)
        ttk.Label(body,textvariable=error,foreground='red',wraplength=450).pack(fill='x')
        def close():window.destroy();self.winfo_toplevel().grab_set()
        def save():
            try:
                value=cents(amount.get());label=name.get().strip()
                if not 1<=value<=99999999 or not 1<=len(label)<=60 or label.casefold()=='personalizzato':raise ValueError('Inserisci nome e prezzo giornaliero maggiori di zero.')
                if any(r['id']!=item['id'] and r['name'].casefold()==label.casefold() for r in self.data):raise ValueError('Nome già utilizzato.')
                item.update(name=label,cents=value)
                if current:self.data=[item if r['id']==item['id'] else r for r in self.data]
                else:self.data.append(item)
                self.redraw(item['id']);close()
            except ValueError as exc:error.set(str(exc))
        ttk.Button(body,text='Salva tariffa',command=save).pack(fill='x',pady=8)
        ttk.Button(body,text='Annulla',command=close).pack(fill='x');window.protocol('WM_DELETE_WINDOW',close);window.grab_set()
    def collect(self):
        result=dict(daily_rates=deepcopy(self.data))
        for key,var in self.fields.items():result[key]=int(var.get()) if key.endswith('minutes') else cents(var.get())
        return result
