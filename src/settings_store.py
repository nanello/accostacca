# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Connection settings protected for the current Windows user with DPAPI."""
import base64,ctypes,json,os,tempfile
from ctypes import wintypes
from urllib.parse import urlsplit
from app_paths import data_dir

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]

def crypt(value,decrypt=False):
    buffer=ctypes.create_string_buffer(value)
    source=Blob(len(value),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte))); target=Blob()
    library=ctypes.WinDLL('crypt32',use_last_error=True)
    function=library.CryptUnprotectData if decrypt else library.CryptProtectData
    function.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    function.restype=wintypes.BOOL
    if not function(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target)):
        raise ValueError('La chiave salvata non è leggibile da questo account Windows. Inseriscila di nuovo.')
    try: return ctypes.string_at(target.data,target.size)
    finally:
        kernel=ctypes.WinDLL('kernel32'); kernel.LocalFree.argtypes=[ctypes.c_void_p]; kernel.LocalFree(target.data)

def atomic_json(path,value):
    descriptor,temporary=tempfile.mkstemp(prefix=path.stem+'-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(descriptor,'w',encoding='utf-8') as output:
            json.dump(value,output,ensure_ascii=False,indent=2); output.flush(); os.fsync(output.fileno())
        os.replace(temporary,path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)

def validate_connection(url,key):
    parts=urlsplit(url)
    if parts.scheme!='https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or not parts.path.endswith('/api-prenotazioni.php'):
        raise ValueError('Inserisci l’indirizzo HTTPS completo che termina con /api-prenotazioni.php.')
    if not key or len(key)>2048 or not key.isascii() or any(ord(c)<33 or ord(c)>126 for c in key):
        raise ValueError('Inserisci la chiave API fornita per il sito, senza spazi.')

def save_connection(url='',key='',enabled=False):
    url=url.strip(); key=key.strip()
    if enabled: validate_connection(url,key)
    value=dict(version=1,online_enabled=bool(enabled),api_url=url if enabled else '',api_key_protected=base64.b64encode(crypt(key.encode())).decode() if enabled else '')
    atomic_json(data_dir()/'connessione.json',value)

def load_connection():
    path=data_dir()/'connessione.json'
    if not path.exists(): return dict(online_enabled=False,api_url='',api_key='')
    try:
        value=json.loads(path.read_text(encoding='utf-8'))
        if value['version']!=1 or not isinstance(value['online_enabled'],bool): raise ValueError()
        if not value['online_enabled']: return dict(online_enabled=False,api_url='',api_key='')
        key=crypt(base64.b64decode(value['api_key_protected'],validate=True),True).decode('utf-8')
        validate_connection(value['api_url'],key)
        return dict(online_enabled=True,api_url=value['api_url'],api_key=key)
    except (ValueError,KeyError,TypeError,UnicodeError) as error:
        raise ValueError('Configurazione del collegamento non valida. Apri Impostazioni e inserisci di nuovo il collegamento.') from error
