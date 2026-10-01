# Persistenza delle analisi e operazioni riprendibili

**Data:** 2026-10-01.

Le unità ASR, diarizzazione, descrizione della scena ed embedding salvano
risultati e stato `PipelineStep` nella stessa transazione. Un'unità già
completata non riscrive i dati. Il lotto deve essere in esecuzione, il video
deve appartenervi e la run deve essere in corso e non pubblicata. Il lock
della run serializza i commit brevi; l'inferenza avviene fuori dalle transazioni.

ASR salva i segmenti originali, inizialmente senza voce o blocco. La fase
di diarizzazione allinea le voci anonime e crea blocchi con i parametri dello
snapshot, collegando ogni segmento al proprio blocco. Segmenti e blocchi
restano unità distinte. Non si generano trascrizioni per silenzio o assenza
audio; quest'ultima deve essere attestata dal preprocessing.

Le descrizioni visive usano uno schema Pydantic senza metadati del video:
descrizione, ambiente, elementi visibili, numero di persone se stimabile,
azioni, testo leggibile e certezza. Il JSON originale è conservato; il testo
indicizzato include anche elementi e testo leggibile, per non escluderli
dalla ricerca. La semantica delle descrizioni richiede ancora valutazione
reale e prompt che impongano di non attribuire identità o luoghi precisi.

Gli embedding devono corrispondere esattamente agli ID ordinati dei documenti
del video, alla dimensione SQL e al modello della run. La validazione precede
le scritture. Un video viene segnato indicizzato solo con entrambi i passi
embedding completati e tutti i documenti associati al modello corretto.

`analysis_operations.py` collega gli adattatori già caricati ai commit:
legge audio dall'area di lavoro, lingua/parametri dalla run, VAD sempre attivo,
testi embedding dal DB. Una ripetizione salta l'inferenza già conclusa.
Il controllore di lotto dovrà mantenere separati i caricamenti delle fasi.

**Verifiche:** integrazione su PostgreSQL dalla trascrizione alla ricerca
pubblicata; rollback dopo errore durante la scrittura; blocco di vettori
errati, modello differente, ordine errato e descrizioni mancanti; ripresa
senza nuove chiamate degli adattatori; silenzio e assenza audio. Fake usati
per l'inferenza, database e indici reali per la persistenza e la ricerca.

**Pendenti:** `run_batch`, caricamento per fase, avvio/stop vLLM tramite proxy,
retry e recupero dei worker. Per il routing multi-GPU è stata chiesta una
precisazione ad AGENTS.md: sotto-code `gpu:<n>` con lock omonimo, per evitare
che un worker consumi un lotto destinato a una GPU diversa. La scelta è
stata successivamente autorizzata: vedi [sotto-code GPU](2026-10-01-sottocode-gpu.md).
Nessuna nuova dipendenza o migrazione.
