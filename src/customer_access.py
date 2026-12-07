# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local password gate for customer records; only a salted hash is stored."""
from pathlib import Path
from app_paths import data_dir
import os,json,hashlib,hmac,secrets,tempfile
import tkinter as tk
from tkinter import ttk

class CustomerAccess:
    def __init__(self,directory=None): self.path=(Path(directory) if directory is not None else data_dir())/'anagrafica-accesso.json'

    def record(self):
        try: data=json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError: return None
        except (ValueError,UnicodeError): raise ValueError('Configurazione della password non valida. Ripristina anagrafica-accesso.json dal backup.') from None
        try:
            if data['algorithm']!='pbkdf2_sha256' or data['iterations']!=600000 or len(bytes.fromhex(data['salt']))!=16 or len(bytes.fromhex(data['hash']))!=32: raise ValueError()
        except (ValueError,KeyError,TypeError): raise ValueError('Configurazione della password non valida. Ripristina anagrafica-accesso.json dal backup.') from None
        return data

    def verify(self,password):
        data=self.record()
        if not data: return False
        candidate=hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),bytes.fromhex(data['salt']),data['iterations']).hex()
        return hmac.compare_digest(candidate,data['hash'])

    def set_password(self,password,previous=None):
        if len(password)<8 or not password.strip(): raise ValueError('Scegli una password di almeno 8 caratteri.')
        existing=self.record()
        if existing and (previous is None or not self.verify(previous)): raise ValueError('La password attuale non è corretta.')
        salt=secrets.token_bytes(16)
        data=dict(algorithm='pbkdf2_sha256',iterations=600000,salt=salt.hex(),hash=hashlib.pbkdf2_hmac('sha256',password.encode('utf-8'),salt,600000).hex())
        if not existing:
            with self.path.open('x',encoding='utf-8') as output: json.dump(data,output); output.flush(); os.fsync(output.fileno())
        else:
            descriptor,path=tempfile.mkstemp(prefix='anagrafica-accesso-',suffix='.tmp',dir=self.path.parent)
            try:
                with os.fdopen(descriptor,'w',encoding='utf-8') as output: json.dump(data,output); output.flush(); os.fsync(output.fileno())
                os.replace(path,self.path)
            finally:
                if os.path.exists(path): os.unlink(path)

class AccessDialog(tk.Toplevel):
    def __init__(self,app,store,change=False):
        setup=store.record() is None
        super().__init__(app.root); self.app=app; self.store=store; self.change=change; self.granted=False
        self.setup=setup; self.title('Password Anagrafica Clienti'); self.transient(app.root)
        self.resizable(False,False); app._editor=self
        body=ttk.Frame(self,padding=24); body.pack(fill='both',expand=True)
        title='Imposta la password dell’anagrafica' if self.setup else 'Cambia password' if change else 'Accedi all’anagrafica clienti'
        ttk.Label(body,text=title,font=('Segoe UI',19,'bold')).pack(anchor='w',pady=(0,14))
        if not change and not setup:
            from customer_store import CustomerStore
            operators=CustomerStore(store.path.parent).operators()
            if operators:
                ttk.Label(body,text='Dipendenti · scegli il tuo nome',font=('Segoe UI',15,'bold')).pack(anchor='w',pady=8)
                profiles=ttk.Frame(body); profiles.pack(fill='x')
                for index,operator in enumerate(operators):
                    ttk.Button(profiles,text=operator['name'],command=lambda person=operator:self.employee(person)).grid(row=index//3,column=index%3,sticky='ew',padx=4,pady=5,ipady=8)
                for column in range(3): profiles.columnconfigure(column,weight=1)
                ttk.Separator(body).pack(fill='x',pady=15)
            ttk.Label(body,text='Amministratore · inserisci la password',font=('Segoe UI',15,'bold')).pack(anchor='w')
        self.fields={}
        choices=[('current','Password attuale' if change else 'Password')] if not self.setup else []
        if self.setup or change: choices += [('new','Nuova password · almeno 8 caratteri'),('confirm','Ripeti la nuova password')]
        first=None
        for key,label in choices:
            ttk.Label(body,text=label).pack(anchor='w',pady=(8,3))
            field=ttk.Entry(body,show='●',font=('Segoe UI',19),width=35); field.pack(fill='x',ipady=6)
            self.fields[key]=field
            if first is None: first=field
            field.bind('<Return>',self.submit)
        self.error=tk.StringVar(); ttk.Label(body,textvariable=self.error,foreground='#a32020',wraplength=560).pack(fill='x',pady=10)
        buttons=ttk.Frame(body); buttons.pack(fill='x',pady=8)
        ttk.Button(buttons,text='Annulla',command=self.close).pack(side='left')
        self.submit_button=ttk.Button(buttons,text='Salva password' if self.setup or change else 'Accedi',command=self.submit); self.submit_button.pack(side='right')
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda e:self.close())
        self.grab_set(); first.focus_set()

    def close(self): self.app._editor=None; self.destroy()

    def employee(self,operator):
        self.app._customer_actor=dict(role='employee',id=operator['id'],name=operator['name'])
        self.granted=True; self.close()

    def submit(self,event=None):
        current=self.fields['current'].get() if 'current' in self.fields else None
        try:
            if self.setup or self.change:
                password=self.fields['new'].get()
                if password!=self.fields['confirm'].get(): raise ValueError('Le due password non coincidono.')
                self.store.set_password(password,current)
            elif not self.store.verify(current): raise ValueError('Password non corretta.')
        except (ValueError,OSError) as exc:
            self.error.set(str(exc)); return
        if not self.change: self.app._customer_actor=dict(role='admin',name='Amministratore')
        self.granted=True; self.close()

def ask_customer_access(app,store,change=False):
    try: dialog=AccessDialog(app,store,change)
    except (ValueError,OSError) as exc: app.notify(str(exc),False); return False
    app.root.wait_window(dialog)
    return dialog.granted
