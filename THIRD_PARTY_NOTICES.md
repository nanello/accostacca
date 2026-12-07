# Risorse e dipendenze

I testi disponibili delle licenze delle dipendenze sono conservati in `third_party_licenses/`. Questi testi non attribuiscono al codice originale la licenza di una dipendenza.

Tra le dipendenze figurano Python/Tcl/Tk, requests, Pillow, qrcode, tkcalendar, Babel, tzdata e le dipendenze transitive elencate nel lock file. tkcalendar include la GNU GPLv3. PyInstaller e NSIS sono strumenti di build con licenze proprie. I futuri distributori devono conservare gli avvisi applicabili e verificare le condizioni delle versioni che distribuiscono.

Il nome e il marchio Garage Primavera non vengono concessi per promuovere autorimesse diverse. Per altri utilizzi impostare i propri dati aziendali.

`assets/logo.png`, `src/receipt-logo.png` e `src/garage.ico` usano il logo approvato il 7 dicembre 2026: il nome Accosta ccà e un monogramma A dalla traversa curva, in bianco e nero, generati con imagegen. L'icona Windows contiene soltanto il simbolo. Queste risorse sono incluse nella licenza GPLv3 del progetto. Prompt e metodo sono riportati in `assets/PROVENIENZA.md`.

I sorgenti Python non modificati di tkcalendar 1.6.1 sono inclusi in `third_party_sources/`, con licenza e metadati originali. Rigenerarli quando si cambia la versione della dipendenza nel build.
