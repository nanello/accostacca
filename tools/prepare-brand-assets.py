# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Extract the standalone mark from the approved horizontal logo for Windows icons."""
from pathlib import Path
from PIL import Image,ImageOps
ROOT=Path(__file__).resolve().parents[1]
with Image.open(ROOT/'assets/logo.png') as original:
 mask=original.convert('L').point(lambda p:255 if p<160 else 0)
 columns=[x for x in range(mask.width) if mask.crop((x,0,x+1,mask.height)).getbbox()]
 if not columns:raise ValueError('Logo vuoto.')
 end=next(a for a,b in zip(columns,columns[1:]) if b-a>max(20,mask.width*.015))
 symbol=original.crop((columns[0],0,end+1,original.height)).convert('RGB')
 bounds=ImageOps.invert(symbol.convert('L').point(lambda p:0 if p<200 else 255)).getbbox();symbol=symbol.crop(bounds)
 symbol.save(ROOT/'assets/app-symbol.png');symbol.save(ROOT/'src/app-symbol.png')
 original.save(ROOT/'src/receipt-logo.png')
 icon=Image.new('RGB',(256,256),'white');symbol.thumbnail((208,208));icon.paste(symbol,((256-symbol.width)//2,(256-symbol.height)//2))
 icon.save(ROOT/'src/garage.ico',format='ICO',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
 icon.save(ROOT/'assets/icon-preview.png')
print('Logo and standalone app icon prepared.')
