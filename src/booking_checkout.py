# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Preview/choose/commit checkout. No paid transition until the operator confirms the final quote."""
from datetime import datetime
from decimal import Decimal
import tkinter as tk
from tkinter import ttk

class Checkout:
    def __init__(self,app,booking,success,failure,done):
        self.app=app;self.booking=booking;self.success=success;self.failure=failure;self.done=done;self.dialog=None;self.quote=None;self.pending=False;self.request=0
    def start(self):
        self.app.api.checkout_preview(self.booking['id'],callback=self.initial,error_callback=self.failure)
    def initial(self,quote):
        if quote.get('planned_price') is not None and Decimal(quote['planned_price'])==Decimal(quote['price']):self.commit(quote);return
        self.open(quote)
    def commit(self,quote):
        if self.pending:return
        self.pending=True
        if self.dialog:
            for button in self.buttons:button.configure(state='disabled')
        def success(booking):self.close();self.success(booking)
        def failure(message):
            self.pending=False
            self.close()
            # A timeout may happen after the server committed. Require a fresh lookup,
            # rather than leaving a dialog that could misleadingly say 'still in stay'.
            self.failure(message)
        self.app.api.checkout(self.booking['id'],quote,callback=success,error_callback=failure)
    def close(self):
        if self.dialog:
            self.app._editor=None;self.dialog.destroy();self.dialog=None
    def cancel(self):
        if self.pending:return
        self.close();self.done();self.app.notify('Chiusura annullata: prenotazione ancora in sosta.')
    def open(self,quote):
        self.quote=quote;window=tk.Toplevel(self.app.root);self.dialog=window;self.app._editor=window
        window.title('Conferma totale · Uscita prenotazione');window.transient(self.app.root)
        window.geometry(f'790x{min(850,window.winfo_screenheight()-90)}');window.minsize(700,500)
        footer=ttk.Frame(window,padding=14);footer.pack(side='bottom',fill='x')
        canvas=tk.Canvas(window,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(window,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y');canvas.configure(yscrollcommand=scroll.set)
        body=ttk.Frame(canvas,padding=24);body_window=canvas.create_window(0,0,anchor='nw',window=body)
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(body_window,width=e.width))
        b=quote['booking']
        def stamp(d,t):return datetime.fromisoformat(d+'T'+t).strftime('%d/%m/%Y %H:%M')
        ttk.Label(body,text='Il totale è diverso da quello previsto',font=('Segoe UI',20,'bold'),wraplength=730).pack(anchor='w',pady=8)
        text=f"{b['name']} · {b['code']}\nArrivo effettivo: {stamp(b['date_in'],b['time_in'])}\nFine prevista: {stamp(b['date_out'],b['time_out'])}\nTotale previsto aggiornato: "+('€ '+quote['planned_price'] if quote['planned_price'] is not None else 'Periodo da verificare')
        ttk.Label(body,text=text,font=('Segoe UI',15),wraplength=730).pack(anchor='w',pady=12)
        self.summary=tk.StringVar();ttk.Label(body,textvariable=self.summary,font=('Segoe UI',19,'bold')).pack(anchor='w',pady=8)
        self.error=tk.StringVar();ttk.Label(body,textvariable=self.error,foreground='#a32020',wraplength=730).pack(fill='x')
        self.correction=ttk.Frame(body)
        self.day=tk.StringVar(value=datetime.fromisoformat(quote['effective_at']).strftime('%d/%m/%Y'));self.clock=tk.StringVar(value=quote['effective_at'][11:16])
        ttk.Label(self.correction,text='Data effettiva di uscita/pagamento (GG/MM/AAAA)').pack(anchor='w')
        ttk.Entry(self.correction,textvariable=self.day,font=('Segoe UI',18)).pack(fill='x',pady=4)
        ttk.Label(self.correction,text='Ora effettiva (HH:MM)').pack(anchor='w')
        from time_entry import TimeEntry
        TimeEntry(self.correction,textvariable=self.clock,font=('Segoe UI',18)).pack(fill='x',pady=4)
        ttk.Button(self.correction,text='Ricalcola totale',command=self.recalculate).pack(fill='x',pady=8)
        self.day.trace_add('write',lambda *a:self.invalidate());self.clock.trace_add('write',lambda *a:self.invalidate())
        self.buttons=[]
        for text,command in [('1 · Il totale è corretto',self.accept),('2 · Modifica data e orario di pagamento',lambda:self.correction.pack(fill='x',pady=8)),('Annulla',self.cancel)]:
            button=ttk.Button(footer,text=text,command=command);button.pack(fill='x',pady=5);self.buttons.append(button)
        from scroll_support import enable_wheel
        enable_wheel(canvas,body)
        self.show_quote(quote);window.protocol('WM_DELETE_WINDOW',self.cancel);window.bind('<Escape>',lambda e:self.cancel());window.grab_set()
    def show_quote(self,quote):
        self.quote=quote;dt=datetime.fromisoformat(quote['effective_at']).strftime('%d/%m/%Y %H:%M')
        self.summary.set('Uscita/pagamento: '+dt+' · € '+quote['price']);self.error.set('')
    def invalidate(self):
        self.quote=None;self.request+=1;self.error.set('Data/ora modificate: premi Ricalcola totale prima di confermare.')
    def recalculate(self):
        if self.pending:return
        try:value=datetime.strptime(self.day.get().strip()+' '+self.clock.get().strip(),'%d/%m/%Y %H:%M').isoformat(timespec='minutes')
        except ValueError:self.error.set('Inserisci data GG/MM/AAAA e ora HH:MM valide.');return
        self.request+=1;seq=self.request;self.quote=None
        def success(quote):
            if self.dialog and self.dialog.winfo_exists() and seq==self.request:self.show_quote(quote)
        def failure(error):
            if self.dialog and seq==self.request:self.error.set(str(error))
        self.app.api.checkout_preview(self.booking['id'],effective_at=value,callback=success,error_callback=failure)
    def accept(self):
        if not self.quote:self.error.set('Ricalcola il totale prima di confermare.');return
        self.commit(self.quote)
