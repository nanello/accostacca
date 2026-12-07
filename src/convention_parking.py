# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Convention list, entry print and silent checkout with a 90-minute flag."""
import tkinter as tk
from tkinter import ttk,messagebox
from datetime import datetime
import sqlite3,time
import operating_settings as settings
from convention_store import ConventionStore,elapsed,exceeded
from api import extract_code
from input_helpers import UppercaseEntry

def stamp(value): return datetime.fromtimestamp(value).strftime('%d/%m/%Y %H:%M:%S') if value is not None else '—'
def duration(row,now=None):
    seconds=int(elapsed(row,now)); hours,rest=divmod(seconds,3600)
    return f'{hours}h {rest//60:02d}m {rest%60:02d}s'

class ConventionParking(ttk.Frame):
    def __init__(self,parent,app,directory=None):
        super().__init__(parent,padding=12)
        self.app=app; self.store=ConventionStore(directory); self.selected=None; self._rendering=False
        heading=ttk.Frame(self); heading.pack(fill='x',pady=(0,8))
        ttk.Label(heading,text='Convenzione',font=('Segoe UI',22,'bold')).pack(side='left')
        ttk.Button(heading,text='Nuovo ingresso · F9',command=self.new_entry,style='Entrance.TButton').pack(side='right')
        ttk.Label(self,text='Verde: in sosta · Blu: chiusa · Arancione: oltre la durata della convenzione',font=('Segoe UI',14)).pack(anchor='w',pady=6)
        self.filters=ttk.Frame(getattr(app,'status_bar',self),padding=(4,3))
        if self.filters.master==self: self.filters.pack(fill='x')
        self.view=tk.StringVar(value='active')
        self.view_menu=ttk.Combobox(self.filters,values=('In sosta','Storico'),state='readonly',width=13,font=('Segoe UI',13),style='Filter.TCombobox')
        self.view_menu.current(0); self.view_menu.pack(side='left',padx=4)
        self.view_menu.bind('<<ComboboxSelected>>',self.change_view)
        actions=ttk.Frame(self); actions.pack(side='bottom',fill='x',pady=8)
        self.close_button=ttk.Button(actions,text='Registra uscita',style='Exit.TButton',command=self.close_selected); self.close_button.pack(side='left',padx=4)
        self.reprint_button=ttk.Button(actions,text='Ristampa biglietto d’ingresso',command=self.reprint); self.reprint_button.pack(side='left',padx=4)
        self.delete_button=ttk.Button(actions,text='Elimina convenzione',command=self.delete_selected); self.delete_button.pack(side='right',padx=4)
        self.summary=tk.StringVar(); ttk.Label(self,textvariable=self.summary,font=('Segoe UI',15,'bold')).pack(side='bottom',fill='x',pady=10)
        scanner=ttk.Frame(self,padding=(4,8)); scanner.pack(fill='x')
        ttk.Label(scanner,text='Scansiona o inserisci il codice',font=('Segoe UI',14,'bold')).pack(side='left',padx=6)
        self.scan_entry=ttk.Entry(scanner,font=('Consolas',20)); self.scan_entry.pack(side='left',fill='x',expand=True,ipady=8)
        self.scan_entry.bind('<Return>',self.scan)
        self.scan_entry.bind('<Escape>',lambda event:self.scan_entry.delete(0,'end'))
        ttk.Button(scanner,text='Cerca',command=lambda:self.scan(advance=False)).pack(side='left',padx=6)
        table=ttk.Frame(self); table.pack(fill='both',expand=True)
        columns=('convention','plate','start','end','duration','state','code')
        self.tree=ttk.Treeview(table,columns=columns,show='headings',selectmode='browse')
        for key,label,width in zip(columns,('Convenzione','Targa / progressivo','Ingresso','Uscita','Durata','Stato','Ticket'),(180,155,200,200,150,180,250)):
            self.tree.heading(key,text=label); self.tree.column(key,width=width,minwidth=100)
        vertical=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview); vertical.pack(side='right',fill='y')
        horizontal=ttk.Scrollbar(table,orient='horizontal',command=self.tree.xview); horizontal.pack(side='bottom',fill='x')
        self.tree.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set); self.tree.pack(fill='both',expand=True)
        self.tree.tag_configure('active',foreground='#17603b',background='#edf8f0')
        self.tree.tag_configure('closed',foreground='#174e78',background='#edf3fa')
        self.tree.tag_configure('over',foreground='#8b3500',background='#ffe0af')
        self.tree.bind('<<TreeviewSelect>>',self.choose)
        self.refresh(); self.after(1000,self.tick)

    def new_entry(self):
        if self.app._editor or self.app._scan_busy: return
        if self.app._show_section('conventions') is False: return
        dialog=tk.Toplevel(self); self.app._editor=dialog
        dialog.title('Ingresso convenzione'); dialog.transient(self.app.root)
        body=ttk.Frame(dialog,padding=24); body.pack(fill='both',expand=True)
        ttk.Label(body,text='Nuovo ingresso · Convenzione',font=('Segoe UI',21,'bold')).pack(anchor='w',pady=(0,15))
        ttk.Label(body,text='Targa facoltativa · se vuota assegniamo un progressivo').pack(anchor='w')
        plate=UppercaseEntry(body,font=('Consolas',26),width=28); plate.pack(fill='x',ipady=9,pady=12)
        config=settings.load(self.store.path.parent);choices={('★ ' if c['id']==config['default_convention'] else '')+c['name']:c['id'] for c in config['conventions'] if c['enabled']}
        selected=tk.StringVar(value=next(label for label,id_ in choices.items() if id_==config['default_convention']))
        ttk.Label(body,text='Convenzione').pack(anchor='w')
        ttk.Combobox(body,textvariable=selected,values=list(choices),state='readonly',font=('Segoe UI',18)).pack(fill='x',ipady=6,pady=8)
        error=tk.StringVar(); ttk.Label(body,textvariable=error,foreground='#a32020',wraplength=600).pack(fill='x')
        def cancel():
            self.app._editor=None; dialog.destroy(); self.scan_entry.focus_set()
        def save(event=None):
            try: row=self.store.enter(plate.get(),convention_id=choices[selected.get()])
            except (ValueError,sqlite3.Error,OSError) as exc: error.set(str(exc)); return
            cancel(); self.view.set('active'); self.selected=row; self.refresh()
            self.app._print_booking(self.store.receipt_data(row)); self.app.notify('Ingresso convenzione registrato: '+row['plate'])
        buttons=ttk.Frame(body); buttons.pack(fill='x',pady=12)
        ttk.Button(buttons,text='Annulla',command=cancel).pack(side='left')
        ttk.Button(buttons,text='Registra ingresso e stampa',command=save).pack(side='right')
        dialog.bind('<Return>',save); dialog.bind('<Escape>',lambda event:cancel()); dialog.protocol('WM_DELETE_WINDOW',cancel)
        dialog.grab_set(); dialog.after(80,plate.focus_set)

    def open_scan(self): self.scan_entry.focus_set(); self.scan_entry.selection_range(0,'end')

    def scan(self,event=None,advance=True,code=None):
        if self.app._editor or self.app._scan_busy: return
        code=extract_code(code or self.scan_entry.get()); self.scan_entry.delete(0,'end')
        if not code: return
        if not code.startswith('CV-'):
            self.app._dispatch_scan(code,advance=advance); return
        try: row=self.store.get(code)
        except (sqlite3.Error,OSError) as exc: self.app.notify(str(exc),False); return
        if not row: self.app.notify('Ticket convenzione non trovato su questo PC.',False); return
        if advance and row['ended_at'] is None: self.finish(row)
        else:
            self.view.set('history' if row['ended_at'] is not None else 'active'); self.selected=row; self.refresh()
            if advance: self.app.notify('Uscita convenzione già registrata. Nessuna stampa.')
        self.scan_entry.focus_set()

    def finish(self,row):
        try: updated,changed=self.store.close(row['code'])
        except (ValueError,sqlite3.Error,OSError) as exc: self.app.notify(str(exc),False); return
        self.view.set('active'); self.selected=updated; self.refresh()
        if changed: self.app.notify('Uscita convenzione registrata: '+updated['plate']+(' · ATTENZIONE: oltre la durata della convenzione' if exceeded(updated) else ''),not exceeded(updated))

    def close_selected(self):
        if self.app._editor or self.app._scan_busy: return
        row=self.selected
        if row and row['ended_at'] is None and messagebox.askyesno('Conferma uscita','Chiudere il parcheggio convenzionato di '+row['plate']+'?',parent=self): self.finish(row)

    def reprint(self):
        if self.app._editor or not self.selected: return
        if getattr(self.app,'_printing',False): self.app.notify('Stampa in corso. Attendi prima di ristampare.',False); return
        self.app._print_booking(self.store.receipt_data(self.selected))

    def delete_selected(self):
        if self.app._editor or self.app._scan_busy or not self.selected: return
        if getattr(self.app,'_printing',False): self.app.notify('Attendi la fine della stampa prima di eliminare.',False); return
        row=dict(self.selected)
        if not messagebox.askyesno('Elimina convenzione',f"Eliminare la convenzione di {row['plate']}?\nUna copia recuperabile sarà conservata sul PC.",parent=self): return
        try: self.store.delete(row['code'])
        except (ValueError,sqlite3.Error,OSError) as exc: self.app.notify(str(exc),False); return
        self.selected=None; self.refresh(); self.app.notify('Convenzione eliminata; copia conservata sul PC.')

    def change_view(self,event=None):
        self.view.set('history' if self.view_menu.current()==1 else 'active'); self.selected=None; self.refresh()

    def choose(self,event=None):
        if self._rendering: return
        selection=self.tree.selection()
        if selection: self.selected=self.store.get(selection[0]); self.update_summary()

    def update_summary(self):
        row=self.selected
        self.close_button.configure(state='normal' if row and row['ended_at'] is None else 'disabled')
        self.reprint_button.configure(state='normal' if row else 'disabled')
        self.delete_button.configure(state='normal' if row else 'disabled')
        if not row: self.summary.set('F9: nuovo ingresso · Scansiona il ticket per registrare l’uscita'); return
        self.summary.set(row['plate']+' · '+duration(row)+(' · OLTRE IL LIMITE' if exceeded(row) else ''))

    def refresh(self):
        self.view_menu.current(1 if self.view.get()=='history' else 0)
        rows=self.store.rows(self.view.get()=='history'); self._rendering=True
        try:
            self.tree.delete(*self.tree.get_children())
            for row in rows:
                over=exceeded(row); state='OLTRE LIMITE' if over else 'In sosta' if row['ended_at'] is None else 'Chiusa'
                tag='over' if over else 'active' if row['ended_at'] is None else 'closed'
                self.tree.insert('','end',iid=row['code'],values=(row.get('convention_name','Convenzione'),row['plate'],stamp(row['started_at']),stamp(row['ended_at']),duration(row),state,row['code']),tags=(tag,))
            if self.selected:
                if self.tree.exists(self.selected['code']): self.tree.selection_set(self.selected['code'])
                else: self.selected=None
        finally: self._rendering=False
        self.update_summary()

    def tick(self):
        try:
            if self.winfo_manager(): self.refresh()
        except (sqlite3.Error,OSError) as exc: self.app.notify(str(exc),False)
        self.after(1000 if self.winfo_manager() else 3000,self.tick)
