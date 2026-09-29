# M04 — Adattatori e integrazione funzionale

**Obiettivo:** implementare contratti e integrazione dei runtime, indipendentemente dalla capacità dell'hardware disponibile.
**Dipende da:** M02. Il campione preparato da M03 servirà alle prove reali.
**Riferimenti PDF:** Adattatori; Candidati da confrontare; Pipeline; Rischi e misure PoC (pp. 9–14, 20–21).

## Attività

- [ ] Collegare gli adattatori minimi: faster-whisper con VAD, pyannote con voci anonime, embedding e client vLLM con JSON validato da Pydantic.
- [ ] Verificare con fake contratti, output validati, errori e sequenza delle fasi, inclusi unload, cache CUDA e controllo VRAM; usare il proxy ristretto per il controllo vLLM.
- [ ] Verificare segmenti, turni anonimi e descrizioni visive senza attribuire identità o luoghi non verificati.
- [ ] Preparare prove reali riproducibili per modelli selezionati dal registro e profili configurabili, partendo dalla macchina disponibile.
- [ ] Raccogliere, quando si eseguono prove reali, tempi, VRAM e qualità come dati del profilo; registrare incompatibilità o memoria insufficiente senza ridurre il supporto previsto per altri hardware.
- [ ] Provare un primo backup/ripristino di database e fotogrammi; registrare le decisioni in `docs/decisions/`.

## Domande da fare qui

Quali modelli configuriamo per le prime prove? Confermiamo modello e dimensione degli embedding prima delle colonne definitive? La scelta vale per la configurazione iniziale e conserva il percorso di migrazione previsto. Runtime aggiuntivi richiedono approvazione delle dipendenze.

## Completata quando

Gli adattatori sono implementati e i test con fake verificano contratti, validazione e gestione degli errori. Le prove reali hanno istruzioni riproducibili e uno stato esplicito, anche se ancora da eseguire. Benchmark e disponibilità di una GPU adeguata non bloccano M05; l'attivazione dei singoli modelli e di `coresident` resta subordinata alle verifiche del relativo profilo.
