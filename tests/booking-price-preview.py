# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Preview responses cannot overwrite changed dates or a fixed custom price."""
from pathlib import Path
import sys,types,tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='',API_KEY='')
from booking_editor import BookingEditor
class API:
    def __init__(self): self.requests=[]; self.creates=[]
    def quote(self,data,callback,error_callback): self.requests.append((data,callback,error_callback))
    def create(self,*args,**kwargs): self.creates.append(args)
root=tk.Tk(); root.withdraw(); api=API()
app=types.SimpleNamespace(root=root,api=api,_editor=None,_update_buttons=lambda:None,_focus_scanner=lambda:None,notify=lambda *args:None)
editor=BookingEditor(app); app._editor=editor
editor._request_quote(); old=api.requests[-1]
assert set(old[0])=={'vehicle_type','parking_type','date_in','time_in','date_out','time_out'}
editor.variables['time_out'].set('12:30'); editor._request_quote(); current=api.requests[-1]
old[1](dict(price='25.00',price_details='Old'))
assert editor._quote_ready is None and '25,00' not in editor.quote_total.get()
editor.save(); assert not api.creates, 'Cannot create before showing the current total'
current[1](dict(price='28.00',price_details='1gg + 1h extra'))
assert editor._quote_ready==editor._quote_signature() and '28,00' in editor.quote_total.get()
assert editor.variables['price'].get()=='28.00'
editor.variables['vehicle_type'].set('Personalizzato'); assert editor.variables['price'].get()==''
editor.variables['price'].set('123,45'); editor.variables['time_out'].set('13:30')
assert '123,45' in editor.quote_total.get() and editor.variables['price'].get()=='123,45'
current[1](dict(price='99.00',price_details='Outdated'))
assert editor.variables['price'].get()=='123,45'
editor.variables['vehicle_type'].set('Auto medie e grandi'); editor._request_quote(); pending=api.requests[-1]
pending[2]('Connessione assente'); assert editor._quote_ready is None and 'non disponibile' in editor.quote_total.get()
editor._request_quote(); pending=api.requests[-1]; editor.close()
pending[1](dict(price='30.00',price_details='1gg'))
root.destroy()
print('Debounced previews, stale responses, fixed-price preservation, unavailable quote and closed-window callbacks passed')
