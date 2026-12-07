# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Monochrome Operativa membership card, 85 × 55 mm, front only at 300 dpi."""
from pathlib import Path
from app_paths import data_dir,resource_dir
from datetime import date,timedelta
import json
import operating_settings as operating
from PIL import Image,ImageDraw,ImageFont,ImageOps
from customer_store import month_date

BASE=resource_dir()
SIZE=(1004,650)

def card_image(customer):
    image=Image.new('RGB',SIZE,'white'); draw=ImageDraw.Draw(image)
    def font(size,bold=False):
        path=Path('C:/Windows/Fonts')/('arialbd.ttf' if bold else 'arial.ttf')
        return ImageFont.truetype(str(path),size) if path.exists() else ImageFont.load_default(size=size)
    def text(x,y,value,size=26,bold=False,center=False):
        f=font(size,bold)
        if center: x-=draw.textlength(value,font=f)/2
        draw.text((x,y),value,font=f,fill='black')
    with Image.open(operating.logo_path()) as source:
        rgba=source.convert('RGBA'); flat=Image.new('RGBA',rgba.size,'white'); flat.alpha_composite(rgba)
        logo=flat.convert('L').point(lambda p:0 if p<235 else 255)
        logo=logo.crop(ImageOps.invert(logo).getbbox()); logo.thumbnail((465,130))
        image.paste(logo,(48,18))
    for y,value in [(30,'ABBONAMENTO'),(71,'MENSILE')]: text(954-draw.textlength(value,font=font(30,True)),y,value,30,True)
    company=operating.load()['company'];contacts=company['address']+' · '+company['phones']
    size=24
    while draw.textlength(contacts,font=font(size))>908: size-=1
    text(48,164,contacts,size)
    draw.line((48,226,956,226),fill='black',width=3)
    name=str(customer['name']); size=55
    while size>18 and draw.textlength(name,font=font(size,True))>908: size-=1
    if draw.textlength(name,font=font(size,True))<=908: text(48,250,name,size,True)
    else:
        while True:
            lines=['']
            for char in name:
                if lines[-1] and draw.textlength(lines[-1]+char,font=font(size,True))>908: lines.append(char)
                else: lines[-1]+=char
            if len(lines)<=2 or size<=10: break
            size-=1
        for i,line in enumerate(lines): text(48,250+i*24,line,size,True)
    start=date.fromisoformat(customer['starts_on'])
    text(48,332,'Inizio: '+start.strftime('%d/%m/%Y'),28)
    day=1
    if customer['billing_mode']=='rolling':
        day=start.day
    renewal=f'RINNOVO: GIORNO {day} DI OGNI MESE'
    draw.rectangle((48,381,956,436),outline='black',width=2)
    text(SIZE[0]/2,391,renewal,27,True,True)
    if day>28: text(SIZE[0]/2,442,'Nei mesi più brevi: ultimo giorno del mese',18,center=True)
    code=str(customer['code'])
    if not code.isascii() or not code.isdigit(): raise ValueError('Codice cliente non valido per la tessera.')
    patterns=json.loads((BASE/'barcode-code39.json').read_text(encoding='utf-8'))
    units=(len(code)+2)*13+20; scale=min(6,908//units)
    if scale<2: raise ValueError('Codice troppo lungo per una tessera leggibile.')
    x=(SIZE[0]-units*scale)//2+10*scale; top=480
    for char in '*'+code+'*':
        for i,width in enumerate(patterns[char]):
            width=scale*(2 if width=='w' else 1)
            if i%2==0: draw.rectangle((x,top,x+width-1,top+97),fill='black')
            x+=width
        x+=scale
    text(SIZE[0]/2,594,'CLIENTE '+code,30,True,True)
    return image.convert('L').point(lambda p:0 if p<160 else 255).convert('1')

def save_card(customer,path): card_image(customer).save(path,format='PNG',dpi=(300,300))
