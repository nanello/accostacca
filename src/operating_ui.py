# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Administrator operational settings; saves take effect after application restart."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import uuid
import operating_settings as store

class OperatingDialog(tk.Toplevel):
    def __init__(self,parent,authorized=False):
        if not authorized:raise PermissionError('Accesso amministratore richiesto.')
        super().__init__(parent);self.parent=parent;self.recovery=False
        try:self.data=store.load()
        except ValueError:self.data=deepcopy(store.DEFAULTS);self.recovery=True
        self.fields={};self.logo_source=None
        self.title('Impostazioni · Tariffe, convenzioni e ricevute');self.transient(parent)
        self.geometry(f'1000x{min(850,self.winfo_screenheight()-90)}');self.minsize(850,600)
        footer=ttk.Frame(self,padding=12);footer.pack(side='bottom',fill='x')
        self.error=tk.StringVar(value='File impostazioni non leggibile: importa un backup oppure verifica e salva esplicitamente i valori iniziali. Nessuna tariffa è stata ripristinata automaticamente.' if self.recovery else '');ttk.Label(footer,textvariable=self.error,foreground='#a32020',wraplength=950).pack(fill='x')
        ttk.Button(footer,text='Annulla',command=self.close).pack(side='left')
        ttk.Button(footer,text='Salva e applica al riavvio',command=self.save).pack(side='right')
        self.local=tk.BooleanVar(value=self.data['local_bookings'])
        mode=ttk.Frame(self,padding=(12,6));mode.pack(fill='x')
        ttk.Checkbutton(mode,text='Prenotazioni locali (senza sito)',variable=self.local,command=self.toggle_local).pack(anchor='w')
        ttk.Label(mode,text='Cambio al riavvio. Archivi locale e sito separati; nessuna sincronizzazione automatica.',wraplength=850).pack(anchor='w')
        tabs=ttk.Notebook(self);self.tabs=tabs;tabs.pack(fill='both',expand=True,padx=12,pady=12)
        for group,title in [('company','Azienda e logo'),('rates','Tariffe orarie'),('conventions','Convenzioni'),('texts','Ricevute'),('backup','Backup impostazioni')]:
            page=ttk.Frame(tabs,padding=12);tabs.add(page,text=title)
            if group in ['company','texts']:self.text_page(page,group)
            elif group in ['rates','conventions']:self.list_page(page,group)
            else:self.backup_page(page)
        from daily_settings_ui import DailySettings
        self.daily=DailySettings(tabs,self.data);self.toggle_local()
        self.protocol('WM_DELETE_WINDOW',self.close);self.grab_set()
    def toggle_local(self):
        if self.local.get():
            if str(self.daily) not in self.tabs.tabs():self.tabs.insert(0,self.daily,text='Tariffe giornaliere')
            self.tabs.select(self.daily)
        elif str(self.daily) in self.tabs.tabs():self.tabs.forget(self.daily)
    def text_page(self,page,group):
        from scroll_support import enable_wheel
        canvas=tk.Canvas(page,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(page,orient='vertical',command=canvas.yview);bar.pack(side='right',fill='y');canvas.configure(yscrollcommand=bar.set)
        body=ttk.Frame(canvas);window=canvas.create_window(0,0,anchor='nw',window=body)
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width))
        labels=dict(name='Nome azienda',address='Indirizzo',phones='Telefoni',hours_it='Orari italiano (una riga per fascia)',hours_en='Orari inglese',qr_url='Link QR HTTPS (vuoto per nasconderlo)',entry_it='Titolo ingresso IT',entry_en='Titolo ingresso EN',exit_it='Titolo uscita IT',exit_en='Titolo uscita EN',entry_footer_it='Testo aggiuntivo ingresso IT',entry_footer_en='Testo aggiuntivo ingresso EN',exit_footer_it='Testo finale uscita IT',exit_footer_en='Testo finale uscita EN',monthly_title='Titolo ricevuta mensile',convention_stamp='Etichetta timbro convenzione',convention_exit='Etichetta uscita struttura')
        for key,value in self.data[group].items():
            if key=='logo':continue
            ttk.Label(body,text=labels.get(key,key)).pack(anchor='w',pady=(8,2))
            widget=tk.Text(body,height=3 if key.startswith(('hours','entry_footer','exit_footer')) else 1,font=('Segoe UI',14),wrap='word');widget.insert('1.0',value);widget.pack(fill='x',pady=3)
            self.fields[(group,key)]=widget
        if group=='company':
            self.logo_label=tk.StringVar(value=self.data['company']['logo'] or 'Logo attuale incluso nel programma')
            ttk.Label(body,textvariable=self.logo_label).pack(anchor='w',pady=8)
            ttk.Button(body,text='Scegli logo PNG/JPG',command=self.choose_logo).pack(anchor='w')
            ttk.Button(body,text='Usa logo iniziale',command=self.clear_logo).pack(anchor='w',pady=8)
        else:
            self.flags={}
            for key,label in [('print_hourly_exit','Stampa automaticamente ticket uscita parcheggio orario'),('print_booking_exit','Stampa automaticamente ticket uscita prenotazioni')]:
                var=tk.BooleanVar(value=self.data[key]);self.flags[key]=var;ttk.Checkbutton(body,text=label,variable=var).pack(anchor='w',pady=8)
            ttk.Label(body,text='Se disattivata: totale visibile per 10 secondi, scanner sempre utilizzabile.\nLe condizioni tariffarie delle prenotazioni restano governate dal sito.',wraplength=800).pack(anchor='w',pady=8)
            ttk.Button(body,text='Anteprima ricevute e stampa di prova',command=self.preview).pack(anchor='w',pady=8)
        enable_wheel(canvas,body)
    def list_page(self,page,group):
        if group=='rates':
            self.grace=tk.BooleanVar(value=self.data['grace_enabled']);self.minutes=tk.StringVar(value=str(self.data['grace_minutes']))
            ttk.Checkbutton(page,text='Tolleranza dalla seconda ora',variable=self.grace).pack(anchor='w')
            row=ttk.Frame(page);row.pack(fill='x',pady=8);ttk.Label(row,text='Minuti di tolleranza:').pack(side='left');ttk.Spinbox(row,from_=0,to=59,textvariable=self.minutes,width=5).pack(side='left',padx=8)
            ttk.Label(page,text='La prima ora è sempre dovuta. Le soste già entrate conservano prezzo e tolleranza originali.',wraplength=850).pack(anchor='w',pady=8)
        else:ttk.Label(page,text='★ = predefinita. F9 apre targa facoltativa + convenzione già selezionata. Un solo elenco per tutte.',wraplength=850).pack(anchor='w',pady=8)
        # Reserve command rows before giving the table the remaining space.
        tools=ttk.Frame(page);tools.pack(side='bottom',fill='x',pady=8)
        style=ttk.Style(self)
        style.configure('Operating.TButton',font=('Segoe UI',12,'bold'),padding=(8,10),width=0)
        actions=[('Nuova tariffa' if group=='rates' else 'Nuova convenzione',lambda:self.edit_item(group)),('Modifica',lambda:self.edit_item(group,True)),('Attiva / disattiva',lambda:self.toggle(group))]
        if group=='conventions':actions.append(('★ Predefinita',self.star))
        else:actions.extend([('Sposta su',lambda:self.move_rate(-1)),('Sposta giù',lambda:self.move_rate(1))])
        for index,(title,callback) in enumerate(actions):
            ttk.Button(tools,text=title,command=callback,style='Operating.TButton').grid(row=index//3,column=index%3,sticky='ew',padx=4,pady=4)
        for column in range(3):tools.columnconfigure(column,weight=1,uniform='commands')
        table=ttk.Frame(page);table.pack(fill='both',expand=True)
        tree=ttk.Treeview(table,columns=('name','price','key','active'),show='headings',height=6)
        for key,label,width in [('name','Nome',320),('price','Prezzo / limite',190),('key','Tasto / predefinita',160),('active','Attiva',90)]:tree.heading(key,text=label);tree.column(key,width=width)
        bar=ttk.Scrollbar(table,orient='vertical',command=tree.yview);bar.pack(side='right',fill='y');tree.configure(yscrollcommand=bar.set)
        tree.pack(fill='both',expand=True);setattr(self,group+'_tree',tree)
        tree.bind('<Double-1>',lambda e:self.edit_item(group,True));self.redraw(group)
    def redraw(self,group):
        tree=getattr(self,group+'_tree');selected=tree.selection();tree.delete(*tree.get_children())
        for item in self.data[group]:
            tree.insert('','end',iid=item['id'],values=(item['name'],(('€ %.2f / ora'% (item['cents']/100)) if item['kind']=='hourly' else 'Importo fisso richiesto all’ingresso') if group=='rates' else str(item['minutes'])+' minuti',item['key'] if group=='rates' else '★' if item['id']==self.data['default_convention'] else '', 'Sì' if item['enabled'] else 'No'))
        if selected and tree.exists(selected[0]):tree.selection_set(selected[0]);tree.focus(selected[0]);tree.see(selected[0])
    def move_rate(self,direction):
        item=self.selected_item('rates')
        if item is None:return
        index=self.data['rates'].index(item);target=index+direction
        if 0<=target<len(self.data['rates']):
            self.data['rates'][index],self.data['rates'][target]=self.data['rates'][target],self.data['rates'][index]
            self.redraw('rates')
    def selected_item(self,group):
        selected=getattr(self,group+'_tree').selection();return next((r for r in self.data[group] if selected and r['id']==selected[0]),None)
    def toggle(self,group):
        item=self.selected_item(group)
        if item:item['enabled']=not item['enabled'];self.redraw(group)
    def star(self):
        item=self.selected_item('conventions')
        if item and item['enabled']:self.data['default_convention']=item['id'];self.redraw('conventions')
    def edit_item(self,group,existing=False):
        current=self.selected_item(group) if existing else None
        if existing and not current:return
        item=deepcopy(current) if current else dict(id='custom-'+uuid.uuid4().hex,name='',enabled=True,**(dict(cents=100,key='',kind='hourly') if group=='rates' else dict(minutes=90)))
        dialog=tk.Toplevel(self);dialog.title('Modifica tariffa' if group=='rates' else 'Modifica convenzione');dialog.transient(self);body=ttk.Frame(dialog,padding=20);body.pack(fill='both',expand=True)
        fields={}
        definitions=[('name','Nome',item['name'])]+([('amount','Prezzo € (per fisso: proposta; 0 = chiedi all’ingresso)',f"{item['cents']/100:.2f}"),('key','Tasto (F1 e F9 riservati)',item['key']),('kind','Tipo',item['kind'])] if group=='rates' else [('minutes','Soglia di evidenziazione (minuti)',item['minutes'])])
        for key,label,value in definitions:
            ttk.Label(body,text=label).pack(anchor='w');var=tk.StringVar(value=('Ora o frazione' if value=='hourly' else 'Importo fisso richiesto all’ingresso') if key=='kind' else str(value));fields[key]=var
            if key=='kind':widget=ttk.Combobox(body,textvariable=var,values=['Ora o frazione','Importo fisso richiesto all’ingresso'],state='readonly',width=38)
            elif key=='key':widget=ttk.Combobox(body,textvariable=var,values=['']+['F'+str(i) for i in [2,3,4,5,6,7,8,10,11,12]],state='readonly')
            else:widget=ttk.Entry(body,textvariable=var,font=('Segoe UI',16),width=36)
            widget.pack(fill='x',pady=6)
        error=tk.StringVar();ttk.Label(body,textvariable=error,foreground='red').pack(fill='x')
        def save():
            try:
                item['name']=fields['name'].get().strip()
                if not item['name']:raise ValueError('Inserisci il nome.')
                if group=='rates':
                    amount=Decimal(fields['amount'].get().replace(',','.'))
                    if not amount.is_finite() or amount<0 or amount!=amount.quantize(Decimal('.01')):raise ValueError('Importo non valido.')
                    item.update(cents=int(amount*100),key=fields['key'].get(),kind='hourly' if fields['kind'].get()=='Ora o frazione' else 'fixed')
                else:item['minutes']=int(fields['minutes'].get())
                if current:self.data[group]=[item if r['id']==item['id'] else r for r in self.data[group]]
                else:self.data[group].append(item)
                self.redraw(group);dialog.destroy();self.grab_set()
            except (ValueError,ArithmeticError) as e:error.set(str(e))
        ttk.Button(body,text='Salva voce',command=save).pack(fill='x',pady=10);dialog.protocol('WM_DELETE_WINDOW',lambda:(dialog.destroy(),self.grab_set()));dialog.grab_set()
    def choose_logo(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[('Logo','*.png *.jpg *.jpeg *.webp')])
        if path:self.logo_source=path;self.logo_label.set(path)
    def clear_logo(self):self.logo_source=None;self.data['company']['logo']='';self.logo_label.set('Logo iniziale del programma')
    def collect(self):
        value=deepcopy(self.data)
        for (group,key),widget in self.fields.items():value[group][key]=widget.get('1.0','end-1c').strip()
        for key,var in self.flags.items():value[key]=var.get()
        value['grace_enabled']=self.grace.get();value['grace_minutes']=int(self.minutes.get())
        value['local_bookings']=self.local.get();value.update(self.daily.collect())
        if self.logo_source:value['company']['logo']=store.install_logo(self.logo_source)
        return store.validate(value)
    def backup_page(self,page):
        ttk.Label(page,text='Importa/esporta solo personalizzazioni, tariffe e logo. Non include clienti, pagamenti, password o chiave del sito.',wraplength=850).pack(anchor='w',pady=12)
        for text,command in [('Esporta impostazioni',self.export),('Importa impostazioni',self.import_),('Ripristina valori iniziali',self.reset)]:ttk.Button(page,text=text,command=command).pack(fill='x',pady=8)
    def export(self):
        try:
            value=self.collect();path=filedialog.asksaveasfilename(parent=self,defaultextension='.json',initialfile='impostazioni-autorimessa.json')
            if path:store.export_file(path,value)
        except (ValueError,OSError) as e:self.error.set(str(e))
    def replace(self,value):
        self.data=store.validate(value);value=self.data;self.logo_source=None
        self.local.set(value['local_bookings']);self.daily.data=deepcopy(value['daily_rates']);self.daily.redraw()
        for key,var in self.daily.fields.items():var.set(str(value[key]) if key.endswith('minutes') else f'{value[key]/100:.2f}')
        self.toggle_local()
        for (group,key),widget in self.fields.items():widget.delete('1.0','end');widget.insert('1.0',value[group][key])
        for key,var in self.flags.items():var.set(value[key])
        self.grace.set(value['grace_enabled']);self.minutes.set(str(value['grace_minutes']));self.logo_label.set(value['company']['logo'] or 'Logo iniziale');self.redraw('rates');self.redraw('conventions')
    def import_(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[('Impostazioni JSON','*.json')])
        if path:
            try:self.replace(store.import_file(path))
            except (ValueError,OSError) as e:self.error.set(str(e))
    def reset(self):
        if messagebox.askyesno('Ripristina impostazioni','Ripristinare i valori iniziali? Clienti e soste non verranno cancellati. Le modifiche verranno applicate solo premendo Salva.',parent=self):self.replace(deepcopy(store.DEFAULTS))
    def preview(self):
        try:
            import receipt
            value=self.collect();sample=dict(code='OR-2026-TEST000001',name='Cliente di prova',plate='AB123CD',model='Veicolo',date_in='2026-12-04',time_in='10:00',date_out='2026-12-05',time_out='10:00',price=25,language='it',status='checkin',local_hourly=True,rate_cents=300,charged_hours=1)
            image=receipt.render(sample,settings=value)
            window=tk.Toplevel(self);window.title('Anteprima ingresso · 80 mm');window.transient(self)
            from PIL import ImageTk
            image.thumbnail((576,650));photo=ImageTk.PhotoImage(image);label=ttk.Label(window,image=photo);label.image=photo;label.pack()
            def print_preview():
                try:receipt.print_image(receipt.render(sample,settings=value),'Prova impostazioni')
                except (ValueError,OSError,RuntimeError) as e:messagebox.showerror('Stampa non riuscita',str(e),parent=window)
            ttk.Button(window,text='Stampa di prova',command=print_preview).pack(pady=8)
        except (ValueError,OSError) as e:self.error.set(str(e))
    def save(self):
        try:store.save(self.collect(),recover=self.recovery)
        except (ValueError,OSError) as e:self.error.set(str(e));return
        self.parent.completed=True;self.destroy();self.parent.close()
    def close(self):self.destroy();self.parent.grab_set()
