# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Modal booking editor; unchanged fields are never submitted."""
import tkinter as tk
from tkinter import ttk
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
import re
import uuid

EDITABLE = ('name','email','phone','plate','model','note','date_in','time_in','date_out','time_out','price','language')
CHOICES = {
    'vehicle_type': {'Moto e scooter':'moto','Auto compatte':'piccola','Auto medie e grandi':'grande','Veicoli extra-large':'lusso','Personalizzato':'personalizzato'},
    'language': {'Italiano':'it','English':'en'},
}

def normalized(values):
    data = {key: str(value or '').strip() for key,value in values.items()}
    for key in ('plate','model'):
        if key in data: data[key]=data[key].upper()
    if 'language' in data and data['language'] not in ('it','en'):
        raise ValueError('Scegli Italiano oppure English.')
    if not data.get('name') or not data.get('plate'):
        raise ValueError('Nome e targa sono obbligatori.')
    if data.get('email') and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', data['email']):
        raise ValueError('Inserisci un indirizzo email valido.')
    custom=data.get('vehicle_type')=='personalizzato'
    if custom and not data.get('model'): raise ValueError('Il modello del veicolo è obbligatorio per Personalizzato.')
    if (not custom or data.get('phone')) and (not re.fullmatch(r'[+\d\s()./\-]{3,30}', data.get('phone','')) or len(re.sub(r'\D','',data.get('phone','')))<3):
        raise ValueError('Inserisci un numero di telefono valido.')
    for key in ('date_in','date_out'):
        try:
            parsed = datetime.strptime(data[key], '%d/%m/%Y')
        except ValueError:
            raise ValueError('Usa il formato GG/MM/AAAA per le date.') from None
        data[key] = parsed.strftime('%Y-%m-%d')
    for key in ('time_in','time_out'):
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',data[key]):
            raise ValueError('Usa il formato HH:MM per gli orari.')
    start=datetime.fromisoformat(data['date_in']+'T'+data['time_in'])
    end=datetime.fromisoformat(data['date_out']+'T'+data['time_out'])
    if end<=start: raise ValueError('La partenza deve essere successiva all’arrivo.')
    if 'price' in data:
        try:
            price=Decimal(data['price'].replace(',','.'))
            if not price.is_finite() or price<0 or price>Decimal('99999999.99') or price!=price.quantize(Decimal('.01')):
                raise InvalidOperation()
        except InvalidOperation:
            raise ValueError('Inserisci un prezzo valido con al massimo due decimali.') from None
        data['price']=f'{price:.2f}'
    return data

def changes_from(original, updated):
    changes={}
    for key in EDITABLE:
        if key not in updated: continue
        previous=str(original.get(key) or '')
        value=updated[key]
        if key.startswith('time_'): previous=previous[:5]
        if key in ('plate','model'): previous=previous.upper()
        if key=='price':
            if Decimal(previous or '0')==Decimal(value): continue
        if previous!=value: changes[key]=value
    return changes

class BookingEditor(tk.Toplevel):
    def __init__(self, app, booking=None):
        super().__init__(app.root)
        self.app=app; self.booking=dict(booking) if booking else None
        self.choices={key:dict(value) for key,value in CHOICES.items()}
        if getattr(app.api,'is_local',False):
            import operating_settings
            self.choices['vehicle_type']={r['name']:r['id'] for r in operating_settings.load()['daily_rates'] if r['enabled']}
            self.choices['vehicle_type']['Personalizzato']='personalizzato'
            if booking and booking['vehicle_type'] not in self.choices['vehicle_type'].values():self.choices['vehicle_type'][booking.get('_tariff',{}).get('name',booking['vehicle_type'])]=booking['vehicle_type']
        self.request_key=str(uuid.uuid4()); self.saving=False
        self.checkin_now=tk.BooleanVar(value=False)
        self._quote_seq=0; self._quote_timer=None; self._quote_ready=None; self._quote_inflight=None; self._quote_category=None
        self.title('Modifica prenotazione' if booking else 'Nuovo B&B')
        self.transient(app.root)
        now=datetime.now().replace(second=0,microsecond=0)
        initial=dict(name='',email='',phone='',plate='',model='',note='',date_in=now.strftime('%Y-%m-%d'),
                     time_in=now.strftime('%H:%M'),date_out=(now+timedelta(days=1)).strftime('%Y-%m-%d'),
                     time_out=now.strftime('%H:%M'),vehicle_type='piccola',parking_type='daily',language='it')
        if booking: initial.update(booking)
        elif initial['vehicle_type'] not in self.choices['vehicle_type'].values():initial['vehicle_type']=next(iter(self.choices['vehicle_type'].values()))
        from booking_form_layout import build
        build(self,initial)
        self.protocol('WM_DELETE_WINDOW',self.close); self.bind('<Escape>',lambda event:self.close())
        self.grab_set()

    def close(self):
        if not self.saving:
            if self._quote_timer: self.after_cancel(self._quote_timer); self._quote_timer=None
            self.app._editor=None; self.destroy(); self.app._update_buttons(); self.app._focus_scanner()

    def _quote_signature(self):
        return tuple(self.variables[key].get().strip() for key in ('vehicle_type','date_in','time_in','date_out','time_out'))

    def _sync_arrival(self):
        if self.booking or not self.checkin_now.get(): return
        now=datetime.now()
        for key,value in (('date_in',now.strftime('%d/%m/%Y')),('time_in',now.strftime('%H:%M'))):
            if self.variables[key].get()!=value: self.variables[key].set(value)

    def _checkin_mode(self):
        self._sync_arrival()
        state='disabled' if self.checkin_now.get() else 'normal'
        for widget in self.arrival_fields: widget.configure(state=state)

    def _schedule_quote(self):
        self._quote_seq+=1; self._quote_ready=None
        if self._quote_timer: self.after_cancel(self._quote_timer); self._quote_timer=None
        category=self.variables['vehicle_type'].get()
        if category=='Personalizzato':
            if self._quote_category!='Personalizzato': self.variables['price'].set('')
            self._quote_category=category; self._fixed_preview(); return
        self._quote_category=category
        self.quote_total.set('Calcolo del totale…'); self.variables['price'].set('')
        self._quote_timer=self.after(400,self._request_quote)

    def _fixed_preview(self,*args):
        if self.variables['vehicle_type'].get()!='Personalizzato': return
        try:
            amount=Decimal(self.variables['price'].get().strip().replace(',','.'))
            if not amount.is_finite() or amount<0 or amount>Decimal('99999999.99') or amount!=amount.quantize(Decimal('.01')): raise InvalidOperation()
            self.quote_total.set('Totale fisso: € '+f'{amount:.2f}'.replace('.',','))
        except InvalidOperation: self.quote_total.set('Inserisci l’importo fisso')

    def _request_quote(self):
        if self._quote_timer: self.after_cancel(self._quote_timer); self._quote_timer=None
        if not self.winfo_exists() or self.variables['vehicle_type'].get()=='Personalizzato': return
        signature=self._quote_signature(); seq=self._quote_seq
        if self._quote_inflight==(signature,seq): return
        try:
            payload=dict(vehicle_type=self.choices['vehicle_type'][signature[0]],parking_type=(self.booking or {}).get('parking_type','daily'))
            if self.booking: payload['booking_id']=self.booking['id']
            for key in ('date_in','date_out'): payload[key]=datetime.strptime(self.variables[key].get().strip(),'%d/%m/%Y').strftime('%Y-%m-%d')
            for key in ('time_in','time_out'): payload[key]=self.variables[key].get().strip()
        except (ValueError,KeyError): self.quote_total.set('Completa date e orari per vedere il totale'); return
        self._quote_inflight=(signature,seq)
        def current(): return self.winfo_exists() and seq==self._quote_seq and signature==self._quote_signature()
        def failure(message):
            if not current(): return
            self._quote_inflight=None; self._quote_ready=None
            self.quote_total.set('Anteprima non disponibile'); self.price_hint.set(str(message))
        def success(result):
            if not current(): return
            try:
                price=Decimal(str(result['price']))
                if not price.is_finite() or price<0: raise ValueError()
                details=str(result['price_details'])
            except (KeyError,TypeError,ValueError,InvalidOperation): failure('Risposta anteprima non valida.'); return
            self._quote_inflight=None; self._quote_ready=signature
            self.variables['price'].set(f'{price:.2f}')
            self.quote_total.set('Totale previsto: € '+f'{price:.2f}'.replace('.',',')); self.price_hint.set(details)
        self.app.api.quote(payload,callback=success,error_callback=failure)

    def _price_mode(self):
        custom=(self.booking or {}).get('vehicle_type')=='personalizzato' or ('vehicle_type' in self.variables and self.variables['vehicle_type'].get()=='Personalizzato')
        if custom or not self.booking:
            self.price_entry.configure(state='normal' if custom else 'disabled')
            self.price_hint.set('Importo fisso: cambia solo se lo modifichi manualmente. Telefono ed email facoltativi.' if custom else 'Il totale viene calcolato con le tariffe del garage al salvataggio.')
            if not self.booking: self._schedule_quote()
            else: self._quote_category='Personalizzato'; self._fixed_preview()
            return
        changed=False
        for key in ('date_in','time_in','date_out','time_out'):
            original=str(self.booking.get(key) or '')
            if key.startswith('date_'): original=datetime.strptime(original,'%Y-%m-%d').strftime('%d/%m/%Y')
            else: original=original[:5]
            changed=changed or self.variables[key].get().strip()!=original
        self.price_entry.configure(state='disabled' if changed or getattr(self.app.api,'is_local',False) else 'normal')
        self.price_hint.set('Date o orari modificati: prezzo ricalcolato automaticamente al salvataggio.' if changed else '')
        if changed: self._schedule_quote()
        else:
            self._quote_seq+=1; self._quote_ready=None
            if self._quote_timer: self.after_cancel(self._quote_timer); self._quote_timer=None
            self.variables['price'].set(str(self.booking.get('price') or '0.00'))
            self.quote_total.set('Totale previsto: € '+str(self.booking.get('price') or '0.00').replace('.',','))

    def save(self):
        if self.saving: return
        immediate_checkin=self.booking is None and self.checkin_now.get()
        if immediate_checkin: self._sync_arrival()
        if not self.booking and self.variables['vehicle_type'].get()!='Personalizzato' and self._quote_ready!=self._quote_signature():
            self._request_quote()
            if self._quote_ready!=self._quote_signature():
                self.error.set('Attendi il totale previsto prima di confermare. Se non compare, verifica la connessione e il plugin aggiornato.'); return
        try:
            values={key:value.get() for key,value in self.variables.items()}
            values['language']=self.choices['language'][values['language']]
            if not self.booking:
                values['vehicle_type']=self.choices['vehicle_type'][values['vehicle_type']]
                values['parking_type']='daily'
            else: values['vehicle_type']=self.booking.get('vehicle_type','piccola')
            if not self.booking and values['vehicle_type']!='personalizzato': values.pop('price',None)
            values['note']=self.notes.get('1.0','end-1c')
            data=normalized(values)
            if self.booking:
                changes=changes_from(self.booking,data)
                if values['vehicle_type']!='personalizzato' and any(key in changes for key in ('date_in','time_in','date_out','time_out')):
                    if self._quote_ready!=self._quote_signature():
                        self._request_quote()
                        raise ValueError('Attendi il totale previsto prima di salvare le modifiche.')
                    changes.pop('price',None)
                if not changes: self.close(); return
                if ('date_in' in changes or 'time_in' in changes) and datetime.fromisoformat(data['date_in']+'T'+data['time_in'])>datetime.now():
                    raise ValueError('L’arrivo modificato non può essere nel futuro.')
            else:
                data['request_key']=self.request_key; data['lang']=data.pop('language')
        except ValueError as exc:
            self.error.set(str(exc)); self.app.notify(str(exc),False); return
        self.saving=True; self.save_button.configure(state='disabled'); self.cancel.configure(state='disabled'); self.error.set('Salvataggio in corso…')
        if not self.booking: self.checkin_checkbox.configure(state='disabled')
        def success(booking):
            self.saving=False; self.close(); self.app.saved_booking(booking,created=self.booking is None)
            if self.booking is None:
                status=booking.get('_email_status')
                messages={'sent':('Conferma email affidata al servizio di posta.',True),
                          'pending':('Prenotazione salvata. Email in attesa: il server ritenterà l’invio.',False),
                          'failed':('Prenotazione salvata, invio email fallito. Controlla le notifiche in WordPress.',False),
                          'queue_error':('Prenotazione salvata, ma email non accodata. Controlla il servizio di posta.',False)}
                if status in messages: self.app.notify(*messages[status])
                if immediate_checkin:
                    # The create endpoint can return an existing booking on retry.
                    # Only a confirmed booking may advance, never checkin -> paid.
                    if booking.get('status')=='confermata': self.app._advance_booking(dict(booking))
                    elif booking.get('status')=='checkin': self.app.notify('Prenotazione già in sosta. Per un’altra copia del ticket usa Ristampa.')
        def failure(message):
            self.saving=False; self.save_button.configure(state='normal'); self.cancel.configure(state='normal')
            if not self.booking: self.checkin_checkbox.configure(state='normal')
            self.error.set(message); self.app.notify(message,False)
        if self.booking:
            expected={key:self.booking.get(key) for key in EDITABLE+('status',)}
            self.app.api.edit(self.booking['id'],changes,expected,callback=success,error_callback=failure)
        else:
            self.app.api.create(data,callback=success,error_callback=failure)
