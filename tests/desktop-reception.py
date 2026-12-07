# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Offline UI/API simulation; no network traffic, no physical printing."""
from pathlib import Path
import sys, types, json, copy, importlib.util
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'src'
sys.path.insert(0,str(D))
sys.modules['config']=types.SimpleNamespace(API_URL='https://unused.invalid', API_KEY='test')
import api, receipt, main
import operating_settings as settings
configured=settings.load();configured['company'].update(address='Via Test, 1',phones='0123456789',qr_url='https://example.org/services');settings.save(configured)

assert api.extract_code('https://garage.local/prenotazione/?code=GP-2026-ABC123DE45&lang=it') == 'GP-2026-ABC123DE45'
assert api.extract_code('GP-2026-ABC123DE45\r\n') == 'GP-2026-ABC123DE45'
assert api.extract_code("GP'2026'0OVQJMBQ01\\") == 'GP-2026-0OVQJMBQ01'
assert api.extract_code("GP'2026'0OVQJMBQ01\r\n") == 'GP-2026-0OVQJMBQ01'
assert api.extract_code("gp’2026’0ovqjmbq01") == 'GP-2026-0OVQJMBQ01'
assert api.extract_code("GP-2026-0OVQJMBQ01\\") == 'GP-2026-0OVQJMBQ01'
assert api.extract_code("GP'2026'0OVQJMBQ01\\extra") == "GP'2026'0OVQJMBQ01\\EXTRA"
assert api.extract_code("\\GP'2026'KODTMC4PWZ\\") == 'GP-2026-KODTMC4PWZ'
assert api.extract_code("\\OR'2026'ABC123DE45\\") == 'OR-2026-ABC123DE45'
assert api.API_URL == 'https://unused.invalid'
class Entry:
    value=''
    def get(self): return self.value
    def delete(self,*args): self.value=''
    def insert(self,index,value): self.value=value
    def focus_set(self): pass
class API:
    status='confermata'
    changes=0
    def checkout_preview(self,id,callback,error_callback,effective_at=None):callback(dict(price='30.00',planned_price='30.00'))
    def checkout(self,id,quote,callback,error_callback):self.advance(id,'checkin',callback,error_callback)
    def get_by_code(self,code,callback,error_callback): callback(dict(id=1,code=code,status=self.status))
    def advance(self,id,expected_status,callback,error_callback):
        assert expected_status == self.status
        self.status={'confermata':'checkin','checkin':'pagato'}[self.status]; self.changes+=1
        callback(dict(id=id,code='GP-2026-ABC123DE45',status=self.status,price=3))
app=main.BookingApp.__new__(main.BookingApp)
app.api=API(); app.scan_entry=Entry(); app._scan_busy=False; app._last_scan=(None,0)
class Variable:
    def __init__(self,value='active'): self.value=value
    def set(self,value): self.value=value
    def get(self): return self.value
app._editor=None; app.view=Variable(); app.filter=Variable(''); app._revision=0
app.archive=types.SimpleNamespace(contains=lambda code:False)
app.all_bookings=[]; app.notify=lambda *a,**k:None
app._update_buttons=lambda:None; app._render_list=lambda:None; app._flash_row=lambda *a:None
app._render_detail=lambda:None; app._load_recent=lambda:None; app._set_actions_disabled=lambda:None
app._show_detail=lambda *a,**k:None
printed=[]; app._print_booking=lambda booking:printed.append(booking['status'])
def scan(advance):
    app.scan_entry.value='GP-2026-ABC123DE45'; app._on_scan(advance=advance)
scan(False); assert app.api.changes==0, 'Search is read-only'
scan(True); assert app.api.status=='checkin' and printed==['checkin']
scan(True); assert app.api.changes==1, 'Duplicate scanner input ignored'
app._last_scan=(None,0); scan(True); assert app.api.status=='pagato' and printed==['checkin','pagato']
app._last_scan=(None,0); scan(True); assert app.api.changes==2, 'Paid booking cannot advance'
from hourly_parking import HourlyParking
hourly=HourlyParking.__new__(HourlyParking); hourly.app=app; hourly.scan_entry=Entry()
sections=[]
app._show_section=lambda section: sections.append(section) or True
app.api.status='confermata'; app._last_scan=(None,0)
hourly.scan_entry.value="GP'2026'ABC123DE45\\"
hourly.scan(advance=False)
assert sections[-1]=='bookings' and app.api.changes==2, 'Hourly search routes bookings without changing status'
hourly.scan_entry.value='GP-2026-ABC123DE45'; hourly.scan()
assert app.api.status=='checkin' and app.api.changes==3, 'Hourly scanner registers booking arrival'
app._last_scan=(None,0)
hourly.scan_entry.value='GP-2026-ABC123DE45'; hourly.scan()
assert app.api.status=='pagato' and app.api.changes==4, 'Hourly scanner registers booking departure'
app._scan_busy=True; hourly.scan_entry.value='GP-2026-ABC123DE45'; hourly.scan()
assert app.api.changes==4, 'Busy scan cannot submit another transition'
app._scan_busy=False
b=dict(code='GP-2026-ABC123DE45',name='Mario Rossi',plate='AB123CD',model='Fiat Panda',date_in='2026-11-16',time_in='10:15:00',date_out='2026-11-18',time_out='13:30:00',status='checkin',price=59,price_details='2gg × €25/gg + 3h extra')
for status,name in [('checkin','ingresso'),('pagato','uscita')]:
    b['status']=status; image=receipt.render(b)
    assert image.width==576 and image.height<2400
    raw=receipt.escpos(image)
    assert raw[:2]==b'\x1b@' and raw[-3:]==b'\x1dV\x00'
    image.convert('L').point(lambda p: 0 if p<160 else 255,'1').save(D/f'anteprima-{name}.png')
try:
    import zxingcpp
except ImportError:
    pass
else:
    from PIL import Image
    decoded={result.text for result in zxingcpp.read_barcodes(Image.open(D/'anteprima-ingresso.png'))}
    assert b['code'] in decoded and 'https://example.org/services' in decoded, decoded
    print('Independent decoder verified booking barcode and Linktree QR')
patterns=json.loads((D/'barcode-code39.json').read_text())
assert len(set(patterns.values()))==44, 'All barcode symbols unique'
assert all(len(p)==9 and p.count('w')==3 for p in patterns.values())
print('Desktop scan transitions, duplicate handling, read-only search and 80 mm receipt checks passed')
