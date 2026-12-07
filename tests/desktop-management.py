# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""UI widgets and local persistence with fake API; no network or printing."""
from pathlib import Path
import sys,types,tempfile,copy
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='unused',API_KEY='test',REFRESH_INTERVAL=30)
import tkinter as tk
import reception_app as ui
from hourly_store import HourlyStore
from customer_store import CustomerStore
from operator_layout import plain_function_key
from local_store import LocalArchive
from booking_editor import BookingEditor, normalized, changes_from
from unittest.mock import patch
authorization=patch('customer_access.ask_customer_access',return_value=True).start()

class API:
    def __init__(self,dispatch): self.edits=[]; self.creates=[]; self.rows=[]; self.advances=[]; self.reads=0
    def get_all(self,callback,error_callback): self.reads+=1; callback(copy.deepcopy(self.rows))
    def get_by_code(self,code,callback,error_callback): callback(next((copy.deepcopy(b) for b in self.rows if b['code']==code),None))
    def edit(self,id,changes,expected,callback,error_callback): self.edits.append((id,changes,expected))
    def create(self,data,callback,error_callback): self.creates.append(copy.deepcopy(data))
    def quote(self,data,callback,error_callback): callback(dict(price='25.00',price_details='1gg × €25/gg'))
    def advance(self,*args,**kwargs): self.advances.append(args)

b=dict(id=1,code='GP-2026-ABC123DE45',name='Test',email='test@example.invalid',phone='+390000000',plate='AB123CD',model='Test',note='Original',date_in='2026-11-15',time_in='10:00:00',date_out='2026-11-18',time_out='10:00:00',price='75.00',status='checkin',vehicle_type='piccola',parking_type='daily',language='it')
keys=[]
assert plain_function_key(types.SimpleNamespace(state=0),lambda:keys.append('F4'))=='break'
assert plain_function_key(types.SimpleNamespace(state=8),lambda:keys.append('NumLock+F4'))=='break'
assert plain_function_key(types.SimpleNamespace(state=0x20008),lambda:keys.append('Alt+F4')) is None
assert keys==['F4','NumLock+F4']
with tempfile.TemporaryDirectory() as directory:
    archive=LocalArchive('test',directory); archive.close(b['code'])
    assert LocalArchive('test',directory).contains(b['code'])
    assert not LocalArchive('other-site',directory).contains(b['code'])
    with patch('local_store.os.replace',side_effect=OSError('test write failure')):
        try: archive.close('SHOULD-NOT-ARCHIVE')
        except OSError: pass
        else: raise AssertionError('Expected disk failure')
    assert not archive.contains('SHOULD-NOT-ARCHIVE')
    assert not LocalArchive('test',directory).contains('SHOULD-NOT-ARCHIVE')
    root=tk.Tk(); root.withdraw()
    with patch.object(ui,'APIClient',API),patch.object(ui,'LocalArchive',lambda endpoint:LocalArchive('ui-test',directory)),patch('hourly_parking.HourlyStore',lambda *args:HourlyStore(directory)),patch('customer_ui.CustomerStore',lambda *args:CustomerStore(directory)):
        app=ui.BookingApp(root)
    assert app._section=='hourly' and app.hourly.winfo_manager()=='pack'
    assert int(app.nav_buttons['hourly'].grid_info()['column'])==0 and int(app.nav_buttons['bookings'].grid_info()['column'])==1
    assert app.hourly.filters.winfo_manager()=='pack' and not app.booking_filters.winfo_manager()
    app._show_section('bookings')
    with patch('customer_access.ask_customer_access',return_value=False) as denied:
        assert not app._show_section('customers') and app._section=='bookings'
        app.scan_entry.insert(0,'00001'); app._on_scan(advance=True)
        assert app._section=='bookings' and denied.call_count==2, 'Barcode cannot bypass password'
    with patch('customer_access.ask_customer_access',return_value=True) as access:
        app._show_section('customers'); app._show_section('customers')
        assert access.call_count==1
        app._show_section('hourly'); app._show_section('customers')
        assert access.call_count==2, 'Password required again after leaving the registry'
    app._show_section('bookings')
    assert app.action_frame.master==app.bookings_panel
    assert app.action_frame.pack_info()['side']=='bottom', 'Action bar reserved outside expanding list'
    assert app.view.get()=='active' and app.view_menu.current()==0
    popup=app.view_menu.tk.call('ttk::combobox::PopdownWindow',str(app.view_menu))
    popup_font=app.view_menu.tk.call(str(popup)+'.f.l','cget','-font')
    assert int(app.view_menu.tk.call('font','actual',popup_font,'-size'))>=20, 'Opened dropdown uses the large font too'
    assert int(app.view_menu.tk.call(str(popup)+'.f.l','cget','-selectborderwidth'))>=4
    assert str(app.nav_buttons['hourly']['text'])=='Parcheggio orario'
    for button,label,row,column in [(app.btn_arrivo,'Entrata',0,0),(app.btn_partenza,'Uscita',0,1),(app.btn_edit,'Dettagli / Modifica',0,2),(app.btn_reprint,'Ristampa',1,0),(app.btn_close,'Archivia',1,1),(app.btn_riporta,'Annulla Arrivo',1,2)]:
        assert str(button['text'])==label and int(button.grid_info()['row'])==row and int(button.grid_info()['column'])==column
    assert root.bind('<F1>') and all(root.bind('<'+key+'>') for key in ('F4','F5','F6','F7'))
    app._open_scan(); assert app.scan_bar.winfo_manager()=='pack'
    app._hide_scan(); assert app.scan_bar.winfo_manager()=='pack'
    app._show_section('hourly'); reads=app.api.reads; app._load_recent(); assert app.api.reads==reads
    app._show_section('customers')
    assert all(str(button['style'])=='Compact.Nav.TButton' for button in app.nav_buttons.values())
    assert root.bind('<F8>')
    app._show_section('bookings')
    sample_rows=[]
    for index,arrival,status,hour in [(11,'2026-11-17','confermata','08:00'),(12,'2026-11-16','confermata','08:00'),(13,'2026-11-16','checkin','19:00'),(14,'2026-11-16','checkin','10:00'),(15,'2026-11-18','checkin','10:00'),(16,'2026-11-16','confermata','07:00')]:
        sample_rows.append(dict(b,id=index,code=f'GP-2026-SORT{index:06d}',date_in=arrival,status=status,time_in=hour))
    app.api.rows=sample_rows; app._load_recent()
    assert app.tree.get_children()==('14','13','16','12','11','15'), 'Arrival date, then check-in priority, then time'
    sample_rows.append(dict(b,id=17,code='GP-2026-PAID000017',date_in='2026-11-01',status='pagato'))
    app._load_recent()
    assert app.tree.get_children()==('14','13','16','12','11','15','17'), 'Paid booking stays last even with earlier arrival'
    for booking in sample_rows: app.archive.close(booking['code'])
    app.view_menu.current(1); app._select_view()
    assert app.view.get()=='history' and app.tree.get_children()==('14','13','16','12','11','15','17'), 'Same sorting in historical view'
    app.view_menu.current(0); app._select_view()
    app.api.rows=[copy.deepcopy(b)]; app._load_recent(); root.update_idletasks()
    assert app.tree.get_children()==('1',)
    assert int(app.tree.tk.call('ttk::style','lookup','Treeview','-rowheight'))>=38
    app.current_booking=copy.deepcopy(b); app._render_detail()
    assert not hasattr(app,'notebook') and not hasattr(app,'cal')
    assert app.view_menu.master==app.booking_filters and app.filter.get()==''
    assert str(app.view_menu['font']).endswith('13') and str(app.calendar_button['text'])=='Calendario Prenotazioni'
    app._open_calendar(); calendar_window=app._calendar_window
    app._open_calendar(); assert app._calendar_window==calendar_window, 'Only one calendar window'
    calendar_window.close()
    assert app.btn_arrivo.winfo_reqheight()>=48
    app._edit_booking(); editor=app._editor
    editor.variables['time_out'].set('11:00')
    assert str(editor.price_entry['state'])=='disabled'
    editor.variables['time_out'].set('10:00')
    assert str(editor.price_entry['state'])=='normal'
    editor.variables['name'].set('Changed name'); editor.save()
    assert app.api.edits[0][1]=={'name':'Changed name'},app.api.edits
    assert app.api.edits[0][2]['status']=='checkin'
    editor.saving=False; editor.close()
    app._edit_booking(); editor=app._editor
    editor.variables['language'].set('English'); editor.save()
    assert app.api.edits[-1][1]=={'language':'en'}
    editor.saving=False; editor.close()
    app._new_booking(); new=app._editor
    assert 'parking_type' not in new.variables, 'No hourly booking selector in desktop form'
    for field,value in dict(name='New client',email='test@example.invalid',phone='+390000000',plate='CD456EF').items(): new.variables[field].set(value)
    new.variables['language'].set('English')
    new.save(); assert len(app.api.creates)==1 and 'price' not in app.api.creates[0]
    assert app.api.creates[0]['lang']=='en'
    assert app.api.creates[0]['parking_type']=='daily'
    from datetime import date
    assert (date.fromisoformat(app.api.creates[0]['date_out'])-date.fromisoformat(app.api.creates[0]['date_in'])).days==1
    assert len(app.api.creates[0]['request_key'])==36
    new.saving=False; new.close()
    app._new_booking(); no_email=app._editor
    for field,value in dict(name='No email client',phone='+390000000',plate='CD456EF').items(): no_email.variables[field].set(value)
    no_email.save(); assert len(app.api.creates)==2 and app.api.creates[-1]['email']==''
    no_email.saving=False; no_email.close()
    app.current_booking=copy.deepcopy(b)
    with patch.object(ui.messagebox,'askyesno',return_value=True): app._close_local()
    assert app.archive.contains(b['code']) and app.api.rows[0]['status']=='checkin'
    assert not app.tree.get_children() and not app.api.edits[-1][1].get('status')
    app.view.set('history'); app._change_view(); app.tree.selection_set('1'); app._on_tree_select(); app._render_detail(); root.update_idletasks()
    assert not app.action_frame.winfo_manager() and not app._can_act()
    app._edit_booking(); assert app._editor is None
    app.scan_entry.insert(0,b['code']); app._on_scan(advance=True)
    assert not app.api.advances, 'Archived scan must never change state'
    assert app.current_booking['status']=='checkin'
    app.filter.set('not present'); assert not app.tree.get_children() and app.current_booking is None
    # Cancel is read-only, including data typed in the modal.
    app.view.set('active'); app.filter.set(''); app._new_booking(); cancelled=app._editor
    cancelled.variables['name'].set('Do not save'); cancelled.close(); assert len(app.api.creates)==2
    app._show_section('bookings'); app._new_booking(); custom=app._editor
    custom.variables['vehicle_type'].set('Personalizzato')
    assert str(custom.price_entry['state'])=='normal'
    for key,value in dict(name='Custom guest',plate='ZZ123ZZ',model='Test',phone='',email='',price='42,50').items(): custom.variables[key].set(value)
    custom.save()
    assert app.api.creates[-1]['vehicle_type']=='personalizzato' and app.api.creates[-1]['price']=='42.50' and app.api.creates[-1]['phone']==''
    custom.saving=False; custom.close()
    root.destroy()
data=dict(name='Test',email='test@example.invalid',phone='123456',plate='AB123CD',model='',note='',date_in='15/11/2026',time_in='10:00',date_out='16/11/2026',time_out='10:00',price='12,50')
assert normalized(data)['price']=='12.50'
assert normalized(dict(data,email=''))['email']==''
for field,value in [('email','bad'),('phone','abc'),('date_in','31/02/2026'),('time_in','26:00'),('date_out','14/11/2026'),('price','NaN'),('price','1.001')]:
    try: normalized(dict(data,**{field:value}))
    except ValueError: pass
    else: raise AssertionError((field,value))
print('UI creation/edit/cancel, changed-only payload, archive persistence/isolation, read-only historical scans and validation passed')
