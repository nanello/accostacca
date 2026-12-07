# Ripristino dati e installazione

## Backup completo dei dati

In Impostazioni, dopo l'accesso amministratore, scegliere **Salva un backup dei dati**. Conservare lo ZIP anche su un supporto esterno. Contiene database locali, configurazioni, personalizzazioni e logo. Non contiene il database del sito WordPress: le prenotazioni online richiedono un backup separato del sito.

Per ripristinare non esiste attualmente un pulsante di importazione dello ZIP completo:

1. Chiudere completamente Garage Primavera.
2. Premere Win+R, inserire `%LOCALAPPDATA%\AccostaCca` e confermare.
3. Rinominare la cartella `Dati` in `Dati-prima-ripristino-DATA-ORA` e conservarla, per poter annullare il ripristino.
4. Creare una nuova cartella `Dati` ed estrarvi il contenuto dello ZIP. I file `.sqlite3` e `.json` devono essere direttamente dentro `Dati`, non in una sottocartella.
5. Aprire il programma con la versione che ha creato il backup oppure una successiva compatibile. Controllare clienti, pagamenti, soste aperte e impostazioni prima di tornare operativi.
6. Su un altro PC/account Windows reinserire il collegamento al sito e la chiave API; verificare anche la stampante. La chiave salvata è protetta per l'account Windows originale.

Si torna ai dati del momento del backup: le operazioni locali successive non sono contenute nella copia. Il ripristino locale non annulla le operazioni già registrate sul sito. La password amministratore torna a quella presente nel backup.

## Solo personalizzazioni

**Tariffe, convenzioni, azienda e ricevute → Backup impostazioni → Importa impostazioni** accetta il JSON esportato con **Esporta impostazioni**, comprensivo del logo personalizzato. Salvare e riavviare. Questo import non ripristina clienti o pagamenti. Non usare il JSON come se fosse lo ZIP completo o viceversa.

## Programma e nuova installazione

Se è danneggiato solo il programma, reinstallare la versione corretta con il relativo installer; i dati sono separati dai file del programma. Fare comunque prima una copia della cartella dati. Un installer precedente non equivale a un backup dati e non garantisce di leggere un database aggiornato da una versione più recente.

Per un altro computer si prepara, a codice definitivo, un installer Windows contenente soltanto programma e risorse, senza database, password o chiavi del PC operativo. L'installer attuale è già predisposto per questa separazione:

- Programma: `%LOCALAPPDATA%\Programs\Accosta ccà`.
- Dati del singolo account: `%LOCALAPPDATA%\AccostaCca\Dati`.
- Al primo avvio: password amministratore, stampante, eventuale collegamento al sito, poi tariffe/convenzioni/azienda/logo dalle impostazioni.
- Per riutilizzare soltanto la configurazione di un'altra autorimessa: esportare/importare le impostazioni, senza importare lo ZIP completo dei dati.

La versione pubblica Accosta ccà ha un installer autonomo e un archivio separato da Garage Primavera. Non usare l'installer Accosta ccà per aggiornare il programma operativo Garage Primavera. Un backup locale non include il database del sito.
