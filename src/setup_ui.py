# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""First-run setup and administrator settings, with no bundled connection keys."""
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
import os,sqlite3,tempfile,zipfile
from contextlib import closing
from app_paths import data_dir,VERSION
from settings_store import load_connection,save_connection
from customer_access import CustomerAccess
import receipt

DEFAULT_URL=''

def export_backup(parent):
    destination=filedialog.asksaveasfilename(parent=parent,title='Salva backup dati',defaultextension='.zip',initialfile='AccostaCca-backup-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.zip',filetypes=[('Backup ZIP','*.zip')])
    if not destination: return
    try:
        with tempfile.TemporaryDirectory() as temporary:
            temporary=Path(temporary)
            with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
                for path in data_dir().iterdir():
                    if path.suffix=='.sqlite3':
                        snapshot=temporary/path.name
                        with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as source,closing(sqlite3.connect(snapshot)) as target: source.backup(target)
                        archive.write(snapshot,path.name)
                    elif path.suffix in ('.json','.jsonl','.png'): archive.write(path,path.name)
        messagebox.showinfo('Backup salvato','Backup salvato. Conservalo in un luogo sicuro.\nSu un altro PC dovrai inserire nuovamente la chiave del sito.',parent=parent)
    except (OSError,sqlite3.Error) as error: messagebox.showerror('Backup non riuscito',str(error),parent=parent)

class SetupDialog(tk.Toplevel):
    def __init__(self,root,authorized=False):
        super().__init__(root); self.root=root; self.authorized=authorized; self.completed=False
        self.access=CustomerAccess(); self.new_password=self.access.record() is None
        self.title('Accosta ccà · '+('Prima configurazione' if not authorized else 'Impostazioni'))
        if root.state()!='withdrawn': self.transient(root)
        width=760; height=min(850,self.winfo_screenheight()-100)
        self.geometry(f'{width}x{height}+{max(0,(self.winfo_screenwidth()-width)//2)}+30'); self.minsize(700,650)
        footer=ttk.Frame(self,padding=16); footer.pack(side='bottom',fill='x')
        self.error=tk.StringVar(); ttk.Label(footer,textvariable=self.error,foreground='#a32020',wraplength=710).pack(fill='x',pady=5)
        ttk.Button(footer,text='Annulla',command=self.close).pack(side='left')
        ttk.Button(footer,text='Salva e avvia' if not authorized else 'Salva e chiudi il programma',command=self.save).pack(side='right')
        outer=ttk.Frame(self); outer.pack(fill='both',expand=True)
        canvas=tk.Canvas(outer,highlightthickness=0); canvas.pack(side='left',fill='both',expand=True)
        scrollbar=ttk.Scrollbar(outer,orient='vertical',command=canvas.yview); scrollbar.pack(side='right',fill='y'); canvas.configure(yscrollcommand=scrollbar.set)
        body=ttk.Frame(canvas,padding=22); window=canvas.create_window(0,0,window=body,anchor='nw')
        body.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda event:canvas.itemconfigure(window,width=event.width))
        ttk.Label(body,text='Accosta ccà',font=('Segoe UI',25,'bold')).pack(anchor='w')
        ttk.Label(body,text='Configura il programma su questo PC. I dati resteranno salvati anche dopo gli aggiornamenti.',wraplength=680,font=('Segoe UI',13)).pack(anchor='w',pady=10)
        import operating_settings
        try:local_mode=operating_settings.load()['local_bookings']
        except ValueError:
            local_mode=False;self.error.set('Impostazioni operative da ripristinare: apri Modalità prenotazioni, tariffe e ricevute. Nessun valore è stato salvato automaticamente.')
        self.local=tk.BooleanVar(value=local_mode)
        ttk.Checkbutton(body,text='Prenotazioni locali (senza sito)',variable=self.local,command=self.toggle_online).pack(anchor='w',pady=8)
        ttk.Label(body,text='Tariffe giornaliere configurabili nelle impostazioni. Archivi locale e sito separati; cambio modalità al riavvio.',wraplength=680).pack(anchor='w')
        try: current=load_connection()
        except ValueError: current=dict(online_enabled=False,api_url='',api_key=''); self.error.set('Reinserisci il collegamento: quello salvato non è leggibile.')
        connection=ttk.LabelFrame(body,text='Prenotazioni dal sito',padding=14); connection.pack(fill='x',pady=10)
        self.enabled=tk.BooleanVar(value=current['online_enabled'])
        ttk.Checkbutton(connection,text='Attiva il collegamento al sito',variable=self.enabled,command=self.toggle_online).pack(anchor='w')
        ttk.Label(connection,text='Puoi configurarlo più tardi. Parcheggio orario, convenzioni e anagrafica funzionano anche senza collegamento al sito.',wraplength=640).pack(anchor='w',pady=8)
        self.url=tk.StringVar(value=current['api_url'] or DEFAULT_URL); self.key=tk.StringVar(value=current['api_key'])
        ttk.Label(connection,text='Indirizzo del collegamento').pack(anchor='w')
        self.url_entry=ttk.Entry(connection,textvariable=self.url,font=('Segoe UI',13)); self.url_entry.pack(fill='x',ipady=6,pady=5)
        ttk.Label(connection,text='Chiave API del sito').pack(anchor='w')
        self.key_entry=ttk.Entry(connection,textvariable=self.key,show='●',font=('Segoe UI',14)); self.key_entry.pack(fill='x',ipady=6,pady=5)
        self.password=None; self.confirm=None
        if not authorized:
            box=ttk.LabelFrame(body,text='Accesso amministratore',padding=14); box.pack(fill='x',pady=10)
            ttk.Label(box,text='Scegli una password di almeno 8 caratteri.' if self.new_password else 'Inserisci la password amministratore già impostata.').pack(anchor='w')
            self.password=ttk.Entry(box,show='●',font=('Segoe UI',18)); self.password.pack(fill='x',ipady=6,pady=6)
            if self.new_password:
                ttk.Label(box,text='Ripeti password').pack(anchor='w')
                self.confirm=ttk.Entry(box,show='●',font=('Segoe UI',18)); self.confirm.pack(fill='x',ipady=6,pady=6)
        printer_box=ttk.LabelFrame(body,text='Stampante termica',padding=14); printer_box.pack(fill='x',pady=10)
        try: names=receipt.printers()
        except OSError: names=[]
        self.printer=tk.StringVar(value=receipt.configured_printer() or 'Configura più tardi')
        ttk.Combobox(printer_box,textvariable=self.printer,values=['Configura più tardi']+names,state='readonly',font=('Segoe UI',14)).pack(fill='x',ipady=5)
        ttk.Label(printer_box,text='Collega la stampante USB e scegli il nome installato in Windows. Puoi cambiarlo dal pulsante Stampante.',wraplength=640).pack(anchor='w',pady=8)
        if authorized:
            from operating_ui import OperatingDialog
            ttk.Button(body,text='Modalità prenotazioni, tariffe e ricevute',command=lambda:OperatingDialog(self,authorized=True)).pack(fill='x',pady=12)
            ttk.Button(body,text='Salva un backup dei dati',command=lambda:export_backup(self)).pack(fill='x',pady=8)
            ttk.Button(body,text='Apri cartella dati',command=lambda:os.startfile(data_dir())).pack(fill='x',pady=8)
            ttk.Label(body,text=f'Versione {VERSION}\nDati: {data_dir()}',wraplength=680).pack(anchor='w',pady=10)
        self.toggle_online()
        from scroll_support import enable_wheel
        enable_wheel(canvas,body)
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda event:self.close()); self.grab_set()

    def toggle_online(self):
        for entry in (self.url_entry,self.key_entry): entry.configure(state='normal' if self.enabled.get() and not self.local.get() else 'disabled')

    def save(self):
        try:
            if not self.authorized:
                password=self.password.get()
                if self.new_password:
                    if password!=self.confirm.get(): raise ValueError('Le due password non coincidono.')
                    if len(password)<8 or not password.strip(): raise ValueError('Scegli una password di almeno 8 caratteri.')
                elif not self.access.verify(password): raise ValueError('Password amministratore non corretta.')
            # Local mode needs no website credentials; preserve any existing connection.
            if not self.local.get():save_connection(self.url.get(),self.key.get(),self.enabled.get())
            import operating_settings
            value=operating_settings.load()
            if value['local_bookings']!=self.local.get():
                value['local_bookings']=self.local.get();operating_settings.save(value)
            if self.new_password and not self.authorized: self.access.set_password(password)
            if self.printer.get()!='Configura più tardi': receipt.save_printer(self.printer.get())
            self.completed=True; self.close()
        except (ValueError,OSError) as error: self.error.set(str(error))

    def close(self): self.destroy()

def open_settings(app):
    if app._editor or app._scan_busy or app._printing: return
    password=simpledialog.askstring('Impostazioni','Password amministratore',show='●',parent=app.root)
    if password is None: return
    try: valid=app.customers.access.verify(password)
    except (ValueError,OSError) as error: app.notify(str(error),False); return
    if not valid: app.notify('Password amministratore non corretta.',False); return
    dialog=SetupDialog(app.root,authorized=True); app._editor=dialog
    app.root.wait_window(dialog); app._editor=None
    if dialog.completed:
        messagebox.showinfo('Impostazioni salvate','Riapri Accosta ccà dall’icona per applicare le impostazioni.',parent=app.root)
        app.root.destroy()
