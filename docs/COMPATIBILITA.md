# Compatibilità tra desktop e plugin

| Utilizzo | Desktop | Plugin | Bridge |
|---|---|---|---|
| Parcheggio orario, convenzioni, anagrafica | Accosta ccà 1.2.0 | Non necessario | Non necessario |
| Prenotazioni giornaliere locali | Accosta ccà 1.2.0, modalità locale | Non necessario | Non necessario |
| Prenotazioni collegate al sito | Accosta ccà 1.2.0, modalità sito | Accosta ccà Plugin 3.8.1 | API HTTPS configurata sul sito |
| Prenotazioni solo dal sito | Non necessario | Accosta ccà Plugin 3.8.1 | Non necessario |

Progetti:

- [Desktop Accosta ccà](https://github.com/nanello/accostacca)
- [Plugin Accosta ccà](https://github.com/nanello/accostacca-plugin)

Il desktop ha una numerazione propria (1.2.0), il plugin un'altra (3.8.1): non devono coincidere. Questa è la coppia prevista per il protocollo corrente; il collaudo del sito completo e del recapito SMTP va svolto nella propria installazione.

In modalità locale le prenotazioni restano nel PC e non sono inviate al sito. Cambiare modalità non trasferisce dati. In modalità sito il desktop legge e aggiorna le prenotazioni tramite il bridge: configurare URL e chiave privata secondo la documentazione del plugin. Non viene eseguita una sincronizzazione automatica dell'archivio locale.

Il ponte è disponibile come esempio senza credenziali nella cartella bridge della repo plugin. La chiave deve essere configurata privatamente sul server e nel desktop; non va pubblicata su GitHub.
