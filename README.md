# Accosta ccà

<img src="assets/logo.png" alt="Accosta ccà: il logo" width="420">

**Accosta ccà**: un invito a parcheggiare, con un’identità napoletana.

Applicazione Windows per la gestione di un'autorimessa, versione **1.2.0**. Interfaccia Python/Tkinter, archivi SQLite locali, lettore di codici a barre e ricevute termiche.

## Funzioni

- Parcheggio orario con tariffe e tasti configurabili, tolleranza, importi fissi e ticket.
- Convenzioni con predefinita, soglie di durata e stampa ingresso.
- Anagrafica clienti, veicoli, abbonamenti mensili e registrazione dei pagamenti.
- Accessi amministratore/dipendenti, ricerca, scadenze ed esportazione Excel.
- Logo, dati aziendali e testi delle ricevute personalizzabili.
- Collegamento opzionale alle prenotazioni di un plugin WordPress dedicato.
- Prenotazioni giornaliere completamente locali, con archivio SQLite e tariffe configurabili, senza sito o Internet.

Il plugin WordPress e il bridge PHP **non sono inclusi**: la parte locale funziona senza collegamento al sito. Non è un client compatibile automaticamente con qualsiasi plugin di booking. I ticket non sono documenti fiscali.

## Avvio da sorgente

Richiede Windows 10/11 a 64 bit e Python con Tcl/Tk; la compilazione corrente è stata verificata con Python 3.13. La protezione delle credenziali usa Windows DPAPI e la stampa usa le funzioni Windows: macOS/Linux non sono piattaforme supportate.

Da PowerShell, nella cartella della repo:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ACCOSTA_DATA_DIR = Join-Path $PWD 'dati-sviluppo'
.\.venv\Scripts\python.exe src/launcher.py
```

Usare `launcher.py`, che gestisce primo avvio, configurazione e istanza singola. Non usare `main.py` come avvio operativo. La cartella `dati-sviluppo` è esclusa da Git. Senza la variabile d'ambiente i dati sono in `%LOCALAPPDATA%\AccostaCca\Dati`: impostarla sempre quando si sviluppa sul PC operativo.

Al primo avvio scegliere la password amministratore e configurare la stampante; il collegamento online è disattivato. Non esiste una password incorporata. In Impostazioni si possono cambiare azienda, logo, tariffe, convenzioni e ricevute. I dati aziendali, il QR e il collegamento al sito sono inizialmente vuoti: inserire quelli della propria attività.

## Test

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools/run-tests.py
```

I 25 gruppi di test lavorano in cartelle temporanee, senza inviare email o stampe fisiche. Richiedono una sessione Windows con desktop disponibile per Tkinter. Scanner e stampante reali richiedono comunque una prova sul dispositivo.

## Compilazione EXE e installer

```powershell
py -3.13 -m venv .build-venv
.\.build-venv\Scripts\python.exe -m pip install -r requirements-build-lock.txt
.\.build-venv\Scripts\python.exe tools/collect-dependency-source.py
.\.build-venv\Scripts\python.exe tools/build-windows-package.py
.\.build-venv\Scripts\python.exe tools/make-installer.py
```

Per l'ultimo comando installare NSIS 3 e rendere `makensis.exe` disponibile nel PATH, oppure passare `--nsis "C:\percorso\makensis.exe"`. Non occorrono vecchi installer o backup. Il file di versione è `src/app_paths.py`. EXE e runtime finiscono in `release/dist-windows`, l'installer e il manifest in `release/AccostaCca-USB-1.2.0`. Non pubblicare soltanto l'EXE interno senza la sua cartella runtime: distribuire l'installer.

Il build include esclusivamente codice e risorse; i database e le credenziali restano esterni. Gli installer non hanno una firma digitale commerciale. Per gli aggiornamenti chiudere il programma ed eseguire il nuovo installer sullo stesso account Windows, senza cancellare i dati.

## Struttura

- `src/`: applicazione e risorse indispensabili.
- `tests/`: test con dati sintetici.
- `tools/`: test runner, build PyInstaller e installer NSIS.
- `docs/`: ripristino, architettura e note di rilascio.
- `third_party_licenses/`: testi delle licenze delle dipendenze.
- `third_party_sources/`: sorgenti Python non modificati della dipendenza GPL tkcalendar usata dal build.

## Pubblicazione su GitHub e licenza

Caricare il contenuto di questa cartella come radice della repo. Non caricare archivi operativi, esportazioni clienti o la cartella `%LOCALAPPDATA%\AccostaCca`.

Il codice originale e le risorse grafiche generiche del progetto sono distribuiti con **GNU GPLv3 (GPL-3.0-only)**: vedere `LICENSE` e `NOTICE`. Le dipendenze conservano le proprie licenze, incluse in `third_party_licenses/`. Il logo della repo è stato generato appositamente per Accosta ccà e non è il logo aziendale Garage Primavera.

Il nome del progetto è Accosta ccà (slug consigliato: `accostacca`). L'eseguibile è `AccostaCca.exe`, l'installer è `Installa-Accosta-cca-1.2.0.exe` e i dati sono in `%LOCALAPPDATA%\AccostaCca\Dati`. Non è un aggiornamento dell'installazione Garage Primavera: le due applicazioni e i loro archivi sono separati.

## Prenotazioni locali — versione 1.2.0

Alla prima configurazione oppure in Impostazioni amministratore selezionare **Prenotazioni locali (senza sito)**. Nelle impostazioni operative apparirà la scheda **Tariffe giornaliere**, visibile soltanto quando la spunta è attiva. Si possono aggiungere categorie, modificarne prezzo/nome, attivarle, disattivarle e riordinarle. Rimane sempre disponibile **Personalizzato**, con importo fisso.

La tariffa locale usa periodi di 24 ore: prima giornata sempre dovuta; per la frazione residua oltre le 24 ore si applicano tolleranza e supplemento per ora o frazione, con tetto configurabile. Valori iniziali: 60 minuti di tolleranza, 2 €/ora o frazione e massimo 10 € per il residuo inferiore a 24 ore. Con tariffa di 25 €: 24h o 25h = 25 €, 25h01 = 27 €, 32h = 35 €, 48h = 50 €. Ogni prenotazione conserva la propria tariffa e tolleranza anche dopo cambi alle impostazioni.

Elenco, calendario, scanner, entrata/uscita, anteprima, modifica e ricevute usano il backend locale. La chiusura confronta il totale previsto con quello effettivo e permette di correggere l'ora di pagamento. Le prenotazioni locali sono in `prenotazioni-locali.sqlite3`; l'archiviazione dalla lista rimane reversibile tramite ripristino del backup.

Il cambio modalità richiede il riavvio: **non importa, esporta o sincronizza prenotazioni**. La modalità sito continua a usare il bridge configurato; il programma non passa automaticamente da sito a locale quando manca Internet. In locale non sono applicate le regole del sito su checkout entro le 11 o chiusure festive, né sono inviate email di conferma/coupon: l'indirizzo email resta un contatto. Le condizioni locali vanno configurate prima dell'uso.

## Installer e nuova installazione

Da GitHub aprire **Releases**, scegliere la versione e scaricare `Installa-Accosta-cca-1.2.0.exe`. Non scaricare il file EXE interno al runtime e non usare “Download ZIP” per installare il programma: quest'ultimo scarica solo i sorgenti. L'installer è uguale per tutti i PC Windows supportati e non contiene clienti o credenziali. Un nuovo PC avvia la prima configurazione con dati vuoti; sullo stesso PC/account un aggiornamento conserva i dati Accosta ccà.

La repository sorgente esclude gli EXE. Quando il maintainer crea una release deve allegare l'installer e l'archivio `Accosta-cca-1.2.0-sorgenti.zip` prodotti da `tools/make-installer.py`, insieme al manifest. GitHub è soltanto il canale di distribuzione: il programma non richiede un account GitHub per funzionare.

## Plugin WordPress e compatibilità

Per collegare le prenotazioni del sito, il progetto complementare è [Accosta ccà Plugin](https://github.com/nanello/accostacca-plugin). Il plugin e il bridge non sono necessari per usare il desktop con prenotazioni locali.

- [Repo del plugin](https://github.com/nanello/accostacca-plugin)
- [Release del plugin](https://github.com/nanello/accostacca-plugin/releases)
- [Tabella di compatibilità e modalità di utilizzo](docs/COMPATIBILITA.md)
