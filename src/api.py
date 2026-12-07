# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Client HTTPS per l'API PHP delle prenotazioni.

Parla con api-prenotazioni.php su Aruba via HTTPS.
Tutte le chiamate usano threading per non bloccare l'UI.
"""

import re
import threading
import requests
from config import API_URL, API_KEY
import os
# The production endpoint is configured on this Windows account at first launch.


def extract_code(raw: str) -> str | None:
    """
    Estrae il codice prenotazione da uno scanner.

    Gli scanner QR leggono l'URL completo:
      https://example.invalid/prenotazione/?code=ABC123&lang=it

    Restituisce solo la parte `code`. Se non è un URL,
    restituisce la stringa pulita (usata per ricerca manuale).
    """
    raw = raw.strip()
    numeric = re.fullmatch(r'\\*([0-9]{5,})\\*',raw)
    if numeric: return numeric.group(1)
    # Some USB readers configured for a US keyboard emit apostrophes on an
    # Italian keyboard. Normalize only a complete GP barcode, never its token.
    scanned = re.fullmatch(r"\\*(GP|OR|CV)[-'’](\d{4})[-'’]([A-Z0-9]+)\\*", raw, re.IGNORECASE)
    if scanned:
        return f"{scanned.group(1).upper()}-{scanned.group(2)}-{scanned.group(3).upper()}"
    m = re.search(r'[?&]code=([A-Za-z0-9-]+)', raw)
    if m:
        return m.group(1).upper()
    if raw and len(raw) >= 3:
        return raw.upper()
    return None


class APIClient:
    """Client leggero per l'API PHP."""

    def __init__(self, dispatch=lambda fn: fn()):
        self.dispatch = dispatch
        self.session = requests.Session()
        self.session.headers.update({"X-API-Key": API_KEY})
        self.session.headers.update({"Content-Type": "application/json"})

    def _call(self, method: str, params: dict = None, json_data: dict = None, callback=None, error_callback=None, timeout=15):
        """Chiamata di rete in background."""
        if not API_URL or not API_KEY:
            if error_callback: self.dispatch(lambda:error_callback('Collegamento al sito non configurato. Apri Impostazioni.'))
            return
        def _do():
            try:
                r = self.session.request(
                    method, API_URL,
                    params=params,
                    json=json_data,
                    timeout=timeout,
                )
                r.raise_for_status()
                data = r.json()
                if callback:
                    self.dispatch(lambda data=data: callback(data))
            except requests.Timeout:
                if error_callback:
                    self.dispatch(lambda msg="Timeout: il sito non risponde": error_callback(msg))
            except requests.ConnectionError:
                if error_callback:
                    self.dispatch(lambda msg="Errore connessione: verifica il sito": error_callback(msg))
            except requests.HTTPError as e:
                status = e.response.status_code if e.response is not None else "?"
                try:
                    detail = e.response.json().get("errore", f"Errore HTTP {status}")
                except Exception:
                    detail = f"Errore HTTP {status}"
                if error_callback:
                    self.dispatch(lambda msg=detail: error_callback(msg))
            except Exception as e:
                if error_callback:
                    self.dispatch(lambda msg=f"Errore: {e}": error_callback(msg))

        threading.Thread(target=_do, daemon=True).start()

    # ── Lettura ──────────────────────────────────────────────────────

    def get_all(self, callback, error_callback=None):
        """Recupera tutte le prenotazioni."""
        self._call("GET", callback=callback, error_callback=error_callback)

    def get_by_id(self, booking_id, callback, error_callback=None):
        """Recupera una prenotazione per ID."""
        self._call("GET", params={"id": booking_id}, callback=callback, error_callback=error_callback)

    def get_by_code(self, code, callback, error_callback=None):
        """Cerca una prenotazione per codice prenotazione."""
        self._call("GET", params={"codice": code}, callback=callback, error_callback=error_callback)

    # ── Scrittura ────────────────────────────────────────────────────

    def update(self, booking_id, data: dict, callback=None, error_callback=None):
        """Aggiorna una prenotazione e ritorna i dati aggiornati."""
        data["action"] = "update"
        def _wrap(resp):
            self.get_by_id(booking_id, callback=callback, error_callback=error_callback)
        self._call("POST", params={"id": booking_id}, json_data=data, callback=_wrap, error_callback=error_callback)

    def advance(self, booking_id, expected_status, callback=None, error_callback=None):
        self._call("POST", params={"id": booking_id}, json_data={"action": "advance", "expected_status": expected_status}, callback=callback, error_callback=error_callback)

    def edit(self, booking_id, changes, expected, callback=None, error_callback=None):
        self._call("POST", params={"id": booking_id}, json_data={"action": "update", "changes": changes, "expected": expected}, callback=callback, error_callback=error_callback)

    def delete(self, booking_id, callback=None, error_callback=None):
        """Elimina una prenotazione."""
        data = {"action": "delete"}
        self._call("POST", params={"id": booking_id}, json_data=data, callback=callback, error_callback=error_callback)

    def create(self, data: dict, callback=None, error_callback=None):
        """Crea una nuova prenotazione."""
        data["action"] = "create"
        self._call("POST", json_data=data, callback=callback, error_callback=error_callback, timeout=45)

    def quote(self, data: dict, callback=None, error_callback=None):
        self._call('POST',json_data=dict(data,action='quote'),callback=callback,error_callback=error_callback)

    def checkout_preview(self, booking_id, effective_at=None, callback=None, error_callback=None):
        payload={'action':'checkout_preview'}
        if effective_at is not None:payload['effective_at']=effective_at
        self._call('POST',params={'id':booking_id},json_data=payload,callback=callback,error_callback=error_callback)

    def checkout(self, booking_id, quote, callback=None, error_callback=None):
        payload=dict(action='checkout',effective_at=quote['effective_at'],signature=quote['signature'],price=quote['price'])
        self._call('POST',params={'id':booking_id},json_data=payload,callback=callback,error_callback=error_callback,timeout=45)
