# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
import receipt
import operating_settings as settings
configured=settings.load();configured['company'].update(address='Via Test, 1',phones='0123456789',qr_url='https://example.org/services');settings.save(configured)

from PIL import ImageDraw,ImageOps
import zxingcpp

booking=dict(code='GP-2026-ABC123DE45',name='Test',plate='AB123CD',model='Fiat Panda',date_in='2026-11-16',time_in='10:15',date_out='2026-11-18',time_out='13:30',status='checkin')
original=ImageDraw.ImageDraw.text
for language,title,customer,footer in [('it','TICKET INGRESSO','Cliente: Test','Tutti i nostri servizi'),('en','ENTRY TICKET','Customer: Test','All our services')]:
    text=[]
    def capture(self,xy,value,*args,**kwargs):
        text.append(value); return original(self,xy,value,*args,**kwargs)
    with patch.object(ImageDraw.ImageDraw,'text',capture): image=receipt.render(dict(booking,language=language))
    assert title in text and customer in text and footer not in text
    assert '0123456789' in text and 'Via Test, 1' in text
    assert 'ACCOSTA CCÀ' not in text
    assert any('16/11/2026 10:15' in line for line in text)
    assert any('18/11/2026 13:30' in line for line in text)
    assert not any('Mostrare al personale' in line or 'Scansionare solo' in line for line in text)
    bounds=ImageOps.invert(image.convert('L')).getbbox(); assert bounds and bounds[1]<=5,bounds
    decoded={code.text for code in zxingcpp.read_barcodes(image)}
    assert booking['code'] in decoded and 'https://example.org/services' in decoded
print('IT/EN receipt text, reduced top margin, barcode and Linktree QR checks passed')
