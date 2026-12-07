# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""80 mm receipts, Windows USB printer queue, ESC/POS raster output."""
from pathlib import Path
from app_paths import data_dir,resource_dir
import ctypes
from ctypes import wintypes as W
import json
from datetime import date
from PIL import Image, ImageDraw, ImageFont, ImageOps
import qrcode
import operating_settings as operating

BASE = resource_dir()
WIDTH = 576  # XP-K200L: printable width 72 mm at 203 dpi
SETTINGS = data_dir() / 'printer-settings.json'

def receipt_date(value):
    if not value:
        return ''
    try:
        return date.fromisoformat(str(value)).strftime('%d/%m/%Y')
    except ValueError:
        return str(value)

def printers():
    class INFO(ctypes.Structure):
        _fields_ = [('name', W.LPWSTR), ('server', W.LPWSTR), ('attributes', W.DWORD)]
    api = ctypes.WinDLL('winspool.drv', use_last_error=True)
    needed, count = W.DWORD(), W.DWORD()
    api.EnumPrintersW(6, None, 4, None, 0, ctypes.byref(needed), ctypes.byref(count))
    buf = ctypes.create_string_buffer(needed.value)
    if not api.EnumPrintersW(6, None, 4, buf, needed, ctypes.byref(needed), ctypes.byref(count)):
        raise ctypes.WinError(ctypes.get_last_error())
    return [p.name for p in ctypes.cast(buf, ctypes.POINTER(INFO * count.value)).contents]

def configured_printer():
    if SETTINGS.exists():
        return json.loads(SETTINGS.read_text(encoding='utf-8')).get('printer', '')
    return ''

def save_printer(name):
    SETTINGS.write_text(json.dumps({'printer': name}, ensure_ascii=False), encoding='utf-8')

def render(booking,settings=None):
    settings=settings or operating.load()
    company=settings['company'];texts=settings['texts']
    logo_file=data_dir()/company['logo'] if company['logo'] else BASE/'receipt-logo.png'
    if booking.get('_convention_ticket'):
        from convention_receipt import render as render_convention
        return render_convention(booking,BASE,WIDTH,settings)
    if booking.get('_monthly_payment'): return render_monthly(booking)
    paid = booking.get('status') == 'pagato'
    local_hourly = booking.get('local_hourly',False)
    image = Image.new('RGB', (WIDTH, 6000), 'white')
    draw = ImageDraw.Draw(image)
    font_path = Path('C:/Windows/Fonts/arial.ttf')
    font = ImageFont.truetype(str(font_path), 24) if font_path.exists() else ImageFont.load_default(size=24)
    bold_path = Path('C:/Windows/Fonts/arialbd.ttf')
    title = ImageFont.truetype(str(bold_path), 32) if bold_path.exists() else font
    english = booking.get('language') == 'en'
    def tr(it, en): return en if english else it
    y = 4
    def line(text, large=False, center=False):
        nonlocal y
        f = title if large else font
        # Wrap by measured pixels, preserving all price details.
        words = str(text).split(); current = ''
        for word in words:
            candidate = (current + ' ' + word).strip()
            if current and draw.textlength(candidate, font=f) > WIDTH - 32:
                draw.text((16, y), current, font=f, fill='black'); y += 34
                current = word
            else: current = candidate
        x = (WIDTH - draw.textlength(current, font=f)) / 2 if center else 16
        draw.text((x, y), current, font=f, fill='black'); y += 44 if large else 34
    if not paid:
        with Image.open(logo_file) as source:
            rgba = source.convert('RGBA')
            logo = Image.new('RGBA', rgba.size, 'white'); logo.alpha_composite(rgba)
            logo = ImageOps.grayscale(logo.convert('RGB')).point(lambda p: 0 if p < 235 else 255).convert('RGB')
            bounds = ImageOps.invert(logo.convert('L')).getbbox()
            if bounds: logo = logo.crop(bounds)
            logo.thumbnail((340, 110))
            image.paste(logo, ((WIDTH-logo.width)//2, y)); y += logo.height + 8
        line(company['address'], center=True)
        line(company['phones'], center=True)
        for text in company['hours_en' if english else 'hours_it'].splitlines():line(text,center=True)
        if company['qr_url']:
            qr = qrcode.QRCode(box_size=5, border=4)
            qr.add_data(company['qr_url']); qr.make(fit=True)
            qr_image = qr.make_image().convert('RGB')
            image.paste(qr_image, ((WIDTH-qr_image.width)//2, y)); y += qr_image.height + 8
        line(texts['entry_en' if english else 'entry_it'], True, True)
        if not local_hourly:
            line(tr('1 ora di tolleranza. Checkout entro le 11:00 sempre incluso.', '1 hour grace period. Checkout by 11:00 always included.'))
        if local_hourly: line('PARCHEGGIO ORARIO',center=True)
    else:
        line(company['name'], True, True)
        line(texts['exit_en' if english else 'exit_it'], True, True)
    line(booking['code'], center=True)
    if not paid:
        if not local_hourly: line(tr('Cliente: ', 'Customer: ') + str(booking.get('name', '')))
        line(tr('Targa: ', 'License plate: ') + str(booking.get('plate', '') or '').upper())
        line(tr('Veicolo: ', 'Vehicle: ') + str(booking.get('model', '') or '').upper())
    time_length = 8 if local_hourly else 5
    line(tr('Arrivo: ', 'Arrival: ') + receipt_date(booking.get('date_in')) + ' ' + str(booking.get('time_in', ''))[:time_length])
    if paid or not local_hourly:
        line((tr('Uscita: ', 'Departure: ') if paid else tr('Partenza prevista: ', 'Expected departure: ')) + receipt_date(booking.get('date_out')) + ' ' + str(booking.get('time_out', ''))[:time_length])
    if local_hourly:
        if booking.get('fixed_cents') is not None:
            line(f"Importo fisso concordato: EUR {booking['fixed_cents']/100:.2f}")
        else:
            line(f"Tariffa: EUR {booking['rate_cents']/100:.2f} / ora o frazione")
            line((str(int(booking.get('grace_seconds',300))//60)+' min di tolleranza dalla seconda ora') if booking.get('grace_seconds',300) else 'Tolleranza non prevista')
    if paid:
        line(booking.get('price_details') or '')
        line(tr('TOTALE EUR ', 'TOTAL EUR ') + f"{float(booking['price']):.2f}".replace('.', ','), True, True)
        line(texts['exit_footer_en' if english else 'exit_footer_it'], center=True)
    else:
        if texts['entry_footer_en' if english else 'entry_footer_it']:line(texts['entry_footer_en' if english else 'entry_footer_it'])
        code = booking['code']
        patterns = json.loads((BASE / 'barcode-code39.json').read_text())
        if not all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-' for c in code):
            raise ValueError('Codice prenotazione non stampabile')
        modules = (len(code) + 2) * 13 + 20
        scale = min(2, WIDTH // modules)
        if scale < 1: raise ValueError('Codice troppo lungo')
        x = (WIDTH - modules * scale)//2 + 10 * scale; y += 14
        for c in '*' + code + '*':
            for i, width in enumerate(patterns[c]):
                w = scale * (2 if width == 'w' else 1)
                if i % 2 == 0: draw.rectangle((x, y, x+w-1, y+99), fill='black')
                x += w
            x += scale
        y += 116
    return image.crop((0, 0, WIDTH, y + 24))

def render_monthly(payment):
    from datetime import datetime
    image=Image.new('RGB',(WIDTH,1600),'white'); draw=ImageDraw.Draw(image)
    path=Path('C:/Windows/Fonts/arial.ttf')
    font=ImageFont.truetype(str(path),26) if path.exists() else ImageFont.load_default(size=26)
    y=4
    with Image.open(operating.logo_path()) as source:
        rgba=source.convert('RGBA'); logo=Image.new('RGBA',rgba.size,'white'); logo.alpha_composite(rgba)
        logo=ImageOps.grayscale(logo.convert('RGB')).point(lambda p:0 if p<235 else 255).convert('RGB')
        bounds=ImageOps.invert(logo.convert('L')).getbbox()
        if bounds: logo=logo.crop(bounds)
        logo.thumbnail((340,110)); image.paste(logo,((WIDTH-logo.width)//2,y)); y+=logo.height+16
    start=date.fromisoformat(payment['period_start']); end=date.fromisoformat(payment['period_end'])
    months=('Gennaio','Febbraio','Marzo','Aprile','Maggio','Giugno','Luglio','Agosto','Settembre','Ottobre','Novembre','Dicembre')
    from datetime import timedelta
    next_due=receipt_date(payment['renewal_on']) if payment.get('renewal_on') else (end+timedelta(days=1)).strftime('%d/%m/%Y')
    period=(months[start.month-1]+' '+str(start.year)) if payment['billing_mode']=='calendar' else f"{receipt_date(payment['period_start'])} → {next_due}"
    timestamp=datetime.fromisoformat(payment['recorded_at']).strftime('%d/%m/%Y %H:%M:%S')
    for text in (operating.load()['texts']['monthly_title'],payment['customer_name'],'Pagato: '+period,'Operatore: '+payment['recorded_by'],'Registrato: '+timestamp):
        if not text:continue
        current=''
        for word in str(text).split():
            candidate=(current+' '+word).strip()
            if current and draw.textlength(candidate,font=font)>WIDTH-32:
                draw.text((16,y),current,font=font,fill='black'); y+=36; current=word
            else: current=candidate
        draw.text((16,y),current,font=font,fill='black'); y+=42
    return image.crop((0,0,WIDTH,y+20))

def escpos(image):
    mono = ImageOps.grayscale(image).point(lambda p: 0 if p < 160 else 255, '1')
    # ESC/POS raster bits are 1 for black, opposite to Pillow's white bits.
    raster = bytes(b ^ 255 for b in mono.tobytes())
    width = (mono.width + 7)//8
    return b'\x1b@' + b'\x1dv0\x00' + bytes((width & 255, width >> 8, mono.height & 255, mono.height >> 8)) + raster + b'\n\n\n\x1dV\x00'

def printer_status(name):
    api = ctypes.WinDLL('winspool.drv', use_last_error=True)
    api.OpenPrinterW.argtypes = [W.LPWSTR, ctypes.POINTER(W.HANDLE), ctypes.c_void_p]
    api.GetPrinterW.argtypes = [W.HANDLE,W.DWORD,ctypes.c_void_p,W.DWORD,ctypes.POINTER(W.DWORD)]
    api.ClosePrinter.argtypes = [W.HANDLE]
    handle=W.HANDLE()
    if not api.OpenPrinterW(name,ctypes.byref(handle),None): raise ctypes.WinError(ctypes.get_last_error())
    try:
        needed=W.DWORD()
        api.GetPrinterW(handle,6,None,0,ctypes.byref(needed))
        buffer=ctypes.create_string_buffer(max(needed.value,ctypes.sizeof(W.DWORD)))
        if not api.GetPrinterW(handle,6,buffer,len(buffer),ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        flags=ctypes.cast(buffer,ctypes.POINTER(W.DWORD)).contents
    finally: api.ClosePrinter(handle)
    problems=[label for bit,label in [(1,'coda in pausa'),(2,'errore nella stampante o nella coda Windows'),(8,'carta inceppata'),(16,'carta esaurita'),(64,'problema carta'),(128,'stampante non in linea'),(1048576,'intervento richiesto sulla stampante'),(4194304,'coperchio aperto')] if flags.value & bit]
    return dict(flags=flags.value,ready=not problems,message='; '.join(problems) if problems else 'Windows non segnala errori nella stampante.')

def print_receipt(booking):
    return print_image(render(booking))

def print_test():
    from datetime import datetime
    image=Image.new('RGB',(WIDTH,240),'white'); draw=ImageDraw.Draw(image)
    path=Path('C:/Windows/Fonts/arial.ttf')
    font=ImageFont.truetype(str(path),26) if path.exists() else ImageFont.load_default(size=26)
    for y,text in [(8,'ACCOSTA CCÀ'),(55,'TEST STAMPA'),(102,datetime.now().strftime('%d/%m/%Y %H:%M:%S')),(155,'Nessuna sosta o prenotazione registrata.')]: draw.text((16,y),text,font=font,fill='black')
    return print_image(image,'Accosta ccà - test stampa')

def print_image(image,document_name='Accosta ccà'):
    name = configured_printer()
    if not name: raise RuntimeError('Seleziona la stampante USB con il pulsante Stampante, poi usa Ristampa.')
    status=printer_status(name)
    if not status['ready']: raise RuntimeError(status['message']+'. Controlla carta, coperchio, USB e coda Windows.')
    payload = escpos(image)
    api = ctypes.WinDLL('winspool.drv', use_last_error=True)
    class DOC(ctypes.Structure):
        _fields_ = [('name', W.LPWSTR), ('output', W.LPWSTR), ('datatype', W.LPWSTR)]
    api.OpenPrinterW.argtypes = [W.LPWSTR, ctypes.POINTER(W.HANDLE), ctypes.c_void_p]
    api.StartDocPrinterW.argtypes = [W.HANDLE, W.DWORD, ctypes.POINTER(DOC)]
    api.StartPagePrinter.argtypes = [W.HANDLE]
    api.WritePrinter.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD, ctypes.POINTER(W.DWORD)]
    api.EndPagePrinter.argtypes = api.EndDocPrinter.argtypes = api.ClosePrinter.argtypes = [W.HANDLE]
    handle = W.HANDLE()
    if not api.OpenPrinterW(name, ctypes.byref(handle), None): raise ctypes.WinError(ctypes.get_last_error())
    started = False
    try:
        if not api.StartDocPrinterW(handle, 1, ctypes.byref(DOC(document_name, None, 'RAW'))): raise ctypes.WinError(ctypes.get_last_error())
        started = True
        if not api.StartPagePrinter(handle): raise ctypes.WinError(ctypes.get_last_error())
        sent = W.DWORD(); buf = ctypes.create_string_buffer(payload)
        if not api.WritePrinter(handle, buf, len(payload), ctypes.byref(sent)) or sent.value != len(payload):
            raise RuntimeError('Invio alla stampante incompleto. Controlla la coda prima di ristampare.')
        if not api.EndPagePrinter(handle): raise ctypes.WinError(ctypes.get_last_error())
    finally:
        try:
            if started and not api.EndDocPrinter(handle): raise ctypes.WinError(ctypes.get_last_error())
        finally:
            api.ClosePrinter(handle)
