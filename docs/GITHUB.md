# Caricare la cartella su GitHub

1. Il progetto usa GPLv3, già inclusa in LICENSE. Nome consigliato della repository: `accostacca`.
2. Creare su GitHub una repository vuota, senza README o licenza generati da GitHub.
3. In GitHub Desktop scegliere **File → Add local repository** e selezionare questa cartella.
4. Verificare l'elenco dei file: devono esserci sorgenti, test, risorse, documentazione e script; mai archivi clienti, backup, chiavi o password.
5. Creare il primo commit e usare **Publish repository**, scegliendo la visibilità desiderata. Per renderla pubblica disattivare l'opzione **Keep this code private**.

In alternativa, con Git già installato, da PowerShell nella cartella:

```powershell
git add .
git commit -m "Initial source release 1.2.0"
git remote add origin https://github.com/TUO-ACCOUNT/NOME-REPO.git
git push -u origin main
```

Configurare nome ed email Git secondo le proprie preferenze; per non esporre la propria email personale si può usare l'indirizzo noreply fornito da GitHub. Non sono stati configurati account o remote in questa cartella e non è stato pubblicato nulla automaticamente.

## Allegare il programma installabile

Dopo la pubblicazione dei sorgenti, aprire **Releases → Draft a new release**, usare il tag `v1.2.0` e allegare i file della cartella `release/AccostaCca-USB-1.2.0`. L'installer è `Installa-Accosta-cca-1.2.0.exe`; affiancargli lo ZIP dei sorgenti GPLv3 e il manifest. I file EXE non vanno aggiunti ai commit del codice. Il comando **Code → Download ZIP** scarica i sorgenti, non installa il programma.
