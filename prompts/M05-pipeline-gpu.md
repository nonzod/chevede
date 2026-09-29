# M05 — Pipeline GPU affidabile

**Obiettivo:** implementare elaborazione a lotti riprendibile su hardware configurabile.
**Dipende da:** M03 e M04, senza dipendenza dai risultati dei benchmark.
**Riferimenti PDF:** Gestione della GPU; Code e worker; Pipeline di analisi (pp. 4–7, 11–13, 17).

## Attività

- [ ] Implementare `build_batch` per durata configurabile e `run_batch`, con un worker per GPU, `CUDA_VISIBLE_DEVICES` e lock `gpu:<n>`.
- [ ] Eseguire audio (ASR → diarizzazione → blocchi), embedding trascrizioni, visiva, embedding descrizioni e indicizzazione, salvando segmenti e blocchi distinti.
- [ ] Applicare strategia da profilo: `phased` come default; `coresident` abilitabile soltanto dopo misure favorevoli.
- [ ] Pilotare vLLM tramite proxy limitato a start/stop/inspect; verificare unload e VRAM fra le fasi.
- [ ] Gestire stop ai confini delle unità, ripresa, errori parziali, retry transitori con backoff e `retry_stalled_jobs` su `maintenance`.
- [ ] Pulire audio e temporanei secondo configurazione, preservando i fotogrammi.

## Domande da fare qui

Quali parametri usiamo nella prima installazione? Quanto spazio riserviamo agli artefatti e quando conserviamo i temporanei per diagnosi? Queste scelte restano configurabili per ogni installazione.

## Completata quando

Con fake e test su PostgreSQL sono verificati zero/una/più GPU configurate, capacità diverse, memoria insufficiente, assenza di contesa sulla stessa GPU, crash e ripresa senza duplicati, stop controllato e lotto completato con errori. La verifica sul profilo reale è tracciata separatamente e richiesta prima di usare quella configurazione in produzione.
