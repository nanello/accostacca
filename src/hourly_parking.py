# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Keyboard-first local parking section; never calls the booking API."""
import tkinter as tk
from tkinter import ttk,messagebox
from datetime import datetime
import time
import sqlite3
from hourly_store import HourlyStore,CATEGORIES,charge,total,plate_value
import operating_settings as settings
from api import extract_code
from input_helpers import UppercaseEntry

class HourlyParking(ttk.Frame):
    def __init__(self,parent,app,directory=None):
        super().__init__(parent,padding=12)
        self.app=app; self.store=HourlyStore(directory); self.selected=None; self._plate_dialog=None
        self._last_scan=(None,0)
        ttk.Label(self,text='Parcheggio orario',font=('Segoe UI',19,'bold')).pack(anchor='w',pady=(0,10))
        quick=ttk.Frame(self); quick.pack(fill='x'); self.quick_buttons=[]
        for i,(category,(name,cents,key)) in enumerate((r['id'],(r['name'],r['cents'],r['key'])) for r in settings.active_rates(self.store.path.parent)):
            quick.columnconfigure(i%5,weight=1,uniform='hourly_categories')
            tariff='Importo fisso' if settings.rate(category,self.store.path.parent)['kind']=='fixed' else f'€ {cents/100:.2f} / ora o frazione'
            button=ttk.Button(quick,text=f'{key}\n{name}\n{tariff}',command=lambda c=category:self.new_entry(c),style='HourlyQuick.TButton',width=1)
            button.grid(row=i//5,column=i%5,sticky='ew',padx=4,pady=6); self.quick_buttons.append(button)
        actions=ttk.Frame(self); actions.pack(side='bottom',fill='x',pady=(12,0))
        self.close_button=ttk.Button(actions,text='Registra uscita e pagamento',command=self.close_selected)
        self.close_button.pack(side='left',padx=5)
        self.reprint_button=ttk.Button(actions,text='Ristampa ticket',command=self.reprint); self.reprint_button.pack(side='left',padx=5)
        self.delete_button=ttk.Button(actions,text='Elimina parcheggio',command=self.delete_selected); self.delete_button.pack(side='right',padx=5)
        self.summary=tk.StringVar(value='F4–F8: nuovo ingresso · Scansiona il ticket d’uscita')
        ttk.Label(self,textvariable=self.summary,font=('Segoe UI',16,'bold')).pack(side='bottom',anchor='w',pady=10)
        toolbar=ttk.Frame(getattr(app,'status_bar',self),padding=(4,3)); self.filters=toolbar
        if toolbar.master==self: toolbar.pack(fill='x',pady=8)
        self.view=tk.StringVar(value='active')
        self.view_menu=ttk.Combobox(toolbar,values=('In sosta','Uscite registrate'),state='readonly',width=19,font=('Segoe UI',13),style='Filter.TCombobox')
        self.view_menu.current(0); self.view_menu.pack(side='left',padx=4)
        self.view_menu.bind('<<ComboboxSelected>>',self.select_view)
        self.query=tk.StringVar(); self.query.trace_add('write',lambda *a:self.refresh())
        self.scan_frame=ttk.Frame(self,padding=(4,8))
        ttk.Label(self.scan_frame,text='Scansiona o inserisci il codice',font=('Segoe UI',14,'bold')).pack(side='left',padx=6)
        self.scan_entry=ttk.Entry(self.scan_frame,font=('Consolas',20))
        self.scan_entry.pack(side='left',fill='x',expand=True,ipady=8)
        self.scan_entry.bind('<Return>',self.scan)
        self.scan_entry.bind('<Escape>',lambda e:self.scan_entry.delete(0,'end'))
        ttk.Button(self.scan_frame,text='Cerca',command=lambda:self.scan(advance=False)).pack(side='left',padx=6)
        self.scan_frame.pack(fill='x',pady=6)
        table=ttk.Frame(self); table.pack(fill='both',expand=True); self.table_frame=table
        columns=('plate','category','start','duration','total','code')
        self.tree=ttk.Treeview(table,columns=columns,show='headings',selectmode='browse')
        for key,label,width in zip(columns,('Targa','Veicolo','Ingresso','Tempo di sosta','Totale €','Ticket'),(140,160,180,160,120,250)):
            self.tree.heading(key,text=label); self.tree.column(key,width=width,minwidth=90)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview); scroll.pack(side='right',fill='y')
        horizontal=ttk.Scrollbar(table,orient='horizontal',command=self.tree.xview); horizontal.pack(side='bottom',fill='x')
        self.tree.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set); self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.choose); self.refresh(); self.after(1000,self.tick)

    def show_error(self,message): self.app.notify(str(message),False)

    def new_entry(self,category):
        if self.app._editor or self.app._scan_busy: return
        if self._plate_dialog and self._plate_dialog.winfo_exists(): self._plate_dialog.lift(); return
        self.app._show_section('hourly')
        tariff_config=settings.rate(category,self.store.path.parent)
        if not tariff_config or not tariff_config['enabled']:return
        name,cents,key=tariff_config['name'],tariff_config['cents'],tariff_config['key']
        dialog=tk.Toplevel(self); self._plate_dialog=dialog; self.app._editor=dialog
        dialog.title(f'Ingresso · {name}'); dialog.transient(self.app.root)
        x=max(0,self.app.root.winfo_rootx()+(self.app.root.winfo_width()-660)//2)
        y=max(0,self.app.root.winfo_rooty()+(self.app.root.winfo_height()-340)//2)
        custom=settings.rate(category,self.store.path.parent)['kind']=='fixed'
        dialog.geometry(f'660x340+{x}+{y}'); dialog.resizable(False,False)
        tariff='Importo fisso' if custom else f'€ {cents/100:.2f} / ora o frazione'
        ttk.Label(dialog,text=f'{key} · {name} · {tariff}',font=('Segoe UI',20,'bold')).pack(padx=24,pady=22)
        ttk.Label(dialog,text='Targa (facoltativa · se vuota, numero automatico)',font=('Segoe UI',16)).pack(anchor='w',padx=28)
        plate=UppercaseEntry(dialog,font=('Consolas',26)); plate.pack(fill='x',padx=28,pady=12,ipady=10)
        error=tk.StringVar(); ttk.Label(dialog,textvariable=error,foreground='#a32020').pack(padx=28,anchor='w')
        buttons=ttk.Frame(dialog); buttons.pack(side='bottom',fill='x',padx=24,pady=18)
        def cancel():
            self.app._editor=None; self._plate_dialog=None; dialog.destroy()
        def save(event=None):
            if custom:
                try: selected_plate=plate_value(plate.get()) if plate.get().strip() else ''
                except ValueError as exc: error.set(str(exc)); return
                cancel(); self._fixed_price_entry(selected_plate,category); return
            try: row=self.store.enter(plate.get(),category)
            except (ValueError,sqlite3.Error,OSError) as exc: error.set(str(exc)); return
            cancel(); self.view.set('active'); self.query.set(''); self.selected=row
            self.refresh(); self.app._print_booking(self.store.receipt_data(row)); self.app.notify('Ingresso orario registrato: '+row['plate'])
        ttk.Button(buttons,text='Annulla',command=cancel).pack(side='left')
        ttk.Button(buttons,text='Conferma targa' if custom else 'Registra ingresso e stampa',command=save).pack(side='right')
        plate.bind('<Return>',save)
        dialog.bind('<Escape>',lambda e:cancel()); dialog.protocol('WM_DELETE_WINDOW',cancel)
        dialog.grab_set(); dialog.after(80,plate.focus_set)

    def _fixed_price_entry(self,plate,category='personalizzato'):
        dialog=tk.Toplevel(self); self._plate_dialog=dialog; self.app._editor=dialog
        dialog.title(settings.rate(category,self.store.path.parent)['name']+' · prezzo'); dialog.transient(self.app.root)
        x=max(0,self.app.root.winfo_rootx()+(self.app.root.winfo_width()-660)//2)
        y=max(0,self.app.root.winfo_rooty()+(self.app.root.winfo_height()-340)//2)
        dialog.geometry(f'660x340+{x}+{y}'); dialog.resizable(False,False)
        ttk.Label(dialog,text=settings.rate(category,self.store.path.parent)['name']+' · '+plate,font=('Segoe UI',20,'bold')).pack(padx=24,pady=22)
        ttk.Label(dialog,text='Importo fisso totale €',font=('Segoe UI',16)).pack(anchor='w',padx=28)
        price=ttk.Entry(dialog,font=('Consolas',26)); price.pack(fill='x',padx=28,pady=12,ipady=10)
        proposed=settings.rate(category,self.store.path.parent)['cents']
        if proposed:price.insert(0,f'{proposed/100:.2f}')
        error=tk.StringVar(); ttk.Label(dialog,textvariable=error,foreground='#a32020').pack(padx=28,anchor='w')
        buttons=ttk.Frame(dialog); buttons.pack(side='bottom',fill='x',padx=24,pady=18)
        def cancel():
            self.app._editor=None; self._plate_dialog=None; dialog.destroy()
        def save(event=None):
            try: row=self.store.enter(plate,category,fixed_amount=price.get())
            except (ValueError,sqlite3.Error,OSError) as exc: error.set(str(exc)); return
            cancel(); self.view.set('active'); self.query.set(''); self.selected=row
            self.refresh(); self.app._print_booking(self.store.receipt_data(row)); self.app.notify('Ingresso orario registrato: '+row['plate'])
        ttk.Button(buttons,text='Annulla',command=cancel).pack(side='left')
        ttk.Button(buttons,text='Conferma prezzo e stampa',command=save).pack(side='right')
        price.bind('<Return>',save); dialog.bind('<Escape>',lambda e:cancel()); dialog.protocol('WM_DELETE_WINDOW',cancel)
        dialog.grab_set(); dialog.after(80,price.focus_set)

    def open_scan(self):
        if self.app._editor: return
        self.scan_frame.pack(fill='x',before=self.table_frame,pady=6)
        self.scan_entry.focus_set(); self.scan_entry.selection_range(0,'end')

    def scan(self,event=None,advance=True,code=None):
        if self.app._editor or self.app._scan_busy: return
        code=code or extract_code(self.scan_entry.get()); self.scan_entry.delete(0,'end')
        if not code: return
        if code.startswith('CV-'):
            if self.app._show_section('conventions'): self.app.conventions.scan(code=code,advance=advance)
            return
        if code.isascii() and code.isdigit() and len(code)>=5:
            if self.app._show_section('customers'): self.app.customers.open_code(code)
            return
        if code.startswith('GP-'):
            if self.app._show_section('bookings') is False: return
            self.app.scan_entry.delete(0,'end')
            self.app.scan_entry.insert(0,code)
            self.app._on_scan(advance=advance)
            return
        if not code.startswith('OR-'):
            self.show_error('Questo non è un ticket orario OR. Per le prenotazioni scegli la sezione Prenotazioni.'); return
        if advance and code==self._last_scan[0] and time.monotonic()-self._last_scan[1]<5:
            self.show_error('Lettura ripetuta ignorata.'); return
        row=self.store.get(code)
        if not row: self.show_error('Ticket orario non trovato su questo PC.'); return
        self.view.set('paid' if row['ended_at'] is not None and not advance else 'active'); self.query.set(''); self.selected=row
        if advance and row['ended_at'] is None: self.finish(row)
        else:
            self.refresh()
            if advance: self.app.notify('Uscita già registrata: nessun nuovo pagamento o stampa.')
        self.scan_entry.focus_set()

    def finish(self,row):
        try: updated,changed=self.store.close(row['code'])
        except (ValueError,sqlite3.Error,OSError) as exc: self.show_error(exc); return
        self._last_scan=(row['code'],time.monotonic()); self.selected=updated
        self.view.set('active'); self.query.set(''); self.refresh()
        if changed:
            getattr(self.app,'_handle_exit',self.app._print_booking)(self.store.receipt_data(updated))
            self.app.notify(f"Uscita registrata: {updated['plate']} · € {updated['amount_cents']/100:.2f}")

    def close_selected(self):
        row=self.selected
        if not row or row['ended_at'] is not None: return
        try: _,cents=total(row,int(time.time()))
        except ValueError as exc: self.show_error(exc); return
        if messagebox.askyesno('Conferma uscita',f"Chiudere la sosta di {row['plate']}?\nTotale attuale: € {cents/100:.2f}"):
            self.finish(row)

    def reprint(self):
        if getattr(self.app,'_printing',False): self.show_error('Invio alla stampante in corso. Attendi prima di ristampare.'); return
        if self.selected: self.app._print_booking(self.store.receipt_data(self.selected))

    def change_view(self): self.selected=None; self.refresh()

    def select_view(self,event=None):
        self.view.set('paid' if self.view_menu.current()==1 else 'active'); self.change_view()

    def delete_selected(self):
        if not self.selected: return
        if getattr(self.app,'_printing',False): self.show_error('Attendi la fine dell’invio alla stampante prima di eliminare.'); return
        row=dict(self.selected)
        if not messagebox.askyesno('Elimina parcheggio orario',f"Eliminare il parcheggio di {row['plate']}?\nTicket: {row['code']}\nUna copia recuperabile sarà conservata sul PC. Le prenotazioni del sito non vengono modificate."):
            return
        try: self.store.delete(row['code'])
        except (ValueError,sqlite3.Error,OSError) as exc: self.show_error(exc); return
        self.selected=None; self.refresh(); self.app.notify('Parcheggio orario eliminato; copia conservata sul PC.')

    def choose(self,event=None):
        if self._rendering: return
        selection=self.tree.selection()
        if selection: self.selected=self.store.get(selection[0]); self.update_summary()

    def update_summary(self):
        row=self.selected
        self.close_button.configure(state='normal' if row and row['ended_at'] is None else 'disabled')
        self.reprint_button.configure(state='normal' if row else 'disabled')
        self.delete_button.configure(state='normal' if row else 'disabled')
        if not row: self.summary.set('F4–F8: nuovo ingresso · Scansiona il ticket d’uscita'); return
        try: _,amount=total(row,int(time.time()))
        except ValueError as exc: self.summary.set(str(exc)); return
        self.summary.set(f"{row['plate']} · {(row.get('tariff_name') or CATEGORIES.get(row['category'],('Tariffa precedente',0,''))[0])} · {'Totale attuale' if row['ended_at'] is None else 'Pagato'} € {amount/100:.2f}")

    def refresh(self):
        if not hasattr(self,'tree'): return
        self.view_menu.current(1 if self.view.get()=='paid' else 0)
        self._rendering=True
        try:
            self.tree.delete(*self.tree.get_children()); query=self.query.get().strip().upper()
            for row in self.store.rows(self.view.get()=='paid'):
                if query and query not in row['plate'] and query not in row['code']: continue
                now=int(time.time()) if row['ended_at'] is None else row['ended_at']
                elapsed=max(0,int(now-row['started_at'])); hours,remainder=divmod(elapsed,3600)
                try: _,amount=total(row,now)
                except ValueError: amount=None
                self.tree.insert('','end',iid=row['code'],values=(row['plate'],(row.get('tariff_name') or CATEGORIES.get(row['category'],('Tariffa precedente',0,''))[0]),datetime.fromtimestamp(row['started_at']).strftime('%d/%m/%Y %H:%M:%S'),f'{hours}h {remainder//60:02d}m {remainder%60:02d}s',f'{amount/100:.2f}' if amount is not None else 'Ora PC errata',row['code']))
            if self.selected:
                if self.tree.exists(self.selected['code']): self.tree.selection_set(self.selected['code'])
                else: self.selected=None
        finally: self._rendering=False
        self.update_summary()

    def tick(self):
        try:
            if self.winfo_manager(): self.refresh()
        except (sqlite3.Error,OSError) as exc: self.show_error(exc)
        self.after(1000 if self.winfo_manager() else 3000,self.tick)
