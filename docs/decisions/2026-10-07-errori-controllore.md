# Errori del controllore e accodamento atomico

Gli errori di inizializzazione e uscita dalle fasi vengono registrati sul lotto,
distinti dagli errori delle singole unità. La migrazione `0017` aggiunge conteggio
degli errori, codice, messaggio e indicazione di transitorietà.

Solo `AnalysisFailure` e `VllmFailure` esplicitamente transitori generano un
retry automatico. Si usano limite tentativi e backoff già amministrabili. Il
conteggio riguarda gli errori del controllore nell'intero lotto: non viene
azzerato quando un'esecuzione riesce. Codice e messaggio correnti vengono
cancellati dopo una ripresa riuscita. Gli errori permanenti, inattesi o con
tentativi esauriti portano il lotto in errore e vengono propagati al job.

Stato del lotto e nuovo job vengono scritti nella stessa transazione Django.
Poiché il worker sostituisce il connector dell'app Procrastinate con un pool
separato, l'accodamento dei lotti usa un `JobManager` con `DjangoConnector`
dedicato. Non viene cambiato il connector globale condiviso dai thread.
Questa scelta si applica anche all'accodamento iniziale dei lotti.

I retry conservano sotto-coda e lock `gpu:<n>`. Un'esecuzione anticipata rispetto
al retry registrato non carica modelli. Stop e sospensione vengono controllati
anche prima di costruire il runtime; i controlli fra unità restano invariati.
I passi già completi vengono conservati, compresi quelli salvati prima di un
errore nell'arresto di vLLM. La ripresa esegue solo i passi mancanti.

## Verifiche

Test con PostgreSQL e runtime finti: inizializzazione transitoria, errore
permanente/inatteso, limite dei tentativi, errore in uscita dalla fase visiva e
ripresa senza ripetere ASR/descrizioni, stop/sospensione prima del caricamento,
rollback contemporaneo di stato e job usando il connector del worker.
Controllo migrazioni coerente; nessuna nuova dipendenza.

Suite completa: 186 test passati, `ruff`, formattazione e `mypy` superati.
Immagini web/worker CPU ricostruite e migrazione `0017` applicata al database
locale; checkpoint chat aggiornati senza modifiche al contratto dei risultati.

Restano avvio automatico dei lotti, azioni admin per ripresa/rilancio,
`coresident`, pulizia dei temporanei e prove dei guasti su runtime reali.
Il recupero degli arresti del processo continua a essere gestito dal job
periodico basato su heartbeat. M05 resta aperta.
