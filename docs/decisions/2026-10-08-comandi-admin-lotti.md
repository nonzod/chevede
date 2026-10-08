# Comandi admin dei lotti

## Decisione

La lista dei lotti nell'admin espone sospensione, stop, ripresa e rilancio delle
unità in errore. I comandi sono riservati al superutente attivo, secondo il
ruolo operativo unico già concordato. Gli utenti staff ordinari non possono
invocarli, neppure chiamando direttamente il servizio.

Le run devono essere in corso e non pubblicate. I campi dei lotti rimangono
in sola lettura: le transizioni passano dai comandi validati.

| Comando | Stati ammessi | Effetto |
|---|---|---|
| Sospendi | in attesa, in corso | annulla i job ancora in attesa; se attivo, richiede la pausa al confine dell'unità |
| Ferma | in attesa, in corso, sospeso | stesso confine di arresto; conserva risultati e unità completate |
| Riprendi | sospeso, fermato | rimuove i flag e accoda un job sulla GPU assegnata |
| Rilancia | errore, completato con errori | reimposta le sole unità fallite/interrotte e i tentativi del controllore; accoda la ripresa |

Se il lotto non ha ancora una GPU, ripresa e rilancio lo rendono disponibile
al dispatcher periodico e l'admin segnala l'attesa dell'assegnazione.
Una ripresa viene rifiutata finché il job precedente è `doing`, anche quando
il lotto risulta già sospeso ma il worker sta ancora scaricando i modelli.

## Atomicità e storico

I comandi bloccano run, lotto e job interessati nella transazione Django.
I job `todo` vengono annullati con la funzione di Procrastinate, senza
cancellarli dallo storico. Non si interrompe un job `doing` a metà file.
Accodamento, stato e `LogEntry` admin sono atomici: un errore di accodamento
annulla l'intero comando, comprese le cancellazioni dei job in attesa.

Lo storico registra autore, comando, lotto, nuovo job, errore e tentativi del
controllore precedenti; per il rilancio conserva anche ID, stato, tentativi e
messaggio delle unità reimpostate. Le unità complete non vengono modificate.

Il worker salva soltanto i campi operativi che aggiorna: il salvataggio finale
non sovrascrive richieste di stop/sospensione arrivate nel frattempo. Un lotto
che ha appena completato l'ultima unità può risultare completo anche se una
richiesta di stop è arrivata durante quel salvataggio; non resta lavoro da
interrompere.

## Verifiche

208 test PostgreSQL superati, inclusi permessi e azioni HTTP admin, stop con
job attivo, pausa al confine dell'unità, ripresa, conservazione dei passi
completi, rilancio dopo errore del controllore, rollback e protezione delle
run pubblicate. `ruff`, formattazione e `mypy` superati. Nessuna nuova
dipendenza, impostazione o migrazione.

Suite ripetuta nell'immagine finale senza mount del sorgente: 208 test passati.
Web e worker CPU locali ricostruiti e aggiornati; controllo Django superato.

Restano strategia `coresident`, pulizia dei temporanei, coordinamento con
utenti/chat, stima dell'avanzamento e collaudi reali dei runtime. M05 e M08
restano incomplete.
