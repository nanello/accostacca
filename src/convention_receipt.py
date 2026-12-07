# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Small entry ticket with stamp space and a Code39 barcode at the bottom."""
from datetime import datetime
import json
import operating_settings as operating
from app_paths import data_dir
from PIL import Image,ImageDraw,ImageFont,ImageOps

def render(ticket,base,width=576,settings=None):
    settings=settings or operating.load()
    company=settings['company'];texts=settings['texts']
    image=Image.new('RGB',(width,1000),'white'); draw=ImageDraw.Draw(image)
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',25)
    small=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',21)
    with Image.open(data_dir()/company['logo'] if company['logo'] else base/'receipt-logo.png') as source:
        rgba=source.convert('RGBA'); logo=Image.new('RGBA',rgba.size,'white'); logo.alpha_composite(rgba)
        logo=ImageOps.grayscale(logo.convert('RGB')).point(lambda p:0 if p<235 else 255).convert('RGB')
        bounds=ImageOps.invert(logo.convert('L')).getbbox()
        if bounds: logo=logo.crop(bounds)
        logo.thumbnail((340,110)); image.paste(logo,((width-logo.width)//2,4)); y=4+logo.height+16
    for text in (ticket.get('convention_name','Convenzione'),'Targa: '+ticket['plate'],'Ingresso: '+datetime.fromtimestamp(ticket['started_at']).strftime('%d/%m/%Y %H:%M:%S')):
        draw.text((16,y),text,font=font,fill='black'); y+=38
    y+=8
    draw.rectangle((16,y,width-17,y+136),outline='black',width=2)
    split=width//2; draw.line((split,y,split,y+136),fill='black',width=2)
    draw.text((26,y+8),texts['convention_stamp'],font=small,fill='black')
    draw.text((split+12,y+8),texts['convention_exit'],font=small,fill='black')
    draw.text((split+26,y+75),'____ : ____',font=font,fill='black')
    y+=158
    code=ticket['code']; patterns=json.loads((base/'barcode-code39.json').read_text())
    if not all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-' for c in code): raise ValueError('Codice convenzione non stampabile.')
    modules=(len(code)+2)*13+20; scale=min(2,width//modules)
    if scale<1: raise ValueError('Codice convenzione troppo lungo.')
    x=(width-modules*scale)//2+10*scale
    for character in '*'+code+'*':
        for index,bar in enumerate(patterns[character]):
            size=scale*(2 if bar=='w' else 1)
            if index%2==0: draw.rectangle((x,y,x+size-1,y+99),fill='black')
            x+=size
        x+=scale
    y+=108
    draw.text(((width-draw.textlength(code,font=small))//2,y),code,font=small,fill='black')
    return image.crop((0,0,width,y+45))
