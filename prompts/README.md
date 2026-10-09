# Roadmap operativa CHEVEDE

## Punto di ripartenza

- **Ultimo aggiornamento:** 2026-10-09. M04 aperta; modelli 2/4/1/6 e profilo non approvati né abilitati. Nessuna run pubblicata.
- **Traguardo tecnico:** run 10 `trial` (snapshot `ec93c312…`, prompt visivo 4) completata sui video 5/7/9: 3/3 JSON validi, 3/3 video indicizzati, lotto 6 in 85,548 s. Rapporto e CSV locali in `.work/trials/run-10/`. Lo schema `certainty_level` è verificato nell'immagine GPU aggiornata; la run 9 con immagine obsoleta non lo verifica.
- **Qualità visiva:** la run 10 fallisce la revisione per azioni, conteggi e scritte non supportati dai fotogrammi. Una [prova diretta con prompt conservativo](../docs/prove-reali-M04-diagnosi-prompt-conservativo-2026-10-09.md) sui tre fotogrammi ha dato 3/3 JSON validi, ma ripete gli errori e assegna sempre certezza `alta`. Prompt non promosso; non pubblicare la run 10 né attivare il VLM con questa evidenza.
- **Verifiche:** gate correnti in container effimero: 237 test, Ruff check/format e mypy superati. La correzione del minuto per risultati video ha superato anche 18 test mirati. Pipeline reale e schema GPU verificati nella run 10; la prova conservativa verifica solo tre risposte vLLM. [Audio](../docs/prove-reali-M04-audio-2026-10-09.md): 25/25 segmenti integri e voci anonime, ma ascolto 7/8/9 pendente. Licenze coerenti con le schede; revisione amministrativa aperta. vLLM fermato. Il primo tentativo della run 9 ebbe `insufficient_gpu_memory`; causa transitoria non chiarita.
- **POC usabile:** il risultato video ora prende il minuto dall'evidenza temporale con punteggio più alto; la ricerca di solo catalogo conserva il minuto assente. Mancano una run pubblicata con contenuti revisionati e lo smoke test reale della chat su titolo, file, percorso, minuto e permessi. Per la [demo circoscritta](../demo/POC.md), scegliere scene e query verificabili, completare revisione audio/licenze e gate del profilo, quindi pubblicare solo una run idonea. Tuning visivo generale, ranking, canto e copertura dei nove video seguono la demo.
- **Prossimo passo concreto:** definire il campione della demo e revisionare manualmente le sue evidenze visive e audio; escludere dal percorso demo scene con fatti inventati. Completare [licenze](../docs/prove-reali-M04-licenze-2026-10-08.md), misura VRAM al gate e benchmark/attivazione; poi pubblicare una run valida ed eseguire lo smoke test chat. Un VLM alternativo va provato in una nuova run isolata per migliorare la copertura visiva.

## Fonti e perimetro

Fonte confermata dal committente: [CHEVEDE_Architettura_tecnica_v1.pdf](../docs/CHEVEDE_Architettura_tecnica_v1.pdf), insieme ad [AGENTS.md](../AGENTS.md). Per l'hardware valgono le indicazioni successive annotate nella decisione del 2026-09-29; altre divergenze sostanziali vanno sottoposte al committente.

Le milestone definiscono risultati verificabili. Modelli, tarature e dettagli ancora aperti saranno decisi durante il lavoro, con domande dirette. I numeri del PDF sono default modificabili, non vincoli di capacità.

**Indirizzo concordato:** lo sviluppo è indipendente dall'hardware. La RTX 4070 Ti con 12 GB di VRAM è la prima macchina di prova, senza rappresentare il requisito minimo o il riferimento generale. Il software deve supportare anche hardware professionale e più GPU tramite profili e parametri. Le misure servono a tarare e validare una configurazione concreta; non decidono l'architettura e non sono una condizione per proseguire l'implementazione. Vedi [decisione sullo sviluppo indipendente dall'hardware](../docs/decisions/2026-09-29-sviluppo-indipendente-hardware.md).

## Avanzamento

Stati ammessi: **da iniziare**, **in corso**, **bloccata**, **completata**. Una milestone è completata solo quando i criteri indicati nel suo file sono verificati e le evidenze sono registrate qui.

| Milestone | Risultato | Dipende da | Stato |
|---|---|---|---|
| [M00](M00-perimetro-e-valutazione.md) | Campione e criteri di valutazione concordati | — | in corso |
| [M01](M01-fondazioni.md) | Applicazione, database e ambiente di sviluppo | M00 | completata (verifica funzionale) |
| [M02](M02-configurazione-e-modelli.md) | Configurazioni, registro modelli e run tracciabili | M01 | completata (verifica funzionale; prove reali pendenti) |
| [M03](M03-inventario-e-preprocessing.md) | Video censiti e preparati in sicurezza | M02 | completata (verifica funzionale) |
| [M04](M04-adattatori-e-integrazione.md) | Adattatori e integrazione funzionale | M02 | in corso (runtime offline con fake) |
| [M05](M05-pipeline-gpu.md) | Lotti GPU affidabili e riprendibili | M03, M04 | in corso (run_batch, proxy e recupero heartbeat verificati) |
| [M06](M06-ricerca-ibrida.md) | Ricerca verificabile con permessi | M05 | in corso (SQL verificato; integrazione M05 pendente) |
| [M07](M07-chat.md) | Chat persistente e modalità ridotta | M06 | in corso (grafo, checkpoint e UI verificati) |
| [M08](M08-gestione-operativa.md) | Admin completo e convivenza chat/ingestione | M07 | in corso (comandi lotti; convivenza chat pendente) |
| [M09](M09-collaudo-e-rilascio.md) | Installazione recuperabile e collaudata | M08 | da iniziare |

Le parti di M03 che usano catalogo, impostazioni e worker CPU sono eseguibili
mentre M02 attende ruoli e importazione remota; non dipendono dall'attivazione
dei modelli. M03 e M04 possono poi procedere indipendentemente. L'integrazione
automatica usa fake e non richiede benchmark GPU. Le prove sull'hardware
disponibile accompagnano lo sviluppo e alimentano i profili. Health check,
log e test accompagnano lo sviluppo fin da M01; M09 completa il collaudo operativo.

## Come usare questi file

1. Leggere AGENTS.md, questo indice, il file della milestone e le sezioni del PDF richiamate.
2. Affrontare una milestone alla volta, con modifiche piccole. Fare le domande necessarie quando diventano rilevanti, senza anticipare tutte le decisioni.
3. Aggiornare le checklist con attività realmente concluse. Registrare nuove decisioni architetturali in `docs/decisions/` con data, decisione e motivo.
4. A fine sessione aggiornare **Punto attuale**, tabella e registro qui sotto: cosa funziona, verifiche eseguite, eventuali blocchi e prossimo passo concreto.

### Regole comuni di completamento

- Parametri in `SystemSetting` o `HardwareProfile`, con default, validazione, storico ed effetto; configurazioni che cambiano i risultati versionate.
- Test automatici senza GPU o vLLM reali, con adattatori fake; verifiche pertinenti su idempotenza/ripresa, permessi, piani e RRF. Scenari con zero, una e più GPU configurate.
- Type hints, `ruff`, `mypy`, `pytest`; comandi effettivi documentati quando disponibili.
- Nessuna dipendenza aggiuntiva senza vantaggio misurabile e approvazione. Nessun componente escluso da AGENTS.md.

## Registro delle sessioni

| Data | Milestone | Fatto e verifiche | Ripresa |
|---|---|---|---|
| 2026-10-08 | M05/M08 comandi admin | Stop, sospensione, ripresa e rilancio con permessi, storico e transazioni. 208 test e controlli statici superati; unità complete conservate. | Coresident, pulizia dei temporanei e coordinamento chat; runtime reali ancora da collaudare. |
| 2026-10-08 | M05 distribuzione lotti | Assegnazione/accodamento automatici e atomici, bilanciamento per durata e capacità, cron e limite amministrabili. 198 test e controlli statici superati; esecuzione verificata nella coda locale. | Azioni admin; coresident, pulizia e prove reali ancora pendenti. |
| 2026-10-07 | M05 errori controllore | Persistenza degli errori del controllore, retry limitati e accodamento atomico; stop/sospensione prima del caricamento. 186 test e controlli statici/migrazioni superati. | Assegnazione/avvio automatico dei lotti e azioni admin; coresident e prove reali ancora pendenti. |
| 2026-10-07 | M05 recupero job | Recupero periodico con heartbeat, tentativi limitati, backoff e routing preservato; 178 test PostgreSQL e controlli statici superati. | Errori ordinari del controllore, avvio automatico dei lotti e azioni admin; collaudo dei guasti GPU reali ancora pendente. |
| 2026-10-01 | M04/M05 esecuzione lotti | `run_batch`, controllo vLLM tramite proxy, fasi e persistenza collegate, retry/stop/sospensione; 167 test e controlli statici superati. Immagini web/CPU aggiornate, migrazione 0016 e nuovi parametri applicati. | Recupero dei worker bloccati/errori del controllore; avvio automatico dei lotti e azioni admin. Prove reali dei modelli e coresident ancora pendenti. |
| 2026-10-01 | M05 routing multi-GPU | Sotto-code gpu per indice fisico autorizzate; worker e produttore del job di prova aggiornati. 140 test passati, controlli statici superati. | Proxy vLLM e run_batch con il routing approvato. Immagini operative ancora da ricostruire. |
| 2026-10-01 | M05 persistenza | Commit atomici delle analisi e operazioni ASR/diarizzazione/embedding riprendibili. 130 test superati, compresa la ricerca dei testi prodotti; controlli statici superati. | Proxy vLLM e run_batch; routing multi-GPU in attesa di precisazione. Nessuna inferenza reale dichiarata. |
| 2026-10-01 | M04/M05 | Controllore dei runtime locali e builder CPU per durata; 124 test passati, controlli statici superati. Nessuna nuova dipendenza né inferenza reale. | Collegare proxy vLLM e run_batch: assegnazione GPU, persistenza e ripresa delle fasi. |
| 2026-09-30 | M04/M06/M07 — stato corrente | Runtime offline, vettori 1024, ricerca RRF SQL con permessi, grafo LangGraph, checkpoint Postgres e UI chat. 107 test superati, inclusi ripresa, raffinamenti, lock concorrente e revoca permessi; `ruff`, formattazione e `mypy` superati. Import embedding CPU verificato. Migrazioni e checkpoint installati; health check e login HTTP riusciti. | Ciclo GPU/proxy vLLM, poi pipeline M05 e ricalcolo embedding. Modelli reali e ricerca sui video del campione ancora da verificare. |
| 2026-09-29 | Pianificazione | PDF letto; verificato repository iniziale; creata roadmap. Nessuna implementazione eseguita. | Iniziare M00. |
| 2026-09-29 | Revisione roadmap | Recepita l'indicazione del committente: sviluppo indipendente dall'hardware; M04 diventa integrazione funzionale, senza approvazione del proseguimento basata sui benchmark. RTX 4070 Ti 12 GB registrata come hardware iniziale. | Iniziare M00 dai requisiti funzionali. |
| 2026-09-29 | M00/M01 parziali | PDF confermato; predisposto `demo/`. Base Django/Compose/PostgreSQL avviata, migrazioni ed estensioni verificate, job CPU riuscito; 2 test e `ruff`/`mypy` passano. | Attendere video e domande reali per M00; proseguire M01 con immagini GPU/vLLM, lock e test dei worker. |
| 2026-09-29 | M01 avanzata | Immagine GPU separata costruita, Dockerfile vLLM controllato; job fake GPU riuscito con `lock=gpu:0` e senza `queueing_lock`; worker CPU con log JSON. Bind archivio verificato in sola lettura e 4 test, `ruff`, `mypy` passano anche nel container web. | Sistemare log testuali del web e liveness del worker; video e domande M00 ancora attesi. |
| 2026-09-29 | M01 base tecnica verificata | Web con avvio/richieste JSON e `/health/` funzionante; PostgreSQL/web/worker sani, job CPU riuscito. Tutte le attività tecniche M01 verificate senza GPU. | Attendere scelte d'installazione e campione M00; runtime GPU/vLLM da provare nelle milestone successive. |
| 2026-09-29 | Percorsi M01 definiti | Il committente ha scelto percorsi locali e accesso LAN; `./models` configurato, con bind scrivibile per manutenzione e in sola lettura per GPU. IP/nome host LAN ancora atteso. | Configurare `DJANGO_ALLOWED_HOSTS` appena ricevuto; continuare M02 senza dipendere dal campione. |
| 2026-09-29 | M02 profili hardware | Migrazione `HardwareProfile`/`HardwareGpu`, admin e importatore JSON; profilo iniziale da 12 GB caricato come dato, non misurato. Test per 0/1/3 GPU, 8 test e controlli statici passano. | Implementare impostazioni versionate e hash della configurazione; attendere dati M00 e host LAN. |
| 2026-09-29 | M02 impostazioni versionate | `SystemSetting` tipizzato con default, effetto, regole Pydantic e revisione atomica; admin registra l'autore. Migrazione e 10 test passano su PostgreSQL. | Aggiungere catalogo parametri, hash globale, prompt e run; attendere campione e host LAN. |
| 2026-09-29 | M02 snapshot e prompt | `PromptVersion` immutabile e `ConfigurationSnapshot` con SHA-256 canonico; 12 test verificano quali cambi generano un nuovo hash. Migrazione applicata. | Aggiungere `AnalysisRun` e riferimenti sui dati; completare registro modelli e importazione. |
| 2026-09-29 | M02 catalogo e registro | Catalogo, run, lotti, passi e correzioni migrati; pubblicazione atomica non esposta nell'admin. Registro modelli immutabile con schemi runtime e verifica separata per profilo. Importazione da cartella locale sulla coda `maintenance`, con checksum e ripetizione sicura. 20 test passano su PostgreSQL, `ruff`, `mypy` e controllo migrazioni passano. Benchmark reale e ruoli ancora pendenti. | Collegare i modelli attivati agli snapshot ed esporre importazione nell'admin dopo la scelta dei ruoli. Attesi campione M00 e host LAN. |
| 2026-09-29 | M02 snapshot e adattatori | Snapshot ora costruiti da modelli abilitati e prompt registrati; FK `SnapshotModel` protegge i modelli usati, anche con recupero degli snapshot precedenti. Catalogo di 21 parametri installato e reinstallato senza sovrascrivere valori. Contratti/fake per ASR, diarizzazione, embedding e output strutturati. 24 test passano su PostgreSQL, `ruff` e `mypy` passano; migrazioni fino a `0010` applicate. Prova GPU reale pendente. | Completare flusso di importazione, approvazione e benchmark. Attesi ruoli/token, campione M00 e host LAN. |
| 2026-09-29 | M02 run di confronto e importazione locale | `create_analysis_run` salva snapshot/video atomicamente; pubblicazione solo con tutti i video indicizzati. Comando Django per accodare l'importazione locale con JSON validato. 25 test passano su PostgreSQL, `ruff` e `mypy` passano. Benchmark reale ancora pendente. | Completare importazione remota, ruoli e flusso di attivazione; attendere campione e host LAN. |
| 2026-09-29 | M00 campione e M03 inventario | Due WebM letti con `ffprobe` (AV1/Opus e VP9/Opus); workstation 12282 MiB VRAM dichiarati dal driver, circa 374 GB liberi, modelli assenti. `scan_archives` con impronta, metadati, spostamenti, possibili duplicati e gestione mount; 3 scansioni reali da 2 file, 0 errori, 2 record. 32 test, `ruff` e `mypy` passano. | M00 attende domande/attesi e permesso d'uso; M03 prosegue con preprocessing e scene, M02 con importazione/ruoli. |
| 2026-09-29 | M03 preprocessing audio | Job CPU con lock run/video, WAV mono 16 kHz in area di lavoro, stato e hash della run, ripresa e retry con backoff; distingue errori e assenza di audio. Schema `Scene` e admin sola lettura predisposti. Estratto audio reale dal WebM VP9/Opus breve; 36 test PostgreSQL, `ruff` e `mypy` passano. Vedi [decisione](../docs/decisions/2026-09-29-preprocessing-audio.md). | Attesa conferma dipendenze PySceneDetect/PyAV per completare scene e fotogrammi; M00 attende domande/attesi e permesso d'uso, M02 ruoli/token, M01 host LAN. |
| 2026-09-29 | M01/M02/M03 avanzate | Confermate e installate PySceneDetect/PyAV; job CPU audio+scene con unione/divisione, JPEG e upsert. Clip AV1 di 20 s: 5 scene; video sintetico VFR e corrotto, sorgente cambiata, ripresa e job integrato verificati. Admin unico: import locale, licenza, benchmark, attivazione e pubblicazione con controlli sui permessi. Web su `0.0.0.0:8000`, Host LAN di prova accettato. 44 test PostgreSQL, `ruff` e `mypy` passano. Vedi [scene](../docs/decisions/2026-09-29-scene-pyav.md) e [admin/LAN](../docs/decisions/2026-09-29-admin-lan.md). | M00: completare domande/attesi e confermare uso del video. M03: elaborare il campione completo dopo conferma. M02: implementare HF con token dopo conferma della dipendenza, poi provare i modelli reali. |

| 2026-09-29 | M01/M02/M03 verifica funzionale | Build web e worker CPU completate; 47 test PostgreSQL, `ruff`, formattazione e `mypy` passano. Solo il worker CPU contiene `huggingface_hub` e `fsspec`; il token è montato da `.secrets/hf_token` ed è vuoto in attesa del committente. Due nuovi parametri HF sono stati installati nel DB. Web e worker CPU sani; richiesta LAN `/health/` riuscita. Campione AV1/Opus completo: 310 scene e seconda esecuzione senza duplicati. Vedi [decisione HF](../docs/decisions/2026-09-29-importazione-hugging-face.md). `check --deploy` riporta quattro avvisi legati all'HTTP LAN senza TLS. | M04: integrare gli adattatori runtime e i test con fake. M00: attendere casi e risultati attesi. Per le prove reali HF servono token e modello scelto; benchmark hardware ancora pendente. |

| 2026-09-30 | M00/M03/M04 | Nove file censiti, 0 errori; run 2 sui nuovi MP4, sette clip completate e film lungo ancora in corso. Titoli degli attesi salvati nel catalogo. Rotazione JPEG corretta e versionata: run 3 su karate/cani ripetuta senza duplicati. Criteri adattati su delega; mare anche dalla barca, sonno/agitazione con ±2 minuti, canto audio come estensione da progettare. Primo client vLLM strutturato con immagini, snapshot e errori; nessuna nuova dipendenza. 67 test, `ruff`, formattazione e `mypy` passano. Vedi [campione](../demo/valutazione-2026-09-30.md), [orientamento](../docs/decisions/2026-09-30-orientamento-fotogrammi.md) e [client](../docs/decisions/2026-09-30-client-vllm.md). | Verificare fine run 2 e aggiornare worker tra video; proseguire ASR/VAD, diarizzazione, embedding e proxy vLLM. Annotare copertura audio M00; prove reali dei modelli ancora pendenti. |

Per le prossime righe: aggiungere riferimenti a file, test o misure, domande rimaste aperte e primo passo della sessione successiva.
