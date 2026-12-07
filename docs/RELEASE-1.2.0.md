# Accosta ccà 1.2.0 — prenotazioni locali

Questa release riguarda esclusivamente il progetto pubblico Accosta ccà. Garage Primavera 1.1.1, il sito, il plugin 3.8.0 e il bridge operativi non vengono modificati. La versione pubblica conserva GPL-3.0-only e logo/icona approvati.

## Attivazione

Prima configurazione oppure Impostazioni amministratore: spuntare **Prenotazioni locali (senza sito)**. In **Modalità prenotazioni, tariffe e ricevute** appare la scheda **Tariffe giornaliere** solo quando la spunta è attiva. Configurare categorie, prezzo/24h, tolleranza, eccedenza e tetto massimo, quindi salvare e riavviare.

La modalità sito è il valore iniziale per compatibilità con Accosta ccà 1.1.1. Le impostazioni 1.1.1 ricevono i nuovi campi mancanti senza perdere personalizzazioni. L'importazione di vecchie impostazioni mantiene il valore iniziale sito: ricontrollare esplicitamente la spunta prima di salvare.

## Calcolo e archivio

Prima giornata sempre dovuta, periodi interi di 24 ore e residuo oltre la tolleranza addebitato per ora o frazione fino al tetto configurato. Valori iniziali 60 minuti, 2 €/ora, tetto 10 €; categorie e importi sono modificabili. Personalizzato è sempre un importo fisso. Non ci sono regole implicite del sito su mattina/festivi.

Le condizioni sono fotografate per prenotazione alla creazione, non ricalcolate sulle impostazioni future. Le date/orari modificati ricalcolano secondo tale fotografia. L'ingresso aggiorna l'arrivo effettivo e il previsto; alla chiusura un totale diverso apre la scelta conferma/correggi orario. Stato e prezzo vengono salvati in un'unica transazione, con controlli contro doppie richieste, modifiche concorrenti e preventivi superati.

`prenotazioni-locali.sqlite3` è incluso nel backup completo dei dati. Elenco e calendario sono quelli consueti; l'archivio della lista locale ha uno scope separato da quello del sito. Cambiare modalità non trasferisce dati. Nessuna chiamata di rete o invio email nella modalità locale; il dato email serve come contatto.

## Distribuzione

Installer: `release/AccostaCca-USB-1.2.0/Installa-Accosta-cca-1.2.0.exe`. Lo stesso file serve per prima installazione e aggiornamento di Accosta ccà sullo stesso account Windows. Non è l'installer di aggiornamento di Garage Primavera. I dati non sono incorporati nell'EXE e la disinstallazione li conserva.

Per GitHub allegare alla release anche lo ZIP sorgenti GPLv3 e il manifest. Test automatici con dati sintetici e stampa/rete simulate; stampante e scanner reali restano da provare sul PC destinatario.
