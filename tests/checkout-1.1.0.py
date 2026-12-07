# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from datetime import datetime
import sys,os,types,tkinter as tk
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='',REFRESH_INTERVAL=3600)
with TemporaryDirectory() as temporary:
 os.environ['ACCOSTA_DATA_DIR']=temporary
 from reception_app import BookingApp
 from booking_checkout import Checkout
 import operating_settings
 root=tk.Tk();root.withdraw();app=BookingApp(root)
 booking=dict(id=1,code='GP-2026-TEST000001',name='Test',plate='AB123CD',model='FORD FOCUS',status='checkin',date_in='2026-11-01',time_in='10:00:00',date_out='2026-11-30',time_out='10:00:00',price='725.00',language='it')
 class API:
  def __init__(self):self.closes=[];self.hold=False;self.callbacks=[];self.match=False
  def checkout_preview(self,id,callback,error_callback,effective_at=None):
   at=effective_at or '2026-12-01T10:00:00';price='725.00' if self.match or at.startswith('2026-11-30') else '750.00'
   quote=dict(booking=dict(booking),effective_at=at,price=price,planned_price='725.00',price_details='Test',signature='a'*64)
   if self.hold:self.callbacks.append((callback,quote))
   else:callback(quote)
  def checkout(self,id,quote,callback,error_callback):
   self.closes.append(dict(quote));callback(dict(booking,status='pagato',date_out=quote['effective_at'][:10],time_out=quote['effective_at'][11:16],paid_at=quote['effective_at'],price=quote['price']))
 app.api=API();app.all_bookings=[dict(booking)];printed=[];app._print_booking=lambda b:printed.append(b)
 app._advance_booking(dict(booking));controller=app._checkout
 assert controller.dialog and app._editor and not app.api.closes and app._scan_busy
 controller.buttons[1].invoke();controller.day.set('30/11/2026');controller.clock.set('10:00')
 assert controller.quote is None;controller.accept();assert not app.api.closes
 controller.recalculate();assert controller.quote['price']=='725.00';controller.accept()
 assert len(app.api.closes)==1 and app.api.closes[0]['effective_at'].startswith('2026-11-30') and len(printed)==1
 assert not app._scan_busy and app._editor is None and app.current_booking['price']=='725.00'
 assert app.tree.item('1','values')[2]=='FORD FOCUS · AB123CD'
 assert app.tree.item('1','tags')==('pagato',) and app.tree.selection()==('1',)
 assert dict(__import__('tkinter').ttk.Style(root).map('Booking.Treeview'))['background'][0][-1]=='#6b3030'
 app._advance_booking(dict(booking));app._checkout.cancel();assert len(app.api.closes)==1 and app._editor is None and not app._scan_busy
 app._advance_booking(dict(booking));c=app._checkout;c.buttons[1].invoke();app.api.hold=True;c.day.set('29/11/2026');c.recalculate();old=app.api.callbacks[-1];c.day.set('30/11/2026');old[0](old[1]);assert c.quote is None;c.cancel();app.api.hold=False
 app.api.match=True;app._advance_booking(dict(booking));assert len(app.api.closes)==2 and app._editor is None
 def failed_commit(id,quote,callback,error_callback):error_callback('Timeout: verificare lo stato prima di riprovare')
 normal=app.api.checkout;app.api.checkout=failed_commit
 with patch('reception_app.messagebox.showerror') as error:
  app._advance_booking(dict(booking));assert not app._scan_busy and app._editor is None;error.assert_called_once()
 app.api.checkout=normal
 config=operating_settings.load();config['print_booking_exit']=False;operating_settings.save(config)
 app._advance_booking(dict(booking));assert len(printed)==2 and app._payment_notice.winfo_exists() and app._editor is None and not app._scan_busy and root.grab_current() is None
 # Scanner is unblocked, and the notice has a 10-second timer without grabbing focus.
 notice=app._payment_notice;root.after(10200,root.quit);root.mainloop();assert not notice.winfo_exists() and app._editor is None and not app._scan_busy
 root.destroy()
print('Checkout UI: compare before paid, choose/correct/requote, stale quote guard, cancel, equal total automatic close, selected state colour, combined model/plate and no-print notification passed.')
