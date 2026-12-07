# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""No physical jobs: error handling and queue lifecycle with mocked printer."""
from pathlib import Path
import sys,types,queue,time
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
sys.modules['config']=types.SimpleNamespace(API_URL='unused',API_KEY='test',REFRESH_INTERVAL=30)
import receipt
from reception_app import BookingApp
from PIL import Image

with patch.object(receipt,'configured_printer',return_value='Test printer'),patch.object(receipt,'printer_status',return_value=dict(ready=False,message='stampante non in linea')),patch.object(receipt.ctypes,'WinDLL') as windows:
    try: receipt.print_image(Image.new('RGB',(576,40),'white'))
    except RuntimeError as exc: assert 'non in linea' in str(exc)
    else: raise AssertionError('Offline printer accepted')
    windows.assert_not_called()

app=BookingApp.__new__(BookingApp); app._printing=False; app._print_pending=[]; app._callbacks=queue.Queue(); failures=[]
app._print_failed=lambda data,message:failures.append((data,message))
with patch.object(receipt,'print_receipt',side_effect=RuntimeError('Test failure')):
    app._print_booking(dict(code='OR-2026-ABC123DE45',status='pagato'))
    deadline=time.monotonic()+2
    while app._callbacks.qsize()<2 and time.monotonic()<deadline: time.sleep(.01)
    while not app._callbacks.empty(): app._callbacks.get_nowait()()
assert failures[0][0]['status']=='pagato' and failures[0][1]=='Test failure'
assert not app._printing
with patch.object(receipt,'print_test') as test:
    app._print_booking({'_test_print':True})
    deadline=time.monotonic()+2
    while app._callbacks.empty() and time.monotonic()<deadline: time.sleep(.01)
    while not app._callbacks.empty(): app._callbacks.get_nowait()()
    test.assert_called_once()
assert not app._printing
print('Printer preflight, no duplicate sends on error, visible failure callback and test-print path passed; no physical jobs sent')
