# M05 — Pipeline GPU affidabile

**Obiettivo:** implementare elaborazione a lotti riprendibile su hardware configurabile.
**Dipende da:** M03 e M04, senza dipendenza dai risultati dei benchmark.
**Riferimenti PDF:** Gestione della GPU; Code e worker; Pipeline di analisi (pp. 4–7, 11–13, 17).

## Attività

**2026-10-08:** strategia `coresident` implementata nel runtime, con vLLM
residente tra le unità, ammissione VRAM combinata e chiusura alla fine del job.
Il benchmark combinato è richiesto per snapshot e GPU prima dell'avvio.
215 test passati complessivamente; misura reale della combinazione ancora pendente.
Vedi [decisione](../docs/decisions/2026-10-08-coresident-runtime.md).

**2026-10-08:** pulizia selettiva degli audio e dei file provvisori dopo
l'indicizzazione, con scelta fissata sul lotto, retry periodico e fotogrammi
conservati. 211 test passati; controlli statici e migrazione coerenti.
Vedi [decisione](../docs/decisions/2026-10-08-pulizia-temporanei.md).

**Ulteriore avanzamento 2026-10-08:** comandi admin di sospensione, stop,
ripresa e rilancio verificati, con permessi superutente, storico e atomicità
di stato/coda. 208 test passati; richieste concorrenti preservate dal worker.
Vedi [decisione](../docs/decisions/2026-10-08-comandi-admin-lotti.md).

**2026-10-08:** assegnazione automatica periodica dei lotti pronta. Creazione,
assegnazione GPU e accodamento atomici; carico stimato per durata e rispetto di
stop/sospensione. 198 test passati, inclusi dispatcher concorrenti, rollback e
GPU con capacità diverse o insufficienti.
Vedi [decisione](../docs/decisions/2026-10-08-distribuzione-automatica-lotti.md).

**Ulteriore avanzamento 2026-10-07:** errori di inizializzazione/uscita del
controllore persistiti, retry transitori limitati e accodamento atomico con la
transazione Django anche dal worker. Stop/sospensione prima del caricamento e
ripresa dopo errore di uscita verificati con fake. Vedi
[decisione](../docs/decisions/2026-10-07-errori-controllore.md).

**2026-10-07:** recupero periodico `retry_stalled_jobs` implementato con
heartbeat, backoff, limite tentativi, transazioni e conservazione di coda/lock.
Configurazione cron/heartbeat amministrabile. Vedi
[decisione e verifiche](../docs/decisions/2026-10-07-recupero-job-interrotti.md).
Restano errori ordinari del controllore, azioni admin e prove reali dei guasti.

**Stato corrente 2026-10-01:** `run_batch` collega le fasi e la persistenza,
con ripresa, errori parziali, retry transitori, flag di stop/sospensione e proxy
vLLM ristretto. 167 test passati; controlli statici e migrazioni coerenti.
Le note successive documentano gli incrementi precedenti.
Vedi [esecuzione e limiti](../docs/decisions/2026-10-01-esecuzione-lotti-e-proxy.md).

**Routing autorizzato 2026-10-01:** sotto-code `gpu:<n>` e lock omonimi;
worker vincolato a un solo indice fisico, configurazioni discordanti rifiutate.
Dieci test dedicati; suite completa 140 test passati. `run_batch` resta pendente.

**Ulteriore avanzamento 2026-10-01:** commit atomici ASR, diarizzazione/blocchi,
descrizioni per scena ed embedding; operazioni audio/embedding collegate agli
adattatori già caricati. Test dal salvataggio fino alla ricerca pubblicata,
rollback e ripresa senza ripetere l'inferenza. Ancora da collegare a `run_batch`.
Vedi [persistenza analisi](../docs/decisions/2026-10-01-persistenza-analisi.md).

**2026-10-01:** `build_next_batch` e job CPU `build_batch` implementati e
verificati su PostgreSQL: lotti per durata, idempotenza, video lunghi interi,
preprocessing obbligatorio e zero GPU. Controllore locale testato con fake.
La prima attività resta incompleta: mancano assegnazione GPU e `run_batch`.

- [x] Implementare `build_batch` per durata configurabile e `run_batch`, con un worker per GPU, `CUDA_VISIBLE_DEVICES` e lock `gpu:<n>`.
- [x] Eseguire audio (ASR → diarizzazione → blocchi), embedding trascrizioni, visiva, embedding descrizioni e indicizzazione, salvando segmenti e blocchi distinti.
- [x] Applicare strategia da profilo: `phased` come default; `coresident` abilitabile soltanto dopo misure favorevoli. Runtime verificato con fake; misura reale ancora pendente prima di attivare il profilo.
- [x] Pilotare vLLM tramite proxy limitato a start/stop/inspect; verificare unload e VRAM fra le fasi (test con fake; prova reale pendente).
- [x] Accodare automaticamente i lotti pronti e gestire gli errori di inizializzazione/uscita del controllore.
- [x] Gestire stop ai confini delle unità, ripresa, errori parziali, retry transitori con backoff e `retry_stalled_jobs` su `maintenance` (verifiche funzionali con fake; guasti GPU reali ancora da collaudare).
- [x] Pulire audio e temporanei secondo configurazione, preservando i fotogrammi. Verifica con fake e PostgreSQL; volumi reali ancora da provare.

## Domande da fare qui

Quali parametri usiamo nella prima installazione? Quanto spazio riserviamo agli artefatti e quando conserviamo i temporanei per diagnosi? Queste scelte restano configurabili per ogni installazione.

## Completata quando

Con fake e test su PostgreSQL sono verificati zero/una/più GPU configurate, capacità diverse, memoria insufficiente, assenza di contesa sulla stessa GPU, crash e ripresa senza duplicati, stop controllato e lotto completato con errori. La verifica sul profilo reale è tracciata separatamente e richiesta prima di usare quella configurazione in produzione.
