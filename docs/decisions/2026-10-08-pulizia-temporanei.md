# Pulizia dei temporanei dopo l'indicizzazione

**Data:** 2026-10-08.

## Decisione

La pulizia è una fase riprendibile per video, eseguita solo per unità indicizzate
di lotti terminali. Il valore `cleanup_temporary_files` viene fissato sul lotto
al primo avvio: cambiarlo ha effetto sul prossimo lotto. Un job periodico in
`maintenance` riprende gli errori transitori con il backoff e il limite di
tentativi già configurati. `cleanup_cron` e `cleanup_batch_limit` sono
parametri amministrabili.

Si eliminano solo `audio.wav`, gli audio provvisori e i JPEG provvisori con
nomi generati dal preprocessing. I fotogrammi finali referenziati dalle scene
restano disponibili. La pulizia opera nella directory di lavoro, verifica che
non si sovrapponga a un archivio e non segue link simbolici. Un errore viene
registrato in `PipelineStep` senza annullare l'indicizzazione o lo stato del
lotto. Un preprocessing ripetuto non ricrea l'audio di un video già indicizzato.

## Motivo e verifica

Il volume degli audio estratti può crescere senza migliorare la ricerca una
volta che l'indice è completo. La scelta per lotto rende prevedibile il
comportamento quando un operatore cambia impostazione durante una run. Test
con PostgreSQL e file locali verificano rimozione selettiva, idempotenza,
protezione dai link simbolici e retry; la prova di volumi reali resta aperta.
