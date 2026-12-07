# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Role privacy, password choice, immutable attribution and scanner routing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,types,tkinter as tk,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='test')
from customer_store import CustomerStore
from customer_ui import CustomerSection,PaymentDialog
from customer_access import AccessDialog

def texts(widget):
    result=[]
    try: result.append(str(widget.cget('text')))
    except (tk.TclError,AttributeError): pass
    for child in widget.winfo_children(): result+=texts(child)
    return result

with TemporaryDirectory() as folder:
    store=CustomerStore(folder); store.add_operator('Gennaro'); store.add_operator('Andrea')
    person=store.operators()[1] if store.operators()[1]['name']=='Gennaro' else store.operators()[0]
    employee=dict(role='employee',id=person['id'],name=person['name'])
    customer=store.save(dict(name='Test Cliente',address='Via Test',mobile='3331234567',monthly_amount='123.45',billing_mode='calendar',starts_on='2026-01-01'),[dict(plate='AB123CD',model='Segreto')])
    root=tk.Tk(); root.withdraw()
    prints=[]
    app=types.SimpleNamespace(root=root,_editor=None,_scan_busy=False,_customer_actor=employee,notify=lambda *args:None,_print_booking=prints.append)
    section=CustomerSection(root,app,folder); section.selected=customer; section.refresh()
    assert not section.admin_tools.winfo_manager() and not section.admin_heading.winfo_manager()
    assert '123.45' not in section.title.get() and '€' not in section.title.get()
    detail=section.details.get('1.0','end'); assert 'AB123CD' not in detail and 'Segreto' not in detail and '123.45' not in detail
    assert not any('€' in value for value in texts(section.cards))
    section.edit_customer(); section.new_customer(); section.toggle_active(); section.export_card()
    assert app._editor is None
    period=store.periods(customer['id'],2026)[0]
    dialog=PaymentDialog(section,period); app._editor=dialog
    assert not any('€' in value or '123.45' in value for value in texts(dialog))
    with patch('customer_ui.messagebox.askyesno',return_value=True) as confirm: dialog.pay()
    assert '€' not in str(confirm.call_args)
    paid=store.periods(customer['id'],2026)[0]['payment']; assert paid['recorded_by']=='Gennaro' and paid['operator_id']==person['id']
    assert len(prints)==1 and prints[0]['recorded_by']=='Gennaro' and 'amount_cents' not in prints[0]
    assert prints[0]['recorded_at']==paid['recorded_at']
    import receipt
    from PIL import ImageDraw,ImageOps
    labels=[]; original_text=ImageDraw.ImageDraw.text
    def capture(self,xy,value,*args,**kwargs):
        labels.append(value); return original_text(self,xy,value,*args,**kwargs)
    with patch.object(ImageDraw.ImageDraw,'text',capture): image=receipt.render(prints[0])
    assert 'Test Cliente' in labels and 'Pagato: Gennaio 2026' in labels and 'Operatore: Gennaro' in labels
    assert any('Registrato: ' in value for value in labels) and not any('€' in value or '123.45' in value for value in labels)
    assert image.width==576 and image.height<600 and ImageOps.invert(image.crop((0,0,576,110)).convert('L')).getbbox()
    rolling=dict(prints[0],billing_mode='rolling',period_start='2026-01-15',period_end='2026-02-14',renewal_on=None)
    labels.clear()
    with patch.object(ImageDraw.ImageDraw,'text',capture): receipt.render(rolling)
    assert any('15/01/2026' in value for value in labels) and any('15/02/2026' in value for value in labels)
    repeat,changed=store.record_payment(customer['id'],period['start']); assert not changed and repeat['recorded_by']=='Gennaro'
    dialog=PaymentDialog(section,store.periods(customer['id'],2026)[0]); app._editor=dialog
    dialog.reprint(); assert len(prints)==2 and prints[0]==prints[1]
    app._printing=True; dialog.reprint(); assert len(prints)==2 and 'Stampa in corso' in dialog.error.get()
    app._printing=False
    assert 'Annulla pagamento' not in texts(dialog); dialog.undo(); assert store.periods(customer['id'],2026)[0]['payment']; dialog.close()
    app._customer_actor=dict(role='admin',name='Amministratore'); section.refresh()
    assert '123.45' in section.title.get() and any('Registrato da: Gennaro' in value for value in texts(section.cards))
    next_period=store.periods(customer['id'],2026)[1]
    payment,_=store.record_payment(customer['id'],next_period['start'],actor=app._customer_actor)
    assert payment['recorded_by']=='Amministratore'
    store.disable_operator(person['id']); assert store.periods(customer['id'],2026)[0]['payment']['recorded_by']=='Gennaro'
    try: store.record_payment(customer['id'],store.periods(customer['id'],2026)[2]['start'],actor=employee)
    except ValueError: pass
    else: raise AssertionError('Disabled operator accepted')
    section.access.set_password('test-password')
    access=AccessDialog(app,section.access)
    assert 'Andrea' in texts(access) and 'Gennaro' not in texts(access)
    access.employee(store.operators()[0]); assert access.granted and app._customer_actor['role']=='employee'
    access=AccessDialog(app,section.access); access.fields['current'].insert(0,'wrong'); access.submit(); assert not access.granted
    access.fields['current'].delete(0,'end'); access.fields['current'].insert(0,'test-password'); access.submit()
    assert access.granted and app._customer_actor['role']=='admin'
    section.manage_operators(); manager=app._editor
    manager.name.set('Test Operatore'); manager.add()
    assert any(person['name']=='Test Operatore' for person in store.operators())
    manager.close()
    with store.connect() as db:
        audit=json.loads(db.execute("SELECT payload FROM customer_audit WHERE action='payment_recorded' ORDER BY id LIMIT 1").fetchone()['payload'])
        assert audit['recorded_by']=='Gennaro'
    root.destroy()
print('Employee privacy, admin permissions, profile choice, operator audit, duplicate attribution and disabled profiles passed')
