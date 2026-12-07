# Aggiornamento Garage Primavera 1.1.1 — 7 dicembre 2026

Correzione software delle impostazioni operative: pulsante Nuova tariffa visibile, comandi Sposta su / Sposta giù con ordine persistente, pulsanti convenzioni su due righe senza testi tagliati. Le soste già entrate conservano la propria tariffa. Nessuna modifica al plugin, al bridge o al sito.

Per aggiornare dalla 1.1.0: salvare un backup completo dalle impostazioni, chiudere Garage Primavera ed eseguire `Installa-Garage-Primavera-1.1.1.exe` sullo stesso PC e account Windows. Non disinstallare e non cancellare la cartella dati. Per versioni precedenti alla 1.1.0 resta il requisito del plugin 3.8.0 per il nuovo flusso di chiusura delle prenotazioni.

Il pacchetto è utilizzabile anche per una nuova installazione, senza dati o credenziali incorporati. Programma e dati sono separati; configurazione iniziale e personalizzazioni si impostano sul nuovo PC. La guida al recupero è `RIPRISTINO-E-INSTALLAZIONE.md`.

Verifiche: 21 gruppi di regressione Python; prova reale degli installer 1.1.0 → 1.1.1 con clienti, pagamento mensile, sosta oraria, convenzione, password, collegamento protetto e impostazioni personalizzate; verifica del pacchetto compilato con dati isolati; conservazione dati dopo disinstallazione di prova. Report in `production-regression-results.json` e `upgrade-1.1.1-results.json`.

Le prove non inviano stampe fisiche o email e non modificano il sito live. Il pacchetto Windows non ha una firma digitale commerciale.
