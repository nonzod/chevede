# Runtime locali, ricerca ibrida e chat persistente

**Data:** 2026-09-30.

## Autorizzazioni e configurazione

Il committente ha autorizzato faster-whisper, pyannote.audio,
sentence-transformers, pgvector, LangGraph e il checkpointer PostgreSQL.
Le versioni esatte sono in `pyproject.toml` e `uv.lock`. Il web installa
PyTorch CPU; il worker GPU usa un extra distinto con PyTorch/CUDA, ASR e
diarizzazione. vLLM mantiene la propria immagine. Tracing LangSmith e
telemetria pyannote/OpenTelemetry sono disabilitati. I pacchetti transitivi
non vengono usati per accedere agli archivi né per tracciare le chiamate LLM.

La scelta iniziale per le colonne è **1024 dimensioni**. È un vincolo dello
schema SQL: non è una capacità hardware e non si cambia con un'impostazione
admin. Il modello, la revisione, i prompt query/documento, la normalizzazione
e gli altri parametri restano nel registro amministrabile. Cambiare modello
richiede un nuovo record e una nuova run; cambiare dimensione richiede anche
migrazione e ricalcolo. Il loader rifiuta dimensioni incompatibili.
Il job di ricalcolo e il controllo in fase di attivazione sono ancora pendenti.

Per la prima valutazione viene scelto **BAAI/bge-m3**: encoder multilingue,
1024 dimensioni, senza istruzioni obbligatorie per le query. La scelta è
una base da misurare sul campione italiano, non una certificazione del
modello migliore. Nessun nome di modello compare nel codice e nessun record
è stato attivato senza importazione, checksum e verifica del profilo.
Riferimento: [scheda del modello](https://huggingface.co/BAAI/bge-m3).

## Runtime e testi

Gli adattatori caricano solo percorsi locali e forzano la modalità offline.
ASR usa sempre VAD; la diarizzazione richiede l'output esclusivo di pyannote
e assegna etichette anonime nell'ordine delle voci. I blocchi di ricerca
conservano i testi e non spezzano un turno indivisibile, anche se supera
la durata obiettivo. I vettori devono avere la dimensione prevista, essere
finiti e non nulli. Una quantizzazione non supportata viene rifiutata.
API verificata nella [sorgente pyannote 4.0.7](https://github.com/pyannote/pyannote-audio/blob/4.0.7/src/pyannote/audio/core/pipeline.py).

Thread ASR, worker ASR, dimensione dei lotti embedding, durate dei blocchi e
cache web sono parametri del catalogo `SystemSetting`, con effetto dichiarato.
La cache web è limitata per numero di modelli e carica gli embedding su CPU.

## Ricerca

Migrazione 0014: scene e blocchi con vettori, modello embedding, GIN e HNSW
coseno. La configurazione full-text italiana applica `unaccent` prima dello
stemming. Per ciascun vincolo il ranking lessicale e quello vettoriale sono
fusi con RRF in SQL; permessi, filtri e run pubblicata precedono il limite
dei candidati. Scansioni iterative pgvector attive nella transazione.

Il piano Pydantic ammette fonti e filtri di catalogo; non ammette SQL o
permessi. I vincoli possono essere combinati sullo stesso video. Metadati,
percorsi, tempi e testi sono letti dal database. Punteggi RRF e soglie di
incertezza sono esposti senza interpretarli come probabilità.

## Chat

Migrazione 0015: conversazioni private e richieste con UUID idempotente.
LangGraph esegue piano, ricerca, eventuale allargamento, citazioni delle
evidenze e salvataggio. Gli allargamenti hanno un limite e non cambiano
fonte, archivio richiesto o permessi. Le motivazioni selezionano citazioni
letterali: il modello non può aggiungere metadati o deduzioni.

Il checkpointer usa lo stesso PostgreSQL. Un lock advisory per conversazione
impedisce esecuzioni simultanee. Una richiesta interrotta riprende dal suo
checkpoint; altre richieste attendono che venga completata. Cambio della run
pubblicata interrompe la richiesta. Domanda, piano, risultati, allargamenti,
latenza e snapshot dei parametri sono conservati. La ricerca usa i parametri
catturati per la richiesta; timeout vLLM conserva il comportamento operativo
immediato già documentato. Gli identificatori `planner` e `reasoner` sono
ruoli dello snapshot; possono riferirsi allo stesso modello.

Prima delle motivazioni, del salvataggio e della visualizzazione, i risultati
vengono riletti dal DB con i permessi correnti. Una revoca nasconde anche la
cronologia. La UI italiana ha login, CSRF, conversazioni del proprietario,
estratti e minuti; non include player o streaming. Se il pianificatore manca
o ha un errore transitorio, la ricerca è diretta su visivo/parlato, senza
motivazioni o allargamenti. In questa modalità ogni domanda è autonoma.

## Verifiche e limiti

- 107 test superati su PostgreSQL, senza GPU/vLLM; `ruff`, formattazione e
  `mypy` superati. Incluse migrazioni da zero, SQL/RRF, permessi, CSRF,
  checkpoint reali, idempotenza, ripresa e caricamento runtime con fake.
- Import reali nell'immagine web: PyTorch `2.11.0+cpu`, sentence-transformers
  `6.1.0`, nessun runtime CUDA nel web.
- Non ancora verificati: immagine GPU aggiornata, inferenze reali, qualità
  del modello sul campione, prestazioni, backup/ripristino dei checkpoint.
- Mancano ancora controllore GPU/proxy vLLM, popolamento automatico degli
  indici tramite M05 e ricalcolo embedding. M04, M06 e M07 restano in corso.

## Avvio e ripresa

Il servizio `migrate` esegue migrazioni Django, installa solo i nuovi parametri
e prepara il checkpointer. Manualmente:

```bash
docker compose run --rm migrate
docker compose exec web python manage.py seed_system_settings
docker compose exec web python manage.py setup_chat_checkpoints
```

La pagina iniziale è la chat; `/admin/` resta disponibile. Finché non esiste
una run pubblicata con dati indicizzati, la UI dichiara che la ricerca non
è disponibile. Nessuna run di soli fotogrammi viene pubblicata come risultato
di analisi semantica.
