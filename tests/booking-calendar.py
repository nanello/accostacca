# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Overlaps retain each booking status; calendar is read-only and unfiltered."""
from pathlib import Path
from datetime import date
import tkinter as tk
import types,sys,copy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from booking_calendar import BookingCalendar,bookings_on,FilterEntry
base=dict(name='Test',plate='AB123CD',model='Test',price='42.50',date_in='2026-10-31',date_out='2026-11-18',time_in='10:00',time_out='12:00')
rows=[dict(base,id=i,code=f'GP-2026-TEST{i:06d}',status=status) for i,status in enumerate(('confermata','checkin','pagato'),1)]
rows.append(dict(base,id=4,code='CANCELLED',status='cancellata',date_in='2026-11-18'))
rows.append(dict(base,id=5,code='INVALID',status='checkin',date_in='invalid'))
assert len(bookings_on(rows,date(2026,10,31)))==3
assert len(bookings_on(rows,date(2026,11,18)))==4
assert not bookings_on(rows,date(2026,11,19))
class API:
    def get_all(self,callback,error_callback): callback(copy.deepcopy(rows))
root=tk.Tk(); root.withdraw()
app=types.SimpleNamespace(root=root,all_bookings=[],_revision=0,api=API(),_fmt_datetime=lambda d,t:f'{d} {t}')
window=BookingCalendar(app); window.month=date(2026,11,1); window.day=date(2026,11,17); window.render()
assert window.cells[date(2026,11,17)]==dict(confermata=1,checkin=1,pagato=1,cancellata=0)
assert len(window.tree.get_children())==3
window.select_day(date(2026,11,18)); assert len(window.tree.get_children())==4
window.tree.selection_set('2'); window.show_booking(); assert rows[1]['code'] in window.detail.get('1.0','end')
assert window.focus_id=='2' and window.tree.get_children()==('2',)
assert window.cells[date(2026,11,17)]==dict(confermata=0,checkin=1,pagato=0,cancellata=0)
assert window.day_colors[date(2026,11,17)]=='#17603b'
assert window.day_colors[date(2026,11,19)]=='white'
assert rows[1]['status']=='checkin', 'Consulting never advances state'
window.move(1); assert window.month==date(2026,12,1)
window.move(-1); assert window.month==date(2026,11,1)
assert window.focus_id=='2', 'Month navigation preserves the selected booking'
for status,color in [('confermata','#174e78'),('pagato','#a32626'),('checkin','#17603b')]:
    next(b for b in window.rows if b['id']==2)['status']=status
    window.render()
    assert window.day_colors[date(2026,11,17)]==color
window.show_all(); window.select_day(date(2026,11,18)); root.update()
assert window.focus_id is None and len(window.tree.get_children())==4
window.close(); window.refresh(); assert window.closed
query=tk.StringVar(); field=FilterEntry(root,query); field.pack()
assert query.get()=='' and field.hint.place_info()
query.set('AB123'); assert not field.hint.place_info()
query.set(''); assert field.hint.place_info()
field.destroy(); root.destroy()
print('Overlapping/cross-month bookings, inclusive checkout, state counts, details, navigation and non-filtering placeholder passed')
