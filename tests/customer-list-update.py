# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Customer-code sorting, exact visible-order XLSX export and overdue date boundaries."""
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date
from unittest.mock import patch
from xml.etree import ElementTree as ET
import sys,types,tkinter as tk,zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='',REFRESH_INTERVAL=30)
from customer_store import CustomerStore
from customer_ui import CustomerSection
from customer_export import save_customer_list
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
def workbook_rows(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for name in z.namelist():ET.fromstring(z.read(name))
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
        assert not sheet.findall('.//s:f',NS),'Never interpret user text as formulas'
        return [[cell.find('s:is/s:t',NS).text if cell.get('t')=='inlineStr' else cell.find('s:v',NS).text for cell in row] for row in sheet.findall('s:sheetData/s:row',NS)]
with TemporaryDirectory() as directory:
    store=CustomerStore(directory)
    def create(first,last='Test',mode='calendar',start='2026-11-01'):
        return store.save(dict(first_name=first,last_name=last,address='Via & Test',mobile='',monthly_amount='90',billing_mode=mode,starts_on=start,first_end_on='2026-12-25' if mode=='rolling' else '2026-11-30'),[dict(plate='AB123CD',model='Vettura')])
    customers=[create('Zeta'),create('Anna'),create('Èlia'),create('=Literal')]
    with store.connect() as db:db.execute('UPDATE customers SET code=? WHERE id=?',('100000',customers[-1]['id']))
    app=types.SimpleNamespace(root=None,_customer_actor=dict(role='admin',name='Amministratore'),_editor=None,notify=lambda *args:None)
    root=tk.Tk();root.withdraw();app.root=root
    section=CustomerSection(root,app,directory)
    assert section.tree.heading('code')['command']
    section.sort_by('code');assert [section.tree.item(i,'values')[0] for i in section.tree.get_children()]==['00001','00002','00003','100000']
    section.sort_by('code');assert [section.tree.item(i,'values')[0] for i in section.tree.get_children()]==['100000','00003','00002','00001']
    output=Path(directory)/'clients.xlsx'
    with patch('customer_ui.filedialog.asksaveasfilename',return_value=str(output)):section.export_list()
    exported=workbook_rows(output);assert [row[0] for row in exported[1:]]==['100000','00003','00002','00001']
    assert exported[1][1]=='=Literal' and exported[1][6]=='90.00' and exported[1][3]=='Via & Test'
    section.sort_by('first_name');section.query.set('anna')
    with patch('customer_ui.filedialog.asksaveasfilename',return_value=str(output)):section.export_list()
    assert [row[1] for row in workbook_rows(output)[1:]]==['Anna']
    old=output.read_bytes()
    with patch('customer_ui.filedialog.asksaveasfilename',return_value=''):section.export_list()
    assert output.read_bytes()==old
    app._customer_actor=dict(role='employee',name='Test',id=1);section.refresh()
    with patch('customer_ui.filedialog.asksaveasfilename') as dialog:
        section.export_list();dialog.assert_not_called()
    assert not section.admin_tools.winfo_manager()
    section.destroy();root.destroy()
with TemporaryDirectory() as directory:
    store=CustomerStore(directory)
    base=dict(first_name='Rinnovo',last_name='Oggi',address='Via Test',mobile='',monthly_amount='90',billing_mode='rolling',starts_on='2026-11-25',first_end_on='2026-12-25')
    customer=store.save(base,[dict(plate='AB123CD',model='Test')])
    assert not store.overdue(today=date(2026,11,24))
    assert not store.overdue(today=date(2026,11,25))
    assert next(p for p in store.periods(customer['id'],2026,today=date(2026,11,25)) if p['start']=='2026-11-25')['state']=='due'
    assert store.overdue(today=date(2026,11,26))[0]['periods'][0]['start']=='2026-11-25'
    store.record_payment(customer['id'],'2026-11-25',paid_on='2026-11-25',actor=dict(role='admin',name='Amministratore'))
    assert not store.overdue(today=date(2026,11,26))
    assert not store.overdue(today=date(2026,12,25))
    assert store.overdue(today=date(2026,12,26))[0]['periods'][0]['start']=='2026-12-25'
    calendar=store.save(dict(base,first_name='Calendario',billing_mode='calendar',starts_on='2026-12-01'),[dict(plate='CD456EF',model='Test')])
    assert not any(row['customer']['id']==calendar['id'] for row in store.overdue(today=date(2026,12,1)))
    assert any(row['customer']['id']==calendar['id'] for row in store.overdue(today=date(2026,12,2)))
print('Code sorting both directions, filtered visible-order Excel export, leading zeros, literal strings, permission/cancel guards and overdue today/tomorrow/payment boundaries passed.')
