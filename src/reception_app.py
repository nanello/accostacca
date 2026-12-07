# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Reception desktop: scans, local archive, booking management and USB printing."""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, timedelta
from collections import deque
import queue
import threading
import time
import config
import operating_settings as operating
from api import APIClient, API_URL, extract_code
from local_store import LocalArchive
from booking_editor import BookingEditor
import receipt

BG='#edf2f6'; ACCENT='#214A62'; WHITE='#ffffff'; TEXT='#152b3b'
STATUS_COLORS={'confermata':'#174e78','checkin':'#17603b','pagato':'#6b3030'}

def booking_order(booking):
    try: arrival=date.fromisoformat(str(booking.get('date_in') or ''))
    except ValueError: arrival=date.max
    return (booking.get('status')=='pagato',arrival,0 if booking.get('status')=='checkin' else 1,str(booking.get('time_in') or '')[:5],str(booking.get('code') or ''))

class BookingApp:
    def __init__(self,root):
        self.root=root; root.title(operating.load()['company']['name']+' — Gestione parcheggio')
        width=min(1440,root.winfo_screenwidth()-40); height=min(980,root.winfo_screenheight()-80)
        root.geometry(f'{width}x{height}'); root.minsize(min(1000,width),min(720,height)); root.configure(bg=BG)
        if root.state()!='withdrawn': root.state('zoomed')
        self._callbacks=queue.Queue();self.local_bookings=operating.load()['local_bookings']
        if self.local_bookings:
            from local_bookings import LocalBookingClient,ARCHIVE_SCOPE
            self.api=LocalBookingClient(dispatch=self._callbacks.put);scope=ARCHIVE_SCOPE
        else:self.api=APIClient(dispatch=self._callbacks.put);scope=API_URL
        try: self.archive=LocalArchive(scope)
        except (ValueError,OSError) as exc:
            messagebox.showerror('Archivio locale non disponibile',str(exc)); root.destroy(); raise SystemExit(1)
        self.current_booking=None; self.all_bookings=[]; self._scan_busy=False; self._last_scan=(None,0); self._editor=None; self._customers_unlocked=False
        self._printing=False; self._print_pending=[]; self._refreshing=False; self._revision=0; self._rebuilding=False
        self._notifications=deque(); self._toast_showing=False; self._calendar_filter=None
        self._build_ui(); self._show_section('hourly'); root.after(30,self._drain_callbacks); root.after(100,self._focus_scanner)
        from scanner_input import ScannerInput
        self._scanner_input=ScannerInput(self)
        root.after(max(5,config.REFRESH_INTERVAL)*1000,self._schedule_refresh); self._focus_scanner()

    def _build_ui(self):
        from operator_layout import build
        build(self)

    def _show_section(self,section):
        if self._editor or self._scan_busy: return False
        if section=='customers' and not self._customers_unlocked:
            from customer_access import ask_customer_access
            if not ask_customer_access(self,self.customers.access): return False
            self._customers_unlocked=True
        if section!='customers': self._customers_unlocked=False; self._customer_actor=None
        self._section=section
        if section=='bookings': self.booking_filters.pack(side='right',before=self.toast)
        else: self.booking_filters.pack_forget()
        if section=='hourly': self.hourly.filters.pack(side='right',before=self.toast)
        else: self.hourly.filters.pack_forget()
        if section=='conventions': self.conventions.filters.pack(side='right',before=self.toast)
        else: self.conventions.filters.pack_forget()
        for key,button in self.nav_buttons.items(): button.configure(style='Compact.Nav.TButton' if section=='customers' else 'Selected.Nav.TButton' if key==section else 'Nav.TButton')
        self.customer_button.configure(style='Selected.Header.TButton' if section=='customers' else 'Header.TButton')
        self.convention_button.configure(style='Selected.Header.TButton' if section=='conventions' else 'Header.TButton')
        self.bookings_panel.pack_forget(); self.hourly.pack_forget(); self.customers.pack_forget()
        self.conventions.pack_forget()
        {'hourly':self.hourly,'customers':self.customers,'bookings':self.bookings_panel,'conventions':self.conventions}[section].pack(fill='both',expand=True)
        if section=='hourly': self.hourly.refresh()
        elif section=='customers': self.customers.refresh()
        elif section=='conventions': self.conventions.refresh()
        else: self._load_recent()
        return True

    def _open_scan(self):
        if self._editor: self._editor.lift(); return 'break'
        if self._section=='hourly': self.hourly.open_scan()
        elif self._section=='customers': self.customers.open_scan()
        elif self._section=='conventions': self.conventions.open_scan()
        else:
            self.scan_bar.pack(fill='x',before=self.list_area,pady=6)
            self.scan_entry.focus_set(); self.scan_entry.selection_range(0,'end')
        return 'break'

    def _hide_scan(self):
        self.scan_entry.delete(0,'end'); self.tree.focus_set()
        return 'break'

    def _focus_scanner(self):
        if getattr(self,'_section',None)=='hourly': self.hourly.scan_entry.focus_set(); return
        if getattr(self,'_section',None)=='customers': self.customers.tree.focus_set(); return
        if getattr(self,'_section',None)=='conventions': self.conventions.scan_entry.focus_set(); return
        if getattr(self,'scan_bar',None) and self.scan_bar.winfo_manager(): self.scan_entry.focus_set()
        elif hasattr(self,'tree'): self.tree.focus_set()

    def _action_buttons(self): return (self.btn_arrivo,self.btn_partenza,self.btn_riporta,self.btn_edit,self.btn_reprint,self.btn_close)

    def _dispatch_scan(self,code,advance=True):
        if self._editor or self._scan_busy: return
        code=extract_code(code)
        if not code: return
        if code.isascii() and code.isdigit():
            self._customers_unlocked=False
            if self._show_section('customers'): self.customers.open_code(code)
        elif code.startswith('OR-'):
            if self._show_section('hourly'): self.hourly.scan(code=code,advance=advance)
        elif code.startswith('CV-'):
            if self._show_section('conventions'): self.conventions.scan(code=code,advance=advance)
        elif code.startswith('GP-'):
            if not self._show_section('bookings'): return
            self.scan_entry.delete(0,'end'); self.scan_entry.insert(0,code)
            self._on_scan(advance=advance)

    def _drain_callbacks(self):
        try:
            while True:
                callback=self._callbacks.get_nowait()
                try: callback()
                except Exception as exc:
                    print(f'[APP] {type(exc).__name__}: {exc}'); self.notify('Errore nell’interfaccia: '+str(exc),False)
        except queue.Empty: pass
        self.root.after(30,self._drain_callbacks)

    def notify(self,message,ok=True):
        self._notifications.append((message,ok))
        if not self._toast_showing: self._next_toast()

    def _next_toast(self):
        if not self._notifications:
            from operator_layout import READY
            self._toast_showing=False; self.toast.configure(text=READY,bg='#dce8f1',fg=TEXT); return
        self._toast_showing=True; message,ok=self._notifications.popleft(); color='#c7eddb' if ok else '#fbdada'
        self.toast.configure(text=message,bg=color,fg='#123c27' if ok else '#731919')
        self.root.configure(bg=color); self.root.after(650,lambda:self.root.configure(bg=BG)); self.root.after(3500,self._next_toast)

    def _is_archived(self,booking): return bool(booking and self.archive.contains(booking['code']))
    def _can_act(self): return bool(self.current_booking and not self._scan_busy and not self._editor and self.view.get()=='active' and not self._is_archived(self.current_booking))

    def _on_scan(self,event=None,advance=False):
        if self._scan_busy or self._editor: self.scan_entry.delete(0,'end'); return
        code=extract_code(self.scan_entry.get()); self.scan_entry.delete(0,'end')
        if not code: return
        if code.startswith('CV-'):
            if self._show_section('conventions'): self.conventions.scan(code=code,advance=advance)
            return
        if code.isascii() and code.isdigit() and len(code)>=5:
            if self._show_section('customers'): self.customers.open_code(code)
            return
        if code.startswith('OR-'):
            self._show_section('hourly'); self.hourly.open_scan(); self.hourly.scan(advance=advance,code=code); return
        if advance and code==self._last_scan[0] and time.monotonic()-self._last_scan[1]<5:
            self.notify('Lettura ripetuta ignorata. Attendi 5 secondi.',False); return
        self._scan_busy=True; self._set_actions_disabled()
        def done(): self._scan_busy=False; self._update_buttons(); self._focus_scanner()
        def failure(message): done(); self.notify(message,False); print(f'[SCAN] {code} -> errore: {message}')
        def found(booking):
            if not isinstance(booking,dict) or not booking.get('id'):
                self.current_booking=None; done(); self._show_detail(f'Prenotazione non trovata: {code}'); self.notify(f'Prenotazione non trovata: {code}',False); print(f'[SCAN] {code} -> non trovata'); return
            archived=self._is_archived(booking); self.view.set('history' if archived else 'active'); self._calendar_filter=None
            self.filter.set(''); self.current_booking=booking; self._remember(booking); self._render_list(); self._render_detail()
            if archived: done(); self.notify('Prenotazione storica: sola lettura. Nessuno stato modificato.'); return
            if advance and booking['status'] in ('confermata','checkin'): self._advance_booking(booking,done)
            else:
                done()
                if advance: self.notify('Prenotazione già pagata: nessuna modifica.'); print(f'[SCAN] {code} -> già pagato')
        self.api.get_by_code(code,callback=found,error_callback=failure)

    def _advance_booking(self,booking,done=None):
        if self._is_archived(booking):
            if done: done()
            self.notify('La prenotazione storica è di sola lettura.',False); return
        if done is None:
            if self._scan_busy: return
            self._scan_busy=True
            def done(): self._scan_busy=False; self._update_buttons(); self._focus_scanner()
        self._set_actions_disabled()
        def success(updated):
            self._revision+=1; self.current_booking=updated; self._remember(updated); self._last_scan=(updated['code'],time.monotonic()); done()
            self._render_list(); self._render_detail(); self._flash_row(updated['id'])
            self.notify('Arrivo registrato' if updated['status']=='checkin' else f"Pagamento registrato · € {float(updated['price']):.2f}")
            if updated.get('_closure_email_status') in ('pending','failed','queue_error'):self.notify('Pagamento salvato · Email coupon da verificare in WordPress → Richieste e notifiche.',False)
            print(f"[SCAN] {updated['code']} -> {updated['status']}")
            if updated['status']=='pagato':self._handle_exit(dict(updated))
            else:self._print_booking(dict(updated))
        def failure(message):
            done(); self._render_detail(); self.notify(message,False); print(f"[SCAN] {booking['code']} -> errore: {message}")
            messagebox.showerror('Operazione non completata',message+'\nCerca nuovamente la prenotazione per verificare lo stato prima di riprovare.')
        if booking['status']=='checkin':
            from booking_checkout import Checkout
            self._checkout=Checkout(self,booking,success,failure,done);self._checkout.start()
        else:self.api.advance(booking['id'],booking['status'],callback=success,error_callback=failure)

    def _remember(self,booking):
        self.all_bookings=[booking if str(b['id'])==str(booking['id']) else b for b in self.all_bookings]
        if not any(str(b['id'])==str(booking['id']) for b in self.all_bookings): self.all_bookings.insert(0,booking)
        window=getattr(self,'_calendar_window',None)
        if window and window.winfo_exists():
            window.rows=[b for b in window.rows if str(b['id'])!=str(booking['id'])]+[dict(booking)]
            window.render()

    def _load_recent(self):
        if getattr(self,'_section','bookings')!='bookings': return
        if self._refreshing: return
        self._refreshing=True; revision=self._revision
        def success(rows):
            self._refreshing=False
            if revision!=self._revision: self._load_recent(); return
            if not isinstance(rows,list): self.notify('Risposta lista prenotazioni non valida.',False); return
            self.all_bookings=[b for b in rows if isinstance(b,dict) and b.get('id')]
            if self.current_booking: self.current_booking=next((b for b in self.all_bookings if str(b['id'])==str(self.current_booking['id'])),None)
            self._render_list(); self._render_detail()
        def failure(message):
            self._refreshing=False
            if getattr(self,'_section','bookings')=='bookings': self.notify(message,False)
        self.api.get_all(callback=success,error_callback=failure)

    def _schedule_refresh(self): self._load_recent(); self.root.after(max(5,config.REFRESH_INTERVAL)*1000,self._schedule_refresh)

    def _render_list(self):
        if not hasattr(self,'tree'): return
        active=sum(not self._is_archived(b) for b in self.all_bookings)
        self.view_menu.configure(values=(f'Attive ({active})',f'Storiche ({len(self.all_bookings)-active})'))
        self.view_menu.current(1 if self.view.get()=='history' else 0); self._rebuilding=True
        try:
            self.tree.delete(*self.tree.get_children()); query=self.filter.get().strip().casefold(); history=self.view.get()=='history'
            for booking in sorted(self.all_bookings,key=booking_order):
                if self._is_archived(booking)!=history: continue
                if query and query not in ' '.join(str(booking.get(k) or '') for k in ('code','name','plate','model')).casefold(): continue
                self.tree.insert('', 'end', iid=str(booking['id']), values=(booking['code'],booking['name'],' · '.join(str(booking.get(k) or '').upper() for k in ('model','plate') if booking.get(k)),self._fmt_datetime(booking.get('date_in'),booking.get('time_in')),self._fmt_datetime(booking.get('date_out'),booking.get('time_out')),f"{float(booking.get('price') or 0):.2f}",{'confermata':'Prenotata','checkin':'In sosta','pagato':'Pagata','cancellata':'Cancellata'}.get(booking['status'],booking['status'])),tags=(booking['status'],))
            if self.current_booking:
                if self.tree.exists(str(self.current_booking['id'])): self.tree.selection_set(str(self.current_booking['id']))
                else: self.current_booking=None; self._render_detail()
        finally: self._rebuilding=False
        self._update_buttons()

    def _change_view(self):
        if self._scan_busy:
            self.view.set('history' if self._is_archived(self.current_booking) else 'active'); self._render_list(); return
        self.current_booking=None; self._render_list(); self._render_detail()

    def _select_view(self,event=None):
        self.view.set('history' if self.view_menu.current()==1 else 'active')
        self._change_view()

    def _on_tree_select(self,event=None):
        if self._rebuilding or self._scan_busy or self._editor: return
        selected=self.tree.selection()
        if selected:
            self.current_booking=next((b for b in self.all_bookings if str(b['id'])==selected[0]),None)
            self._render_detail(); self._focus_scanner()

    def _double_click(self,event):
        row=self.tree.identify_row(event.y)
        if row: self.tree.selection_set(row); self._on_tree_select(); self._edit_booking()
        return 'break'

    def _open_calendar(self):
        if self._editor: self._editor.lift(); return
        if self._scan_busy: return
        window=getattr(self,'_calendar_window',None)
        if window and window.winfo_exists(): window.deiconify(); window.lift(); window.refresh(); return
        from booking_calendar import BookingCalendar
        self._calendar_window=BookingCalendar(self)

    def _fmt_datetime(self,date_value,time_value):
        if not date_value: return '—'
        try: return date.fromisoformat(str(date_value)).strftime('%d/%m/%Y')+' '+str(time_value or '')[:5]
        except ValueError: return str(date_value)

    def _show_detail(self,text,fg=TEXT):
        self.detail_label.configure(state='normal',fg=fg); self.detail_label.delete('1.0','end'); self.detail_label.insert('1.0',text); self.detail_label.configure(state='disabled')

    def _render_detail(self):
        b=self.current_booking
        ttk.Style(self.root).map('Booking.Treeview',background=[('selected',STATUS_COLORS.get((b or {}).get('status'),ACCENT))],foreground=[('selected',WHITE)])
        if not b: self._show_detail('Seleziona una prenotazione · F1 per scansionare un codice.'); self._update_buttons(); return
        labels={'confermata':'Prenotata','checkin':'In sosta','pagato':'Pagata','cancellata':'Cancellata'}
        archived=' · STORICA, SOLA LETTURA' if self._is_archived(b) else ''
        self._show_detail(f"{b.get('name','')}   ·   Targa {str(b.get('plate','') or '').upper()}   ·   {labels.get(b['status'],b['status'])}{archived}\nArrivo: {self._fmt_datetime(b.get('date_in'),b.get('time_in'))}     Partenza: {self._fmt_datetime(b.get('date_out'),b.get('time_out'))}\nTotale: € {float(b.get('price') or 0):.2f}   ·   {b['code']}")
        self._update_buttons()

    def _set_actions_disabled(self):
        for button in self._action_buttons(): button.configure(state='disabled')
    def _update_buttons(self,status=None):
        if not hasattr(self,'btn_arrivo'): return
        if self.view.get()=='history': self.action_frame.pack_forget()
        elif not self.action_frame.winfo_manager(): self.action_frame.pack(side='bottom',fill='x',before=self.summary_frame,pady=(6,0))
        self._set_actions_disabled()
        if not self._can_act(): return
        status=self.current_booking['status']; self.btn_edit.configure(state='normal')
        if status=='confermata': self.btn_arrivo.configure(state='normal')
        if status=='checkin': self.btn_partenza.configure(state='normal'); self.btn_riporta.configure(state='normal')
        if status in ('checkin','pagato'): self.btn_reprint.configure(state='normal')
        if status in ('confermata','checkin','pagato'): self.btn_close.configure(state='normal')

    def _segna_arrivo(self):
        if self._can_act() and self.current_booking['status']=='confermata' and messagebox.askyesno('Conferma arrivo','Registrare l’arrivo adesso e stampare il biglietto?'): self._advance_booking(dict(self.current_booking))
    def _segna_partenza(self):
        if self._can_act() and self.current_booking['status']=='checkin' and messagebox.askyesno('Conferma pagamento','Chiudere la sosta adesso, ricalcolare il totale e segnare pagato?'): self._advance_booking(dict(self.current_booking))
    def _riporta_confermata(self):
        if not self._can_act() or self.current_booking['status']!='checkin': return
        if not messagebox.askyesno('Annulla Arrivo','Riportare la prenotazione a Prenotata? Gli orari registrati rimangono invariati.'): return
        self._scan_busy=True; self._set_actions_disabled()
        def success(booking): self._scan_busy=False; self.saved_booking(booking); self.notify('Arrivo annullato.')
        def failure(message): self._scan_busy=False; self._update_buttons(); self.notify(message,False)
        self.api.update(self.current_booking['id'],{'status':'confermata'},callback=success,error_callback=failure)

    def _close_local(self):
        if not self._can_act(): return
        b=dict(self.current_booking)
        if not messagebox.askyesno('Archivia prenotazione',f"Spostare {b['code']} nelle storiche di questo PC?\nLo stato sul sito resta {b['status']}. Nessun pagamento viene registrato."): return
        try: self.archive.close(b['code'])
        except OSError as exc: self.notify('Archiviazione non riuscita: '+str(exc),False); return
        self.current_booking=None; self._render_list(); self._render_detail(); self.notify('Prenotazione archiviata solo su questo PC.'); self._focus_scanner()

    def _new_booking(self):
        if self._scan_busy: return
        if self._editor: self._editor.lift(); return
        self._show_section('bookings')
        self._editor=BookingEditor(self); self._update_buttons()
    def _edit_booking(self):
        if self._can_act(): self._editor=BookingEditor(self,dict(self.current_booking)); self._update_buttons()
    def saved_booking(self,booking,created=False):
        self._revision+=1; self.view.set('active'); self._calendar_filter=None; self.filter.set(''); self.current_booking=booking
        self._remember(booking); self._render_list(); self._render_detail(); self._flash_row(booking['id'])
        self.notify(('Prenotazione creata: ' if created else 'Modifiche salvate: ')+booking['code']); self._focus_scanner()
    def _flash_row(self,booking_id):
        iid=str(booking_id)
        if not self.tree.exists(iid):return
        booking=next((b for b in self.all_bookings if str(b['id'])==iid),None)
        if booking:self.tree.item(iid,tags=(booking['status'],))
        self.tree.selection_set(iid);self.tree.see(iid)
        # Keep the actual status colour immediately, including while selected.

    def _printer_settings(self):
        if self._editor: return
        dialog=tk.Toplevel(self.root); dialog.title('Stampante USB — 80 mm'); dialog.transient(self.root)
        try: names=receipt.printers()
        except Exception as exc: dialog.destroy(); messagebox.showerror('Stampanti',str(exc)); return
        ttk.Label(dialog,text='Seleziona la stampante termica USB:',font=('Segoe UI',16,'bold')).pack(padx=20,pady=12)
        selected=tk.StringVar(value=receipt.configured_printer())
        combo=ttk.Combobox(dialog,textvariable=selected,values=names,state='readonly',width=40,font=('Segoe UI',20)); combo.pack(padx=20,pady=8)
        status_text=tk.StringVar()
        ttk.Label(dialog,textvariable=status_text,wraplength=650,font=('Segoe UI',14)).pack(padx=20,pady=10)
        def refresh_status(event=None):
            try: status_text.set(receipt.printer_status(selected.get())['message'] if selected.get() else 'Seleziona una stampante.')
            except Exception as exc: status_text.set(str(exc))
        combo.bind('<<ComboboxSelected>>',refresh_status)
        def test():
            if selected.get() not in names: return
            if self._printing: self.notify('Stampa già in corso.',False); return
            try: receipt.save_printer(selected.get())
            except OSError as exc: messagebox.showerror('Stampante',str(exc)); return
            self._print_booking({'_test_print':True}); refresh_status()
        def save():
            if selected.get() in names:
                try: receipt.save_printer(selected.get())
                except OSError as exc: messagebox.showerror('Stampante',str(exc)); return
                dialog.destroy(); self._focus_scanner()
        actions=ttk.Frame(dialog); actions.pack(fill='x',padx=16,pady=16)
        ttk.Button(actions,text='Aggiorna stato',command=refresh_status).pack(side='left',padx=4)
        ttk.Button(actions,text='Prova stampa',command=test).pack(side='left',padx=4)
        ttk.Button(actions,text='Salva e chiudi',command=save).pack(side='left',padx=4)
        refresh_status(); dialog.grab_set()
    def _reprint(self):
        if not self._can_act(): return
        if self._printing: self.notify('Invio alla stampante in corso. Attendi prima di ristampare.',False); return
        if self.current_booking['status'] in ('checkin','pagato'): self._print_booking(dict(self.current_booking))
    def _handle_exit(self,booking):
        setting='print_hourly_exit' if booking.get('local_hourly') else 'print_booking_exit'
        if operating.load()[setting]:self._print_booking(booking);return
        self._show_payment_notice(booking)

    def _show_payment_notice(self,booking):
        previous=getattr(self,'_payment_notice',None)
        if previous is not None and previous.winfo_exists():previous.destroy()
        notice=tk.Frame(self.root,bg='#fff4d6',highlightthickness=3,highlightbackground='#b28b26');self._payment_notice=notice
        notice.place(relx=.5,rely=.22,anchor='n')
        tk.Label(notice,text='PAGAMENTO REGISTRATO',font=('Segoe UI',18,'bold'),bg='#fff4d6').pack(padx=30,pady=(18,4))
        tk.Label(notice,text=f"€ {float(booking['price']):.2f}".replace('.',','),font=('Segoe UI',34,'bold'),bg='#fff4d6').pack(padx=30)
        tk.Label(notice,text=str(booking.get('plate') or '')+' · '+str(booking.get('code') or '')+'\nChiusura automatica tra 10 secondi',font=('Segoe UI',13),bg='#fff4d6').pack(padx=25,pady=8)
        ttk.Button(notice,text='Chiudi',command=notice.destroy).pack(pady=(0,12))
        self.root.after(10000,lambda:notice.destroy() if notice.winfo_exists() else None)
        # No grab, focus change or editor lock: rapid scans continue normally.

    def _print_booking(self,booking):
        if self._printing: self._print_pending.append(dict(booking)); return
        self._printing=True
        def work():
            try:
                if booking.get('_test_print'): receipt.print_test()
                else: receipt.print_receipt(booking)
            except Exception as exc: self._callbacks.put(lambda message=str(exc),data=dict(booking): self._print_failed(data,message))
            finally: self._callbacks.put(self._print_finished)
        threading.Thread(target=work,daemon=True).start()
    def _print_failed(self,booking,message):
        saved='' if booking.get('_test_print') else '\nLa sosta/prenotazione è già salvata. Non scansionare per cambiare stato: usa Ristampa dopo aver risolto il problema.'
        if booking.get('_monthly_payment'): saved='\nIl pagamento mensile è già salvato. Riapri il mese pagato e usa Ristampa ricevuta dopo aver risolto il problema.'
        if booking.get('_convention_ticket'): saved='\nL’ingresso convenzione è già salvato. Selezionalo in Convenzione e usa Ristampa biglietto d’ingresso dopo aver risolto il problema.'
        self.notify('Stampa non riuscita: '+message,False)
        messagebox.showerror('Stampa non riuscita',message+saved,parent=self.root)

    def _print_finished(self):
        self._printing=False
        if self._print_pending: self._print_booking(self._print_pending.pop(0))
