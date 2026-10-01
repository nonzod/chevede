# AGENTS.md — CHEVEDE

Ricerca semantica su un archivio video: i video vengono trascritti, divisi in scene e descritti da un VLM.
Una chat risponde con titolo, file, percorso e minuto.
Gira in locale su una workstation. Dimensione dell'archivio, numero di GPU, VRAM, modelli e dimensione dei lotti **possono cambiare**: sono sempre parametri, mai assunzioni nel codice.
Fonte di verità: `docs/CHEVEDE_Architettura_tecnica_v1.pdf`. Per le indicazioni hardware successive del committente vale la decisione in `docs/decisions/2026-09-29-sviluppo-indipendente-hardware.md`. Per altre divergenze tra questo file e il documento, **chiedi** prima di scegliere.

## Stack (fissato, non sostituire)
- Python, **Django LTS** (admin, ORM, auth). Pydantic per schemi e validazione.
- **PostgreSQL + pgvector** come unico stato: dati, vettori, full-text, coda, checkpoint chat.
- **Procrastinate** (coda su Postgres), **LangGraph** con checkpointer Postgres.
- ASR **faster-whisper** (default), diarizzazione **pyannote.audio**, scene **PySceneDetect** (backend PyAV), ffmpeg/ffprobe.
- **vLLM** in container separato (API OpenAI-compatibile, structured outputs).
- Docker Compose; Prometheus + Grafana; GlitchTip (SDK Sentry).
- Le versioni esatte stanno nei file delle dipendenze, non qui.

**Vietato introdurre:** RabbitMQ, Dramatiq, Celery, Redis, LlamaIndex, fsspec, tracing LLM, FastAPI, player o streaming video.
Nuove dipendenze solo con un vantaggio misurabile, e solo dopo aver chiesto.

## Processi (docker compose)
| Servizio | Ruolo |
|---|---|
| `postgres` | tutto lo stato |
| `web` | admin, chat, API; embedding delle domande su CPU |
| `worker-cpu` | coda `cpu`: inventario, estrazione audio, scene, fotogrammi |
| `worker-gpu` | un worker per GPU (`CUDA_VISIBLE_DEVICES`, sotto-coda e lock `gpu:<n>`): controllore di fase |
| `vllm` | avviato e fermato dal controllore; una o due istanze secondo la modalità chat |

vLLM ha un'immagine sua, per non mescolare PyTorch/CUDA con pyannote.
Il controllore usa l'API Docker **solo tramite un proxy** che permette start, stop e inspect dei container vLLM.

## Regole non negoziabili
1. **Nessun nome di modello nel codice.** Ogni modello è un record del registro (tipo, runtime, percorso, revisione+checksum, quantizzazione, parametri JSON validati, VRAM misurata, licenza, profili).
2. **Nessun valore di capacità hardcoded.** Numero di GPU, VRAM, concorrenza, lotti, soglie, timeout e retry stanno in `SystemSetting` (tipizzato, con storico) o in `HardwareProfile`. Ogni parametro dichiara quando ha effetto: `subito` / `prossimo lotto` / `riavvio worker`. Il codice deve funzionare con qualsiasi numero di GPU e qualsiasi profilo.
3. **Procrastinate si importa solo in `chevede.jobs`.** Per serializzare usa `lock`, **mai `queueing_lock`** (collide con i retry).
4. **Archivi in sola lettura.** Non scrivere mai sui mount. Audio, fotogrammi e file temporanei vanno nell'area di lavoro configurabile. Se un mount non risponde, interrompi la scansione e **non** marcare file come mancanti.
5. **Offline.** Usa `HF_HUB_OFFLINE=1` ovunque, tranne nel job di importazione modelli (coda `maintenance`).
6. **Titolo, file, percorso e minuti arrivano sempre dal DB**, mai dall'output del modello.
7. **Permessi aggiunti dal codice** a ogni query in base all'utente. Non passano mai dall'LLM.
8. **Tracciabilità.** Ogni dato prodotto referenzia `AnalysisRun` e l'hash della configurazione. I parametri che cambiano i risultati (soglie, prompt, modelli) creano una nuova versione di configurazione. La chat interroga solo la run **pubblicata**.
9. **Idempotenza.** Scrivi con upsert, aggiorna `PipelineStep` e salta le unità già completate. Un'unità in errore non blocca il lotto. Ritenta solo gli errori transitori, con backoff. Gli errori di formato vanno subito in errore.
10. **La strategia GPU viene dal profilo** (`phased` di default, `coresident` se abilitata). In `phased`, su ogni GPU gira un modello pesante alla volta: tra una fase e l'altra fai unload, svuota la cache CUDA e verifica la VRAM libera. Stop, sospensione per utenti e cambio di fase si controllano **solo tra un'unità e l'altra**, mai a metà file.
11. **Mai sostituire un modello in uso.** Un aggiornamento crea un nuovo record, che si prova in una run separata.
12. **ASR sempre con VAD.** Il prompt visivo descrive solo ciò che si vede, senza nomi di persone o luoghi.
13. **Output LLM sempre strutturati** (JSON schema da Pydantic, via vLLM) e validati prima dell'uso.
14. **Dimensione degli embedding fissa per colonna.** Cambiarla richiede una migrazione più il job di ricalcolo. I testi restano sempre salvati.

## Pipeline per video
`inventario (CPU)` → `preprocessing (CPU)` → **lotto GPU** (dimensione in ore di video, da parametro): `audio (ASR → diarizzazione → blocchi di ricerca)` → `embedding trascrizioni` → `visiva (vLLM, scene)` → `embedding descrizioni` → `indicizzato`.
Job: `scan_archives`, `preprocess_video`, `build_batch` sulla coda `cpu`; `run_batch` sulle sotto-code `gpu:<n>` con lock omonimo (riprende dal punto raggiunto); `retry_stalled_jobs` periodico sulla coda `maintenance`. Precisazione multi-GPU autorizzata dal committente il 2026-10-01: la famiglia logica `gpu` viene suddivisa per GPU fisica, per instradare ogni lotto al worker corretto.

## Adattatori (un'interfaccia per tipo, un adattatore per runtime)
```python
transcribe(audio, lingua, params) -> list[Segment]   # start, end, text, confidence
diarize(audio, params) -> list[Turn]                 # voci anonime "Voce 1", "Voce 2"
embed(texts) -> list[list[float]]                    # device da parametro
# VLM/LLM: il record genera gli argomenti di avvio di vLLM; il client usa l'API OpenAI
```

## Dati e ricerca
Tabelle: `Archive`, `Video` (metadati di catalogo in JSONB), `AnalysisRun`, `Scene`, `TranscriptSegment` (unità mostrata), `TranscriptChunk` (unità indicizzata), `PipelineStep`, `Correction`.
Ricerca ibrida per ogni vincolo: HNSW coseno + full-text italiano con `unaccent`, fusi con **RRF in SQL**.
I filtri stanno nel `WHERE`, con le scansioni iterative di pgvector attive.

## Chat (LangGraph)
`Pianifica (JSON validato)` → `Esegui SQL deterministico` → se zero risultati `Allarga` (numero di tentativi da parametro, dichiarando cosa è stato allentato) → `Componi motivazioni` (solo dalle evidenze) → `Salva`.
Il piano distingue `visivo` da `parlato`. Ogni risultato riporta il vincolo che lo giustifica e il punteggio.
In **modalità ridotta** (vLLM non disponibile) la chat fa ricerca ibrida diretta, senza motivazioni, e lo segnala nella UI.

## Convenzioni
- Codice, identificatori e commit in inglese. UI, messaggi admin e documentazione in italiano. Le chiavi del piano chat seguono lo schema del documento (`vincoli`, `fonte`, ...).
- Type hints ovunque, `ruff` + `mypy`, `pytest`.
- **I test non richiedono GPU né vLLM**: usa adattatori fake e un client vLLM finto. Prevedi test con zero, una e più GPU configurate.
- Testa sempre idempotenza/ripresa, filtri permessi, validazione dei piani e RRF.
- Log JSON con `video_id`, `run_id`, `batch_id`, `job_id` su ogni riga. Ogni servizio ha un health check.

## Comandi (aggiornare quando esistono)
```bash
docker compose up -d postgres web worker-cpu
docker compose exec web python manage.py migrate
docker compose exec web pytest
docker compose exec web ruff check .
docker compose exec web ruff format --check .
docker compose exec web mypy .
```

## Come lavorare in ogni sessione
1. Leggi questo file, il task e `prompts/README.md`. Verifica il punto raggiunto confrontando indice, checklist delle milestone, codice e test esistenti; non presumere che quanto pianificato sia già implementato. Leggi il file della milestone da riprendere e le sezioni pertinenti del documento tecnico.
2. Segui le milestone e le dipendenze indicate in `prompts/README.md`, riprendendo dalla prima attività incompleta eseguibile. Fai modifiche piccole e verificabili, con i relativi test. Niente refactor non richiesti. Completata una milestone, aggiorna l'avanzamento e prosegui con la successiva senza richiedere conferma di routine.
3. Per decisioni che richiedono il committente, fai domande dirette quando diventano necessarie e continua le attività indipendenti. Se una scelta contraddice una regola qui sopra, chiedi prima di applicarla, senza aggirare il vincolo; la domanda non blocca il resto del lavoro verificabile.
4. Per ogni nuovo parametro: aggiungilo a `SystemSetting` o al profilo, con default, validazione ed effetto.
5. Per le decisioni architetturali nuove: una nota breve in `docs/decisions/` (data, decisione, motivo).
6. Qualsiasi numero trovato nel documento (ore, VRAM, soglie, durate, tentativi) è un **default modificabile**. Non trasformarlo mai in costante.
7. Lo sviluppo è indipendente dall'hardware: la RTX 4070 Ti con 12 GB di VRAM è solo la macchina iniziale di prova. Supporta tramite configurazione anche hardware professionale e più GPU. I benchmark tarano e validano i singoli profili, non determinano le funzionalità da implementare né bloccano lo sviluppo.
8. **Blocca un'attività solo quando non è possibile eseguire una verifica necessaria**, neppure con test automatici, adattatori fake o client finti adeguati. L'assenza di GPU, vLLM o benchmark reali non è di per sé un blocco. Distingui i test funzionali dalle prove reali di un profilo: i fake non certificano prestazioni o compatibilità hardware. Registra le prove reali ancora da eseguire e non dichiarare validata una configurazione non provata.
9. Se una verifica necessaria è impossibile, indica cosa non puoi testare, perché e cosa serve per sbloccarla. Lascia incompleta l'attività interessata e prosegui con quelle indipendenti; interrompi l'intero lavoro solo quando non restano attività eseguibili e verificabili.
10. A fine sessione e al completamento di ogni milestone, aggiorna checklist e `prompts/README.md`: attività effettivamente concluse, test eseguiti ed esito, verifiche pendenti, eventuali blocchi e prossimo passo concreto. Segna una milestone completata solo quando i suoi criteri di completamento sono soddisfatti. Mantieni sempre esplicito il punto da cui ripartire. Fai la commit e push.
