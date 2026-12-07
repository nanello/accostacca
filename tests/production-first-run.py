# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Clean source startup: setup precedes connection imports, and data stay outside app."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,sys,tkinter as tk,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
with TemporaryDirectory() as temporary:
    os.environ['ACCOSTA_DATA_DIR']=temporary
    from setup_ui import SetupDialog
    assert 'api' not in sys.modules and 'config' not in sys.modules, 'Settings cannot be cached before the first save'
    root=tk.Tk(); root.withdraw()
    dialog=SetupDialog(root)
    dialog.enabled.set(True); dialog.toggle_online()
    dialog.url.set('https://example.invalid/api-prenotazioni.php'); dialog.key.set('fake-production-test-key')
    dialog.password.insert(0,'test-password'); dialog.confirm.insert(0,'test-password'); dialog.save()
    assert dialog.completed
    import api
    assert api.API_URL=='https://example.invalid/api-prenotazioni.php' and api.API_KEY=='fake-production-test-key'
    assert 'fake-production-test-key' not in (Path(temporary)/'connessione.json').read_text()
    from hourly_store import HourlyStore
    from customer_store import CustomerStore
    from convention_store import ConventionStore
    from customer_access import CustomerAccess
    from local_store import LocalArchive
    import receipt
    stores=(HourlyStore(),CustomerStore(),ConventionStore(),LocalArchive(api.API_URL),CustomerAccess())
    assert all(store.path.parent==Path(temporary) for store in stores)
    assert receipt.SETTINGS.parent==Path(temporary)
    assert CustomerAccess().verify('test-password')
    assert not HourlyStore().rows() and not CustomerStore().rows() and not ConventionStore().rows()
    assert not CustomerStore().operators()
    # A program update does not replace the separate data directory.
    row=HourlyStore().enter('AB123CD','piccola',now=100000)
    assert HourlyStore().get(row['code'])==row
    assert CustomerAccess().verify('test-password')
    root.destroy()
print('First setup before imports, encrypted key, correct configured endpoint, empty new databases, data paths and persistence passed')
