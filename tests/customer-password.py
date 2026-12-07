# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Local password persistence, safe setup/change and modal validation."""
from pathlib import Path
import tempfile,sys,types,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from customer_access import CustomerAccess,AccessDialog
with tempfile.TemporaryDirectory() as directory:
    store=CustomerAccess(directory)
    assert store.record() is None and not store.verify('anything')
    root=tk.Tk(); root.withdraw()
    app=types.SimpleNamespace(root=root,_editor=None)
    dialog=AccessDialog(app,store)
    dialog.fields['new'].insert(0,'test-password'); dialog.fields['confirm'].insert(0,'different')
    dialog.submit(); assert not dialog.granted and store.record() is None
    dialog.fields['confirm'].delete(0,'end'); dialog.fields['confirm'].insert(0,'test-password'); dialog.submit()
    assert dialog.granted and app._editor is None and store.verify('test-password')
    assert 'test-password' not in store.path.read_text() and not store.verify('incorrect')
    saved=store.path.read_bytes()
    try: store.set_password('another-password','incorrect')
    except ValueError: pass
    else: raise AssertionError('Wrong current password accepted')
    assert store.path.read_bytes()==saved
    store.set_password('another-password','test-password')
    assert CustomerAccess(directory).verify('another-password') and not store.verify('test-password')
    dialog=AccessDialog(app,store); dialog.fields['current'].insert(0,'wrong'); dialog.submit()
    assert not dialog.granted and app._editor==dialog
    dialog.close(); assert app._editor is None
    store.path.write_text('{invalid')
    try: store.verify('anything')
    except ValueError: pass
    else: raise AssertionError('Corrupt credentials must fail closed')
    root.destroy()
print('Password setup, mismatch, salted hash, persistence, rejected access, authenticated change and corrupt-file checks passed')
