# Recupero dei job interrotti

## Decisione

`retry_stalled_jobs`, sulla coda `maintenance`, recupera i job in stato `doing`
associati a worker senza heartbeat recente o privi di worker. La durata del
job non determina lo stallo: un lotto lungo con heartbeat attivo resta intatto.
La pianificazione viene registrata all'avvio del worker di manutenzione.

La selezione usa la query heartbeat di Procrastinate e le sue funzioni SQL di
retry/fine job, nella stessa transazione Django. `FOR UPDATE SKIP LOCKED`
impedisce a due recuperi di modificare contemporaneamente lo stesso job;
l'heartbeat viene ricontrollato prima della transizione. Il job mantiene ID,
argomenti, priorità, sotto-coda e lock. Per `run_batch` si verifica inoltre che
coda e lock corrispondano alla GPU negli argomenti: una discordanza va in errore.

Il recupero stesso non prende un lock di coda unico: se morisse detenendolo,
impedirebbe ai recuperi successivi di partire. La mutua esclusione sulle righe
dei job è sufficiente per questa operazione. I lotti continuano a usare il
lock Procrastinate `gpu:<n>`; non si aggiungono lock distribuiti per la GPU.

Si riutilizzano limite tentativi e backoff configurabili. Al limite il job
diventa `failed`; un eventuale lotto ancora in attesa/in corso diventa anch'esso
in errore. Le richieste di annullamento vengono rispettate. Un job già terminato
o già riaccodato non viene ritentato dal recupero.

Riferimento: [recupero dei job interrotti in Procrastinate](https://procrastinate.readthedocs.io/en/stable/howto/production/retry_stalled_jobs.html).
Si usa il criterio heartbeat della libreria; questo non prova la terminazione
fisica di un processo isolato dalla rete o bloccato nel runtime CUDA. Il collaudo
di tali guasti resta pendente e non si dichiara certificata l'assenza di
sovrapposizione fisica in quelle condizioni.

## Parametri

| Impostazione | Default | Effetto |
|---|---|---|
| `worker_heartbeat_interval_seconds` | 10 | riavvio worker |
| `worker_stalled_timeout_seconds` | 120 | riavvio worker |
| `stalled_recovery_cron` | `*/2 * * * *` | riavvio worker |
| `stalled_recovery_batch_size` | 100 | subito |

Intervalli e dimensione sono interi positivi; la soglia di stallo deve superare
l'intervallo heartbeat. La sintassi cron viene validata prima di avviare il
worker. Riavviare tutti i worker quando si cambia la soglia, così pruning e
recupero usano lo stesso valore. Nessuna nuova dipendenza.

## Verifiche e ripresa

Test su PostgreSQL: heartbeat attivo, assente e scaduto; backoff, idempotenza,
esaurimento dei tentativi, annullamento, limite per passaggio, routing GPU errato,
recupero del job di manutenzione stesso, concorrenza con righe già bloccate e
registrazione periodica valida/non valida.

Suite completa: 178 test superati anche nell'immagine ricostruita senza mount
del sorgente; `ruff`, formattazione e `mypy` superati. Quattro impostazioni
aggiunte dal seed, senza migrazioni nuove. Worker CPU e web aggiornati:
registrazione cron verificata e prima esecuzione periodica (job 19) riuscita
sulla coda reale, senza job interrotti da recuperare.

Restano gestione degli errori ordinari di inizializzazione/uscita del controllore
(questo recupero considera solo job `doing`), azioni admin, avvio automatico dei
lotti, `coresident`, pulizia dei temporanei e prove di crash su GPU reale.
M05 resta incompleta.
