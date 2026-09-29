# M02 — Configurazione, modelli e tracciabilità

**Obiettivo:** rendere configurabile il sistema prima di introdurre i runtime.
**Dipende da:** M01.
**Riferimenti PDF:** Profili hardware; Registro modelli; Esecuzioni di analisi; Parametri da backend (pp. 4–5, 8–11, 16–17).

## Attività

- [ ] Implementare `SystemSetting` tipizzato con storico ed effetto, `HardwareProfile`, prompt versionati e hash della configurazione.
- [ ] Rappresentare capacità e assegnazioni GPU senza nomi di schede o tagli di VRAM nel codice; il profilo iniziale da 12 GB è un record modificabile, affiancabile a profili professionali e multi-GPU.
- [ ] Definire `Archive`, `Video`, `AnalysisRun`, `PipelineStep`, `Correction` e struttura dei lotti; introdurre i dati derivati nelle milestone pertinenti.
- [ ] Creare registro modelli con tipo, runtime, percorso, revisione, checksum, quantizzazione, parametri validati, licenza, VRAM misurata e profili abilitati.
- [ ] Implementare importazione da cartella locale o Hugging Face sulla coda `maintenance`, proteggendo i token; attivazione subordinata a verifica di licenza e benchmark.
- [ ] Definire interfacce degli adattatori e fake; impedire sostituzione dei modelli in uso e cancellazione di quelli referenziati da run pubblicate.
- [ ] Gestire run separate di confronto e pubblicazione esplicita, conservando i riferimenti alla configurazione sui dati prodotti.

## Domande da fare qui

Chi può importare, approvare e pubblicare? Come verranno forniti eventuali token e modelli con accesso condizionato?

## Completata quando

Admin e test dimostrano validazione, storico, versionamento e isolamento delle run. Un modello importato non diventa automaticamente attivo; analisi e chat restano offline.
