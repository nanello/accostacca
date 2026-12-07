# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local monthly customer records and payment calendar; scans only open records."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from datetime import date,timedelta
import sqlite3,unicodedata
from tkcalendar import DateEntry
from customer_store import CustomerStore,month_date
from customer_card import save_card
from api import extract_code
from customer_access import CustomerAccess,ask_customer_access
from input_helpers import UppercaseEntry

MONTHS=('Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno','Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre')
MODES={'Mese intero':'calendar','Da data a data':'rolling'}

def human(value): return date.fromisoformat(value).strftime('%d/%m/%Y')

def alphabetical(value): return ''.join(c for c in unicodedata.normalize('NFKD',str(value)).casefold() if not unicodedata.combining(c))

def renewal(period): return human(period.get('renewal_on') or (date.fromisoformat(period['end'])+timedelta(days=1)).isoformat())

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

class CustomerSection(ttk.Frame):
    def __init__(self,parent,app,directory=None):
        super().__init__(parent,padding=12)
        self.app=app; self.store=CustomerStore(directory); self.selected=None; self._rendering=False; self._columns=0; self._sort_key=None; self._sort_reverse=False; self._visible_rows={}
        self.access=CustomerAccess(self.store.path.parent)
        self.session=tk.StringVar()
        heading=ttk.Frame(self); heading.pack(fill='x',pady=(0,8))
        heading.columnconfigure(0,weight=1)
        heading_label=ttk.Label(heading,text='Anagrafica Clienti · abbonamenti mensili',font=('Segoe UI',20,'bold')); heading_label.grid(row=0,column=0,sticky='w')
        self.admin_heading=ttk.Frame(heading); self.admin_heading.grid(row=0,column=1,sticky='e')
        ttk.Button(self.admin_heading,text='Cambia password',command=self.change_password).pack(side='right')
        ttk.Button(self.admin_heading,text='Gestisci dipendenti',command=self.manage_operators).pack(side='right',padx=5)
        self.overdue_button=ttk.Button(self.admin_heading,text='Scaduti',command=self.open_overdue); self.overdue_button.pack(side='right',padx=5)
        def fit_actions(event):
            small=event.width<heading_label.winfo_reqwidth()+self.admin_heading.winfo_reqwidth()+20
            if self.is_admin(): self.admin_heading.grid_configure(row=1 if small else 0,column=0 if small else 1,columnspan=2 if small else 1,sticky='e',pady=(8,0) if small else 0)
        heading.bind('<Configure>',fit_actions)
        session_bar=ttk.Frame(self); session_bar.pack(fill='x')
        ttk.Label(session_bar,textvariable=self.session,font=('Segoe UI',15,'bold')).pack(side='left')
        ttk.Button(session_bar,text='Cambia profilo',command=self.switch_profile).pack(side='right')
        tools=ttk.Frame(self); self.admin_tools=tools; tools.pack(fill='x',pady=5)
        ttk.Button(tools,text='+ Nuovo cliente',command=self.new_customer).pack(side='left',padx=4)
        self.edit_button=ttk.Button(tools,text='Modifica cliente',command=self.edit_customer); self.edit_button.pack(side='left',padx=4)
        self.card_button=ttk.Button(tools,text='Esporta tessera PNG',command=self.export_card); self.card_button.pack(side='left',padx=4)
        self.export_button=ttk.Button(tools,text='Esporta elenco Excel',command=self.export_list); self.export_button.pack(side='left',padx=4)
        self.active_button=ttk.Button(tools,text='Disattiva cliente',command=self.toggle_active); self.active_button.pack(side='right',padx=4)
        filters=ttk.Frame(self); self.filters=filters; filters.pack(fill='x',pady=6)
        self.view=tk.StringVar(value='Attivi')
        menu=ttk.Combobox(filters,textvariable=self.view,values=('Attivi','Disattivati'),state='readonly',width=13,font=('Segoe UI',18))
        menu.pack(side='left',padx=4,ipady=5); menu.bind('<<ComboboxSelected>>',self.change_view)
        self.search_label=ttk.Label(filters,text='Nome, codice, cellulare, modello o targa:'); self.search_label.pack(side='left',padx=8)
        self.query=tk.StringVar(); ttk.Entry(filters,textvariable=self.query,font=('Segoe UI',17)).pack(side='left',fill='x',expand=True,ipady=6)
        self.query.trace_add('write',lambda *args:self.refresh())
        self.scan_bar=ttk.Frame(self,padding=6)
        ttk.Label(self.scan_bar,text='Scansiona la tessera cliente').pack(side='left',padx=5)
        self.scan_entry=ttk.Entry(self.scan_bar,font=('Consolas',22)); self.scan_entry.pack(side='left',fill='x',expand=True,ipady=8)
        self.scan_entry.bind('<Return>',self.scan); self.scan_entry.bind('<Escape>',lambda e:self.scan_bar.pack_forget())
        ttk.Button(self.scan_bar,text='Apri pagamenti',command=self.scan).pack(side='left',padx=6)
        self.body=ttk.Frame(self); self.body.pack(fill='both',expand=True)
        self.body.columnconfigure(0,weight=2); self.body.columnconfigure(1,weight=3); self.body.rowconfigure(0,weight=1)
        left=ttk.Frame(self.body); left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        self.tree=ttk.Treeview(left,columns=('code','first_name','last_name'),show='headings',selectmode='browse',height=10)
        self.tree.heading('code',text='Codice',command=lambda:self.sort_by('code')); self.tree.column('code',width=95,minwidth=80,stretch=False)
        for key,label in (('first_name','Nome'),('last_name','Cognome')):
            self.tree.heading(key,text=label,command=lambda field=key:self.sort_by(field)); self.tree.column(key,width=145,minwidth=95)
        horizontal=ttk.Scrollbar(left,orient='horizontal',command=self.tree.xview); horizontal.pack(side='bottom',fill='x'); self.tree.configure(xscrollcommand=horizontal.set)
        scroll=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview); scroll.pack(side='right',fill='y'); self.tree.configure(yscrollcommand=scroll.set); self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewSelect>>',self.choose)
        self.tree.bind('<Double-1>',self.double_click)
        self.tabs=ttk.Notebook(self.body); self.tabs.grid(row=0,column=1,sticky='nsew')
        payments=ttk.Frame(self.tabs,padding=8); details=ttk.Frame(self.tabs,padding=8)
        self.tabs.add(payments,text='Pagamenti mensili'); self.tabs.add(details,text='Dati cliente e vetture')
        self.title=tk.StringVar(value='Seleziona un cliente oppure premi F1 per leggere la tessera.')
        ttk.Label(payments,textvariable=self.title,font=('Segoe UI',17,'bold'),wraplength=850).pack(anchor='w',pady=6)
        years=ttk.Frame(payments); years.pack(fill='x',pady=5)
        ttk.Label(years,text='Periodi nell’anno:').pack(side='left',padx=4)
        self.year=tk.StringVar(value=str(date.today().year))
        ttk.Button(years,text='‹',width=3,command=lambda:self.move_year(-1)).pack(side='left')
        spin=tk.Spinbox(years,from_=1900,to=9998,textvariable=self.year,width=6,font=('Segoe UI',20),command=self.render_periods)
        spin.pack(side='left',padx=8); spin.bind('<Return>',lambda e:self.render_periods())
        ttk.Button(years,text='›',width=3,command=lambda:self.move_year(1)).pack(side='left')
        ttk.Label(years,text='Verde: pagato · Rosso: non pagato · Grigio: futuro',font=('Segoe UI',11)).pack(side='right',padx=8)
        container=ttk.Frame(payments); container.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(container,highlightthickness=0,bg='#edf2f6'); self.canvas.pack(side='left',fill='both',expand=True)
        period_scroll=ttk.Scrollbar(container,orient='vertical',command=self.canvas.yview); period_scroll.pack(side='right',fill='y'); self.canvas.configure(yscrollcommand=period_scroll.set)
        self.cards=ttk.Frame(self.canvas,padding=4); self.cards_window=self.canvas.create_window(0,0,anchor='nw',window=self.cards)
        self.cards.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',self.resize_cards)
        self._bind_period_wheel=enable_wheel(self.canvas,self.cards)
        self.details=tk.Text(details,font=('Segoe UI',15),wrap='word',state='disabled',relief='flat',padx=12,pady=10); self.details.pack(fill='both',expand=True)
        self.refresh()

    def error(self,message): self.app.notify(str(message),False)

    def actor(self):
        return getattr(self.app,'_customer_actor',None) or dict(role='locked',name='Accesso richiesto')

    def is_admin(self): return self.actor()['role']=='admin'

    def switch_profile(self):
        if self.app._editor: return
        if ask_customer_access(self.app,self.access):
            self.selected=None; self.query.set(''); self.refresh()

    def manage_operators(self):
        if not self.is_admin() or self.app._editor: return
        OperatorDialog(self)

    def open_overdue(self):
        if not self.is_admin() or self.app._editor: return
        from overdue_ui import OverdueDialog
        OverdueDialog(self)

    def sort_by(self,key):
        if key not in ('code','first_name','last_name'): return
        self._sort_reverse=not self._sort_reverse if self._sort_key==key else False
        self._sort_key=key
        for field,label in (('code','Codice'),('first_name','Nome'),('last_name','Cognome')):
            self.tree.heading(field,text=label+(' ▼' if self._sort_reverse else ' ▲') if field==key else label)
        self.refresh()

    def export_list(self):
        if not self.is_admin(): return
        rows=[self._visible_rows[iid] for iid in self.tree.get_children() if iid in self._visible_rows]
        if not rows:
            self.app.notify('Nessun cliente da esportare nella visualizzazione corrente.',False); return
        destination=filedialog.asksaveasfilename(parent=self,title='Esporta elenco clienti visualizzato',defaultextension='.xlsx',filetypes=[('Excel','*.xlsx')],initialfile='Clienti-'+date.today().isoformat()+'.xlsx')
        if not destination: return
        try:
            from customer_export import save_customer_list
            save_customer_list(destination,rows)
        except (OSError,ValueError) as exc:
            self.error('Esportazione non riuscita: '+str(exc)); return
        self.app.notify(f'Esportati {len(rows)} clienti in Excel, nello stesso ordine della lista.')

    def change_password(self):
        if not self.is_admin(): return
        if not self.app._editor and ask_customer_access(self.app,self.access,change=True): self.app.notify('Password dell’anagrafica aggiornata.')

    def refresh(self):
        if not hasattr(self,'tree'): return
        admin=self.is_admin()
        self.session.set('Accesso: '+self.actor()['name']+(' · Amministratore' if admin else ' · Dipendente'))
        if admin:
            self.admin_heading.grid(); self.admin_tools.pack(fill='x',pady=5,before=self.filters)
        else:
            self.admin_heading.grid_remove(); self.admin_tools.pack_forget()
        self.search_label.configure(text='Nome, codice, cellulare, modello o targa:' if admin else 'Nome, codice o cellulare:')
        self.tabs.tab(1,text='Dati cliente e vetture' if admin else 'Contatti cliente')
        try: rows=self.store.rows(self.view.get()=='Attivi')
        except (sqlite3.Error,OSError) as exc: self.error(exc); return
        self._rendering=True
        try:
            self.tree.delete(*self.tree.get_children()); self._visible_rows={}; query=self.query.get().strip().casefold()
            key=self._sort_key or 'first_name'; secondary='last_name' if key=='first_name' else 'first_name'
            for customer in sorted(rows,key=lambda row:(int(row['code']),) if key=='code' else (alphabetical(row.get(key,'')),alphabetical(row.get(secondary,'')),int(row['code'])),reverse=self._sort_reverse):
                searchable=' '.join([customer['code'],customer['name'],customer['address'],customer['mobile']]+([v['plate']+' '+v['model'] for v in customer['vehicles']] if admin else [])).casefold()
                if query and not all(alphabetical(term) in alphabetical(searchable) for term in query.split()): continue
                self._visible_rows[str(customer['id'])]=customer
                self.tree.insert('','end',iid=str(customer['id']),values=(customer['code'],customer['first_name'],customer['last_name']))
            if self.selected:
                self.selected=self.store.get(self.selected['id'])
                if self.selected and self.tree.exists(str(self.selected['id'])): self.tree.selection_set(str(self.selected['id']))
                else: self.selected=None
        finally: self._rendering=False
        self.render_customer()

    def change_view(self,event=None): self.selected=None; self.refresh()

    def choose(self,event=None):
        if self._rendering: return
        selected=self.tree.selection()
        if selected:
            self.selected=self.store.get(int(selected[0])); self.tabs.select(0); self.render_customer()

    def render_customer(self):
        customer=self.selected
        for button in (self.edit_button,self.card_button,self.active_button): button.configure(state='normal' if customer else 'disabled')
        text='Seleziona un cliente.'
        if customer:
            self.title.set(f"{customer['code']} · {customer['name']}\nCanone totale: € {customer['monthly_cents']/100:.2f} / mese"+(' · DISATTIVATO' if not customer['active'] else ''))
            self.active_button.configure(text='Disattiva cliente' if customer['active'] else 'Riattiva cliente')
            vehicles='\n'.join(f"• {v['plate']} — {v['model'] or 'modello non indicato'}" for v in customer['vehicles'])
            text=f"Codice: {customer['code']}\nCliente: {customer['name']}\nIndirizzo: {customer['address']}\nCellulare: {customer['mobile']}\n\nVetture a parcheggio mensile:\n{vehicles}\n\nTotale mensile: € {customer['monthly_cents']/100:.2f}\nModalità: {'Mese intero' if customer['billing_mode']=='calendar' else 'Da data a data'}\nDecorrenza: {human(customer['starts_on'])}\nPrimo periodo fino al: {human(customer['first_end_on'])}\n\nNote: {customer['notes'] or '—'}"
            if customer['billing_mode']=='rolling':
                text=text.replace('Primo periodo fino al: '+human(customer['first_end_on']),'Rinnovo: giorno '+str(date.fromisoformat(customer['starts_on']).day)+' di ogni mese')
            if not self.is_admin():
                self.title.set(f"{customer['code']} · {customer['name']}\nCellulare: {customer['mobile']}"+(' · DISATTIVATO' if not customer['active'] else ''))
                text=f"Codice: {customer['code']}\nCliente: {customer['name']}\nIndirizzo: {customer['address']}\nCellulare: {customer['mobile']}"
        else: self.title.set('Seleziona un cliente oppure premi F1 per leggere la tessera.')
        self.details.configure(state='normal'); self.details.delete('1.0','end'); self.details.insert('1.0',text); self.details.configure(state='disabled')
        self.render_periods()

    def resize_cards(self,event):
        self.canvas.itemconfigure(self.cards_window,width=event.width)
        columns=4 if event.width>=1000 else 3 if event.width>=700 else 2
        if columns!=self._columns:
            self._columns=columns; self.render_periods()

    def move_year(self,offset):
        try: year=int(self.year.get())+offset
        except ValueError: return
        if 1900<=year<=9998: self.year.set(str(year)); self.render_periods()

    def render_periods(self):
        if not hasattr(self,'cards'): return
        for child in self.cards.winfo_children(): child.destroy()
        if not self.selected: return
        try: year=int(self.year.get()); periods=self.store.periods(self.selected['id'],year)
        except (ValueError,sqlite3.Error) as exc: self.error(exc); return
        if not periods:
            ttk.Label(self.cards,text='Nessun periodo previsto per questo anno.',font=('Segoe UI',16)).pack(pady=30); return
        columns=self._columns or 3
        for column in range(4): self.cards.columnconfigure(column,weight=1 if column<columns else 0)
        for index,period in enumerate(periods):
            start=date.fromisoformat(period['start']); paid=period['payment']
            status={'paid':'PAGATO','due':'NON PAGATO','future':'NON ANCORA DOVUTO','inactive':'CLIENTE DISATTIVATO'}[period['state']]
            amount=paid['amount_cents'] if paid else period['due_cents']
            title=f'{MONTHS[start.month-1]} {start.year}'
            text=f"{title}\n{human(period['start'])} – {human(period['end'])}\n€ {amount/100:.2f} · {status}"
            if not self.is_admin(): text=f"{title}\n{human(period['start'])} – {human(period['end'])}\nScadenza: {human(period['start'])}\n{status}"
            if self.selected['billing_mode']=='rolling':
                amount_text=f"€ {amount/100:.2f} · " if self.is_admin() else ''
                text=f"{title}\n{human(period['start'])} → {renewal(period)}\nRinnovo: {renewal(period)}\n{amount_text}{status}"
            if paid: text+='\nRegistrato il '+human(paid['paid_on'])
            if paid and self.is_admin(): text+='\nRegistrato da: '+(paid.get('recorded_by') or 'Non disponibile (storico)')
            colors={'paid':('#c7eddb','#123c27'),'due':('#fbdada','#731919'),'future':('#e5e9ef','#344659'),'inactive':('#eeeeee','#666666')}
            background,foreground=colors[period['state']]
            button=tk.Button(self.cards,text=text,font=('Segoe UI',13,'bold'),bg=background,fg=foreground,activebackground=background,wraplength=280,justify='center',relief='solid',bd=1,padx=8,pady=18,command=lambda p=period:self.open_payment(p))
            button.grid(row=index//columns,column=index%columns,sticky='nsew',padx=5,pady=5)
            if period['state']=='inactive': button.configure(state='disabled')
        self._bind_period_wheel(self.cards)

    def open_scan(self):
        if self.app._editor: return
        self.scan_bar.pack(fill='x',before=self.body,pady=6); self.scan_entry.focus_set(); self.scan_entry.selection_range(0,'end')

    def scan(self,event=None):
        if self.app._editor: return
        code=extract_code(self.scan_entry.get()); self.scan_entry.delete(0,'end')
        if code and code.startswith(('GP-','OR-','CV-')):
            self.app._dispatch_scan(code); return
        if code and ask_customer_access(self.app,self.access):
            self.refresh(); self.open_code(code)

    def open_code(self,code):
        if self.app._editor: return
        customer=self.store.by_code(code)
        if not customer: self.error('Cliente non trovato su questo PC. Usa il codice numerico della tessera.'); return
        self.view.set('Attivi' if customer['active'] else 'Disattivati'); self.query.set(''); self.selected=customer
        self.year.set(str(date.today().year)); self.refresh(); self.tabs.select(0)
        if self.tree.exists(str(customer['id'])): self.tree.see(str(customer['id']))
        self.app.notify('Pagamenti mensili di '+customer['name']+' · nessun pagamento modificato.')

    def new_customer(self):
        if not self.is_admin(): return
        if self.app._editor or self.app._scan_busy: return
        self.app._editor=CustomerEditor(self)

    def edit_customer(self):
        if not self.is_admin(): return
        if self.selected and not self.app._editor and not self.app._scan_busy: self.app._editor=CustomerEditor(self,self.selected)

    def double_click(self,event):
        row=self.tree.identify_row(event.y)
        if row and not self.app._editor and not self.app._scan_busy:
            self.tree.selection_set(row); self.choose(); self.edit_customer()
        return 'break'

    def saved(self,customer):
        self.view.set('Attivi' if customer['active'] else 'Disattivati'); self.query.set(''); self.selected=customer
        self.refresh(); self.app.notify('Scheda cliente salvata: '+customer['code'])

    def toggle_active(self):
        if not self.is_admin(): return
        if not self.selected or self.app._editor: return
        customer=self.selected; active=not customer['active']
        if not messagebox.askyesno('Conferma',f"{'Riattivare' if active else 'Disattivare'} {customer['name']}?\nCodice e storico dei pagamenti rimangono conservati."): return
        try: updated=self.store.set_active(customer['id'],active,customer['revision'])
        except (ValueError,sqlite3.Error) as exc: self.error(exc); return
        self.saved(updated)

    def export_card(self):
        if not self.is_admin(): return
        if not self.selected or self.app._editor: return
        path=filedialog.asksaveasfilename(parent=self.app.root,title='Esporta fronte tessera cliente',defaultextension='.png',initialfile='tessera-cliente-'+self.selected['code']+'.png',filetypes=[('Immagine PNG','*.png')])
        if not path: return
        try: save_card(self.selected,path)
        except (OSError,ValueError) as exc: self.error(exc); return
        self.app.notify('Tessera esportata: fronte 85 × 55 mm, PNG a 300 dpi.')

    def open_payment(self,period):
        if self.app._editor or not self.selected or self.actor()['role'] not in ('admin','employee'): return
        self.app._editor=PaymentDialog(self,period)

    def print_payment(self,customer,payment):
        self.app._print_booking(dict(_monthly_payment=True,customer_name=customer['name'],
            billing_mode=customer['billing_mode'],period_start=payment['period_start'],period_end=payment['period_end'],
            recorded_by=payment.get('recorded_by') or 'Non disponibile (storico)',recorded_at=payment['recorded_at'],
            renewal_on=month_date(date.fromisoformat(payment['period_start']),1,date.fromisoformat(customer['starts_on']).day).isoformat()))

class OperatorDialog(tk.Toplevel):
    def __init__(self,section):
        if not section.is_admin(): raise PermissionError('Accesso riservato all’amministratore.')
        super().__init__(section.app.root); self.section=section; section.app._editor=self
        self.title('Gestisci dipendenti'); self.transient(section.app.root)
        body=ttk.Frame(self,padding=22); body.pack(fill='both',expand=True)
        ttk.Label(body,text='Profili dipendenti',font=('Segoe UI',20,'bold')).pack(anchor='w')
        ttk.Label(body,text='Ogni dipendente sceglie il proprio nome senza password.\nLa disattivazione conserva il nome sui pagamenti già registrati.',wraplength=600).pack(anchor='w',pady=10)
        self.people=tk.Listbox(body,font=('Segoe UI',18),height=7); self.people.pack(fill='both',expand=True)
        self.name=tk.StringVar(); ttk.Entry(body,textvariable=self.name,font=('Segoe UI',18)).pack(fill='x',pady=10,ipady=5)
        self.error=tk.StringVar(); ttk.Label(body,textvariable=self.error,foreground='#a32020',wraplength=600).pack(fill='x')
        buttons=ttk.Frame(body); buttons.pack(fill='x',pady=10)
        ttk.Button(buttons,text='Aggiungi nome',command=self.add).pack(side='left',padx=4)
        ttk.Button(buttons,text='Disattiva selezionato',command=self.disable).pack(side='left',padx=4)
        ttk.Button(buttons,text='Chiudi',command=self.close).pack(side='right')
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda event:self.close()); self.grab_set(); self.refresh()

    def refresh(self):
        self.rows=self.section.store.operators(); self.people.delete(0,'end')
        for person in self.rows: self.people.insert('end',person['name'])

    def add(self):
        if not self.section.is_admin(): return
        try: self.section.store.add_operator(self.name.get()); self.refresh()
        except (ValueError,sqlite3.Error,OSError) as exc: self.error.set(str(exc)); return
        self.name.set(''); self.error.set('')

    def disable(self):
        if not self.section.is_admin() or not self.people.curselection(): return
        person=self.rows[self.people.curselection()[0]]
        if not messagebox.askyesno('Disattiva profilo','Disattivare '+person['name']+'?',parent=self): return
        try: self.section.store.disable_operator(person['id']); self.refresh()
        except (ValueError,sqlite3.Error,OSError) as exc: self.error.set(str(exc))

    def close(self): self.section.app._editor=None; self.destroy()

class CustomerEditor(tk.Toplevel):
    def __init__(self,section,customer=None):
        if not section.is_admin(): raise PermissionError('Accesso riservato all’amministratore.')
        super().__init__(section.app.root); self.section=section; self.customer=customer; self.transient(section.app.root)
        self.title('Modifica cliente' if customer else 'Nuovo cliente mensile')
        width=min(1120,self.winfo_screenwidth()-60); height=min(920,self.winfo_screenheight()-80)
        self.geometry(f'{width}x{height}'); self.minsize(min(900,width),min(650,height))
        footer=ttk.Frame(self,padding=14); footer.pack(side='bottom',fill='x')
        self.error=tk.StringVar(); ttk.Label(footer,textvariable=self.error,foreground='#a32020',wraplength=1000).pack(fill='x',pady=5)
        ttk.Button(footer,text='Annulla',command=self.close).pack(side='left'); ttk.Button(footer,text='Salva cliente',command=self.save).pack(side='right')
        outer=ttk.Frame(self); outer.pack(fill='both',expand=True)
        canvas=tk.Canvas(outer,highlightthickness=0); canvas.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview); scrollbar.pack(side='right',fill='y'); canvas.configure(yscrollcommand=scrollbar.set)
        body=ttk.Frame(canvas,padding=20); window=canvas.create_window(0,0,window=body,anchor='nw')
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all'))); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
        ttk.Label(body,text=('Cliente '+customer['code'] if customer else 'Nuovo cliente mensile'),font=('Segoe UI',22,'bold')).pack(anchor='w',pady=8)
        self.variables={}; initial=customer or {}
        for key,label in [('first_name','Nome / ragione sociale'),('last_name','Cognome'),('address','Indirizzo'),('mobile','Cellulare (facoltativo)'),('monthly_amount','Totale mensile € (tutte le vetture)')]:
            ttk.Label(body,text=label).pack(anchor='w',pady=(8,3))
            value=f"{customer['monthly_cents']/100:.2f}" if key=='monthly_amount' and customer else str(initial.get(key) or '')
            variable=tk.StringVar(value=value); self.variables[key]=variable
            ttk.Entry(body,textvariable=variable,font=('Segoe UI',18)).pack(fill='x',ipady=7)
        ttk.Label(body,text='Abbonamento').pack(anchor='w',pady=(12,3))
        self.mode=tk.StringVar(value='Da data a data' if initial.get('billing_mode')=='rolling' else 'Mese intero')
        self.mode_menu=ttk.Combobox(body,textvariable=self.mode,values=tuple(MODES),state='readonly',font=('Segoe UI',19)); self.mode_menu.pack(fill='x',ipady=5)
        dates=ttk.Frame(body); dates.pack(fill='x',pady=8); dates.columnconfigure(0,weight=1); dates.columnconfigure(1,weight=1)
        ttk.Label(dates,text='Decorrenza / primo mese').grid(row=0,column=0,sticky='w')
        self.start=DateEntry(dates,date_pattern='dd/MM/yyyy',font=('Segoe UI',18),width=15); self.start.grid(row=1,column=0,sticky='ew',padx=(0,12),ipady=6)
        self.start.set_date(date.fromisoformat(initial['starts_on']) if customer else date.today())
        self.end_label=ttk.Label(dates,text='Prossimo rinnovo · stesso giorno del mese'); self.end_label.grid(row=0,column=1,sticky='w')
        self.end=DateEntry(dates,date_pattern='dd/MM/yyyy',font=('Segoe UI',18),width=15); self.end.grid(row=1,column=1,sticky='ew',ipady=6)
        self.end.set_date(month_date(date.fromisoformat(initial['starts_on']),1) if customer else month_date(date.today(),1))
        self.end.configure(state='disabled')
        self.mode_help=tk.StringVar(); ttk.Label(body,textvariable=self.mode_help,wraplength=950).pack(anchor='w',pady=5)
        self.mode_menu.bind('<<ComboboxSelected>>',self.update_mode); self.start.bind('<<DateEntrySelected>>',self.start_changed)
        if customer and customer['has_history']:
            self.mode_menu.configure(state='disabled'); self.start.configure(state='disabled'); self.end.configure(state='disabled')
            ttk.Label(body,text='Modalità e decorrenza bloccate dopo il primo pagamento. Il nuovo canone vale dal periodo corrente se non pagato, altrimenti dal successivo.',wraplength=950).pack(anchor='w',pady=6)
        fleet=ttk.LabelFrame(body,text='Vetture a parcheggio mensile',padding=10); fleet.pack(fill='x',pady=12)
        add=ttk.Frame(fleet); add.pack(fill='x')
        self.plate=tk.StringVar(); self.model=tk.StringVar()
        ttk.Label(add,text='Targa').grid(row=0,column=0,sticky='w'); ttk.Label(add,text='Modello').grid(row=0,column=1,sticky='w')
        UppercaseEntry(add,textvariable=self.plate,font=('Consolas',18),width=15).grid(row=1,column=0,padx=(0,8),ipady=6)
        UppercaseEntry(add,textvariable=self.model,font=('Segoe UI',18),width=25).grid(row=1,column=1,padx=(0,8),ipady=6)
        ttk.Button(add,text='Aggiungi vettura',command=self.add_vehicle).grid(row=1,column=2)
        self.vehicles=[dict(v) for v in initial.get('vehicles',[])]
        self.vehicle_list=tk.Listbox(fleet,height=3,font=('Segoe UI',16)); self.vehicle_list.pack(fill='x',pady=8)
        ttk.Button(fleet,text='Rimuovi vettura selezionata',command=self.remove_vehicle).pack(anchor='e')
        ttk.Label(body,text='Note (facoltative)').pack(anchor='w')
        self.notes=tk.Text(body,height=3,font=('Segoe UI',15),wrap='word'); self.notes.pack(fill='x'); self.notes.insert('1.0',initial.get('notes',''))
        self.render_vehicles(); self.update_mode()
        enable_wheel(canvas,body)
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda e:self.close()); self.grab_set()

    def update_mode(self,event=None):
        rolling=self.mode.get()=='Da data a data'
        if rolling: self.end_label.grid(); self.end.grid()
        else: self.end_label.grid_remove(); self.end.grid_remove()
        self.mode_help.set('Rinnovo nello stesso giorno di ogni mese. Nei mesi più corti si usa l’ultimo giorno, senza perdere il giorno originale.' if rolling else 'Mese intero: il periodo inizia il primo giorno e termina l’ultimo giorno del mese.')
        self.start_changed()

    def start_changed(self,event=None):
        if not self.customer or not self.customer['has_history']:
            self.end.configure(state='normal'); self.end.set_date(month_date(self.start.get_date(),1)); self.end.configure(state='disabled')

    def render_vehicles(self):
        self.vehicle_list.delete(0,'end')
        for vehicle in self.vehicles: self.vehicle_list.insert('end',vehicle['plate']+' — '+(vehicle.get('model') or 'modello non indicato'))

    def add_vehicle(self):
        from hourly_store import plate_value
        try: plate=plate_value(self.plate.get())
        except ValueError as exc: self.error.set(str(exc)); return
        if any(v['plate']==plate for v in self.vehicles): self.error.set('Targa già presente nella scheda.'); return
        self.vehicles.append(dict(plate=plate,model=self.model.get().strip().upper())); self.plate.set(''); self.model.set(''); self.error.set(''); self.render_vehicles()

    def remove_vehicle(self):
        selected=self.vehicle_list.curselection()
        if selected: self.vehicles.pop(selected[0]); self.render_vehicles()

    def close(self): self.section.app._editor=None; self.destroy()

    def save(self):
        if not self.section.is_admin(): return
        self.start_changed()
        if self.plate.get().strip():
            count=len(self.vehicles); self.add_vehicle()
            if len(self.vehicles)==count: return
        values={key:value.get() for key,value in self.variables.items()}
        values.update(billing_mode=MODES[self.mode.get()],starts_on=self.start.get_date().isoformat(),first_end_on=(self.end.get_date()-timedelta(days=1)).isoformat(),notes=self.notes.get('1.0','end-1c'))
        if self.customer and self.customer['has_history']: values['first_end_on']=self.customer['first_end_on']
        try: customer=self.section.store.save(values,self.vehicles,self.customer['id'] if self.customer else None,self.customer['revision'] if self.customer else None)
        except (ValueError,sqlite3.Error,OSError) as exc: self.error.set(str(exc)); return
        self.close(); self.section.saved(customer)

class PaymentDialog(tk.Toplevel):
    def __init__(self,section,period):
        super().__init__(section.app.root); self.section=section; self.period=period; self.customer=dict(section.selected)
        self.operator=dict(section.actor())
        self.title('Pagamento mensile · '+self.customer['code']); self.transient(section.app.root)
        body=ttk.Frame(self,padding=24); body.pack(fill='both',expand=True)
        ttk.Label(body,text=self.customer['name'],font=('Segoe UI',20,'bold'),wraplength=650).pack(anchor='w')
        period_end=renewal(period) if self.customer['billing_mode']=='rolling' else human(period['end'])
        ttk.Label(body,text=f"Periodo: {human(period['start'])} → {period_end}",font=('Segoe UI',16)).pack(anchor='w',pady=12)
        if self.customer['billing_mode']=='rolling': ttk.Label(body,text='Prossimo rinnovo: '+period_end,font=('Segoe UI',16,'bold')).pack(anchor='w')
        paid=period['payment']; cents=paid['amount_cents'] if paid else period['due_cents']
        ttk.Label(body,text=(f"{'Pagato' if paid else 'Totale del periodo'}: € {cents/100:.2f}" if section.is_admin() else 'PAGATO' if paid else 'NON PAGATO'),font=('Segoe UI',21,'bold')).pack(anchor='w',pady=8)
        ttk.Label(body,text='Operatore: '+self.operator['name']).pack(anchor='w',pady=5)
        self.error=tk.StringVar(); ttk.Label(body,textvariable=self.error,foreground='#a32020',wraplength=650).pack(anchor='w')
        if paid:
            ttk.Label(body,text='Registrato il '+human(paid['paid_on'])).pack(anchor='w',pady=8)
            ttk.Button(body,text='Ristampa ricevuta',command=self.reprint).pack(side='left',padx=5,pady=14)
            if section.is_admin():
                ttk.Label(body,text='Registrato da: '+(paid.get('recorded_by') or 'Non disponibile (storico)')).pack(anchor='w')
                ttk.Button(body,text='Annulla pagamento',command=self.undo).pack(side='left',padx=5,pady=14)
        else:
            ttk.Label(body,text='Data del pagamento').pack(anchor='w',pady=(12,4))
            self.paid_date=DateEntry(body,date_pattern='dd/MM/yyyy',font=('Segoe UI',19),width=15); self.paid_date.pack(anchor='w',ipady=6)
            ttk.Button(body,text='Registra pagamento',command=self.pay).pack(side='left',padx=5,pady=14)
        ttk.Button(body,text='Chiudi',command=self.close).pack(side='right',padx=5,pady=14)
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda e:self.close()); self.grab_set()

    def close(self): self.section.app._editor=None; self.destroy()

    def pay(self):
        if self.operator!=self.section.actor(): self.error.set('Profilo cambiato. Riapri il pagamento.'); return
        description=f"Registrare € {self.period['due_cents']/100:.2f}" if self.section.is_admin() else 'Registrare il pagamento'
        end_label=renewal(self.period) if self.customer['billing_mode']=='rolling' else human(self.period['end'])
        if not messagebox.askyesno('Conferma pagamento',f"{description} per {self.customer['name']}?\nPeriodo {human(self.period['start'])} → {end_label}\nOperatore: {self.operator['name']}",parent=self): return
        try: payment,changed=self.section.store.record_payment(self.customer['id'],self.period['start'],self.paid_date.get_date().isoformat(),actor=self.operator)
        except (ValueError,sqlite3.Error,OSError) as exc: self.error.set(str(exc)); return
        self.close(); self.section.refresh(); self.section.app.notify('Pagamento mensile registrato.' if changed else 'Pagamento già presente: nessun duplicato.')
        if changed: self.section.print_payment(self.customer,payment)

    def reprint(self):
        if self.section.actor()['role'] not in ('admin','employee'): return
        payment=next((p['payment'] for p in self.section.store.periods(self.customer['id'],date.fromisoformat(self.period['start']).year) if p['start']==self.period['start']),None)
        if not payment: self.error.set('Pagamento non più presente. Riapri lo scadenziario.'); return
        if getattr(self.section.app,'_printing',False): self.error.set('Stampa in corso. Attendi prima di ristampare.'); return
        self.section.print_payment(self.customer,payment)

    def undo(self):
        if not self.section.is_admin(): return
        if not messagebox.askyesno('Annulla pagamento',f"Annullare il pagamento di questo periodo per {self.customer['name']}?\nLa registrazione originale rimane nel log locale.",parent=self): return
        try: self.section.store.undo_payment(self.customer['id'],self.period['start'])
        except (ValueError,sqlite3.Error,OSError) as exc: self.error.set(str(exc)); return
        self.close(); self.section.refresh(); self.section.app.notify('Pagamento annullato; operazione conservata nello storico locale.')

