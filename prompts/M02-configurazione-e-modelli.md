# M02 — Configurazione, modelli e tracciabilità

**Obiettivo:** rendere configurabile il sistema prima di introdurre i runtime.
**Dipende da:** M01.
**Riferimenti PDF:** Profili hardware; Registro modelli; Esecuzioni di analisi; Parametri da backend (pp. 4–5, 8–11, 16–17).

## Attività

- [x] Implementare `SystemSetting` tipizzato con storico ed effetto, `HardwareProfile`, prompt versionati e hash della configurazione.
- [x] Rappresentare capacità e assegnazioni GPU senza nomi di schede o tagli di VRAM nel codice; il profilo iniziale da 12 GB è un record modificabile, affiancabile a profili professionali e multi-GPU.

**Avanzamento 2026-09-29:** `HardwareProfile` e `HardwareGpu` sono migrati in
PostgreSQL e gestibili nell'admin. Un profilo ha zero, una o più GPU; gli indici
sono unici per profilo, la capacità configurata è positiva e un solo profilo
può essere attivo. L'importatore JSON valida struttura e indici duplicati e
non sovrascrive un profilo già presente. Il profilo iniziale dichiarato dal
committente è stato importato come record `phased` con una GPU da 12288 MiB;
la VRAM reale e l'idoneità dei modelli restano da misurare. I test Pydantic
coprono zero, una e tre GPU; migrazione e importazione sono state verificate su
PostgreSQL. Passano 8 test, `ruff` e `mypy`. Decisione in
`docs/decisions/2026-09-29-profili-hardware.md`.

**Avanzamento aggiuntivo 2026-09-29:** `SystemSetting` ora ha tipo, default,
regole Pydantic, effetto (`subito`, `prossimo lotto`, `riavvio worker`), indicatore
di influenza sui risultati e revisione. Una modifica al valore scrive
`SystemSettingRevision` nella stessa transazione e registra l'utente; la
definizione non è modificabile dall'admin dopo la creazione. Migrazione e test
su PostgreSQL passano: 10 test totali.

**Snapshot e prompt 2026-09-29:** `PromptVersion` ha testo, numero di versione e
checksum, senza modifica in luogo. `ConfigurationSnapshot` salva JSON canonico
e SHA-256; il builder include solo impostazioni che influenzano i risultati e
copia strategia/GPU, revisioni/checksum/parametri dei modelli e versioni dei
prompt. I test verificano stabilità dell'hash per modifiche operative e cambio
dell'hash per soglia, parametri modello e prompt. Migrazione applicata, 12 test
passano su PostgreSQL. Decisione in
`docs/decisions/2026-09-29-snapshot-configurazione.md`.
- [x] Definire `Archive`, `Video`, `AnalysisRun`, `PipelineStep`, `Correction` e struttura dei lotti; introdurre i dati derivati nelle milestone pertinenti.

**Catalogo e run 2026-09-29:** create le tabelle per archivi e video, run e
video selezionati, lotti e unità, passi idempotenti e correzioni. Lotti, passi
e correzioni conservano l'hash dello snapshot della run. La pubblicazione è
atomica e limitata a una run completata con video; la sua verifica dei
risultati e i permessi saranno completati con pipeline e ruoli. Scene e
trascrizioni appartengono alle milestone successive. Migrazioni applicate,
15 test passano su PostgreSQL. Decisione in
`docs/decisions/2026-09-29-run-pubblicata.md`.

**Aggiornamento 2026-09-29:** installati 21 parametri operativi modificabili;
il comando di seed non sovrascrive le scelte esistenti. Gli snapshot ora
ricostruiscono i modelli e i prompt dai record PostgreSQL e rifiutano modelli
non abilitati sul profilo. La tabella `SnapshotModel` protegge con FK i modelli
referenziati, anche da cancellazioni massive; una migrazione recupera gli
eventuali riferimenti degli snapshot precedenti. Decisione sul catalogo in
`docs/decisions/2026-09-29-catalogo-parametri.md`.
- [ ] Creare registro modelli con tipo, runtime, percorso, revisione, checksum, quantizzazione, parametri validati, licenza, VRAM misurata e profili abilitati.

**Registro modelli, schema 2026-09-29:** `ModelRecord` immutabile e
`ModelProfileValidation` per misure e attivazione per profilo; gli schemi
Pydantic validano i parametri dei runtime. L'admin è per ora in sola lettura.
La registrazione da cartella locale è pronta sulla coda `maintenance`:
verifica il percorso, rifiuta link simbolici, calcola un checksum e non
sovrascrive un modello già registrato. Migrazione applicata; 20 test passano
su PostgreSQL, `ruff` e `mypy` passano. Restano il comando admin autorizzato,
l'importazione Hugging Face, benchmark reale e attivazione controllata;
nessun modello è stato validato sull'hardware. Decisione in
`docs/decisions/2026-09-29-registro-modelli.md`.
- [ ] Implementare importazione da cartella locale o Hugging Face sulla coda `maintenance`, proteggendo i token; attivazione subordinata a verifica di licenza e benchmark.

**Importazione locale 2026-09-29:** un comando Django legge e valida i metadati
JSON da `/work`, poi accoda `import_local_model` sulla coda `maintenance`. Il
worker legge la cartella sotto `/models`, calcola un checksum e registra il
modello inattivo senza sostituire un record esistente. L'importazione remota,
la gestione del token e l'azione admin restano aperte.
- [x] Definire interfacce degli adattatori e fake; impedire sostituzione dei modelli in uso e cancellazione di quelli referenziati da run pubblicate.

**Contratti 2026-09-29:** interfacce per ASR, diarizzazione, embedding e output
strutturati, con dati Pydantic e sostituti deterministici. VAD obbligatorio
nel fake ASR. I modelli sono immutabili e i riferimenti degli snapshot li
proteggono con `PROTECT`. I runtime effettivi appartengono a M04. Passano 24
test su PostgreSQL, `ruff` e `mypy`.
- [ ] Gestire run separate di confronto e pubblicazione esplicita, conservando i riferimenti alla configurazione sui dati prodotti.

**Run di confronto 2026-09-29:** `create_analysis_run` salva snapshot e video in
un'unica transazione. Due run possono usare gli stessi video con prompt o
modelli diversi. `publish_analysis_run` richiede ora un passo `indexed`
completato per ogni video della run; lo scambio della run pubblicata resta
atomico. L'azione admin e i permessi di pubblicazione attendono la decisione
sui ruoli. Passano 25 test su PostgreSQL.

## Domande da fare qui

Chi può importare, approvare e pubblicare? Come verranno forniti eventuali token e modelli con accesso condizionato?

## Completata quando

Admin e test dimostrano validazione, storico, versionamento e isolamento delle run. Un modello importato non diventa automaticamente attivo; analisi e chat restano offline.
