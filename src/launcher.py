# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Windowed production entry point. Setup runs before connection modules import."""
import os,sys,json,ctypes,hashlib,traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from app_paths import data_dir,resource_dir,VERSION

def configure_root(root):
    root.title('Accosta ccà')
    style=ttk.Style(root); style.theme_use('clam')
    style.configure('.',font=('Segoe UI',14)); style.configure('TButton',padding=(14,12),font=('Segoe UI',14,'bold'))
    try: root.iconbitmap(str(resource_dir()/'garage.ico'))
    except tk.TclError: pass

def startup():
    # Windowed Python has no console; legacy status prints must stay harmless.
    if sys.stdout is None: sys.stdout=open(os.devnull,'w')
    if sys.stderr is None: sys.stderr=open(os.devnull,'w')
    root=tk.Tk(); root.withdraw(); configure_root(root)
    def exception(type_,value,tb):
        try:
            (data_dir()/'diagnostica.txt').write_text(type_.__name__+'\n'+''.join(traceback.format_tb(tb)),encoding='utf-8')
        except OSError: pass
        messagebox.showerror('Accosta ccà','Si è verificato un errore. Chiudi e riapri il programma. I dati già registrati restano salvati.',parent=root)
    root.report_callback_exception=exception
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p]; kernel.CreateMutexW.restype=ctypes.c_void_p
    kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    scope=hashlib.sha256(str(data_dir()).encode()).hexdigest()[:16]
    mutex=kernel.CreateMutexW(None,False,'Local\\AccostaCca-'+scope)
    if not mutex: raise OSError('Impossibile avviare il programma.')
    if ctypes.get_last_error()==183:
        messagebox.showinfo('Accosta ccà','Il programma è già aperto. Usa la finestra già in esecuzione.',parent=root)
        kernel.CloseHandle(mutex); root.destroy(); return
    try:
        from customer_access import CustomerAccess
        from settings_store import load_connection
        from setup_ui import SetupDialog
        needs_setup=not (data_dir()/'connessione.json').exists() or CustomerAccess().record() is None
        try: load_connection()
        except ValueError: needs_setup=True
        if needs_setup:
            dialog=SetupDialog(root); root.wait_window(dialog)
            if not dialog.completed: root.destroy(); return
        import operating_settings
        try:operating_settings.load()
        except ValueError as error:
            from tkinter import simpledialog
            messagebox.showerror('Ripristino impostazioni necessario',str(error)+'\nAccedi come amministratore e apri Tariffe, convenzioni, azienda e ricevute per importare un backup.',parent=root)
            password=simpledialog.askstring('Ripristino impostazioni','Password amministratore',show='●',parent=root)
            if password is None or not CustomerAccess().verify(password):root.destroy();return
            recovery=SetupDialog(root,authorized=True);root.wait_window(recovery)
            try:operating_settings.load()
            except ValueError:root.destroy();return
        from reception_app import BookingApp
        root.deiconify(); app=BookingApp(root)
        root.mainloop()
    except Exception as error:
        exception(type(error),error,error.__traceback__)
        try: root.destroy()
        except tk.TclError: pass
    finally: kernel.CloseHandle(mutex)

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--verifica-pacchetto':
        from package_check import run
        raise SystemExit(run(sys.argv[2]))
    startup()
