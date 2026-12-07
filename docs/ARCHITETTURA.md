# Architettura e dati

`launcher.py` configura l'applicazione prima del caricamento del client API. `reception_app.py` e i moduli UI gestiscono le sezioni; gli store separati persistono clienti, soste orarie, convenzioni e archivio locale in SQLite. `operating_settings.py` valida e salva le personalizzazioni; tariffe e tolleranza sono fotografate sulle soste all'ingresso per preservarne le condizioni.

`settings_store.py` protegge la chiave API con DPAPI per l'account Windows corrente. Su un altro PC/account occorre reinserirla. La password amministratore è conservata con hash e sale. La scelta del profilo dipendente senza password è attribuzione operativa, non autenticazione forte.

`receipt.py`, `convention_receipt.py` e `customer_card.py` generano le immagini. Il client online `api.py` usa un bridge dedicato non incluso in questa repo; la logica tariffaria delle prenotazioni online resta sul server.

Il programma resta un'applicazione per singolo archivio locale. Non usare lo stesso SQLite da più PC via cartelle di rete o sincronizzazione cloud. I backup locali non sostituiscono il backup del database WordPress.

Da 1.2.0 `BookingApp` sceglie una sola implementazione per sessione: `APIClient` per il sito oppure `LocalBookingClient` per `LocalBookingStore`. L'adapter locale conserva lo stesso contratto a callback e lavora in thread separati dal thread Tk. Il backend usa connessioni SQLite brevi, transazioni immediate, chiavi idempotenti e firme dei preventivi. Il calcolo giornaliero è deterministico, in centesimi interi, con condizioni congelate per prenotazione. Il cambio modalità al riavvio evita di mescolare gli ID o le risposte delle due origini.

La cartella sorgente e le risorse sono separate dai dati. Per sviluppare senza toccare dati operativi utilizzare sempre `ACCOSTA_DATA_DIR`. Il comando `--verifica-pacchetto percorso-report.json` sul launcher compilato esegue un controllo con dati temporanei, senza rete o stampe fisiche.
