# Prima prova reale M04 — 2026-10-08

**Esito:** quattro snapshot importati nel registro, tre adattatori locali
eseguiti con modelli reali. Nessun modello è abilitato sul profilo e nessuna
run è stata pubblicata. Le licenze dichiarate nei record non sono ancora
state confermate con l'azione amministrativa di revisione.

| ID | Modello | Revisione Hugging Face | SHA-256 della directory |
|---:|---|---|---|
| 1 | BGE-M3 | `5617a9f61b028005a4858fdac845db406aefb181` | `cf507dc7defbfc062b6341967fb5a126e44ae37be5320a804455b761d0670c04` |
| 2 | faster-whisper-large-v3 | `edaa852ec7e145841d8ffdb056a99866b5f0a478` | `91fb6eff2fcb6ffc70ed6a045c368b16af012a632037d0e9d2e479f4a61798c1` |
| 3 | Qwen3-VL-2B-Instruct | `89644892e4d85e24eaac8bacfd4f463576704203` | `95bf72f40505cac4e1591af38b6e6bb734218d213e1808a53c1b498d6f65968f` |
| 4 | speaker-diarization-community-1 | `3533c8cf8e369892e6b79ff1bf80f7b0286a54ee` | `f0ebb4549595b3ac1b953de6d49216b9a5c300ca0dd3351a805f08ad367586ce` |

I file sono sotto `models/candidates/` e non sono versionati in Git. I primi
tre repository erano pubblici; Community-1 è stato importato dopo
l'accettazione delle condizioni e la predisposizione locale del token da
parte del committente. Il token non è stato inserito nel repository.

## Verifiche degli adattatori

Profilo: GPU 0, NVIDIA GeForce RTX 4070 Ti, 12282 MiB dichiarati dal driver.
Campione: audio di 30 secondi tratto dal video 1 già preprocessato, salvato
nell'area `.work/trials/M04/`. Tutti i loader hanno usato percorsi locali e
`HF_HUB_OFFLINE=1`. La VRAM è stata campionata ogni 250 ms con `nvidia-smi`:
il delta è il picco osservato meno la memoria occupata prima di ogni prova,
non una capacità certificata o un limite superiore assoluto.

| Adattatore | Output osservato | Tempo complessivo | Baseline / picco / delta VRAM |
|---|---|---:|---|
| faster-whisper con VAD, CUDA | 7 segmenti con tempi | 11,92 s nella prova campionata | 1070 / 5524 / 4454 MiB |
| pyannote Community-1, CUDA | 10 turni, etichette anonime `Voce 1` | 16,93 s | 1312 / 3645 / 2333 MiB |
| BGE-M3, CUDA | 1 vettore di 1024 dimensioni | 17,78 s | 1079 / 3498 / 2419 MiB |

Le tre misure **delta VRAM** sono state registrate il 2026-10-08 nelle
verifiche dei modelli 2, 4 e 1 sul profilo hardware 1, rispettivamente
4454, 2333 e 2419 MiB. I record restano con `benchmark_passed=False` e
`enabled=False`: un singolo campionamento non certifica il fabbisogno massimo
né la qualità degli output. La revisione amministrativa delle licenze resta
pendente.

BGE-M3 ha prodotto un vettore di 1024 dimensioni anche nel container web su
CPU. I tempi includono l'avvio del container e il caricamento del modello;
non misurano throughput a regime. Non è stata ancora revisionata la fedeltà
del testo ASR o dei turni rispetto all'audio; alcuni turni sono molto brevi.

## VLM e prossimo esperimento

L'immagine `vllm/vllm-openai:v0.27.0` e il worker GPU sono stati preparati.
Un container di prova per il record 3 è stato avviato tramite il proxy
ristretto, ma il motore vLLM si è fermato prima di servire richieste: con i
parametri predefiniti richiedeva 10,72 GiB (utilizzo 0,92) e trovava 10,2 GiB
liberi. Il modello dichiara inoltre un contesto massimo di 262144 token;
questa configurazione non è stata verificata sulla GPU locale.

Il record immutabile **6** riusa revisione, checksum e file del record 3,
con `gpu_memory_utilization=0.8`, `max_model_len=4096` e `max_num_seqs=1`.
Il container generato dal record 6 sulla GPU 0 ha avviato vLLM 0.27.0 ed è
diventato healthy. Una chiamata reale a `VllmClient.describe` sul fotogramma
della scena 1 ha restituito un `VisualDescription` conforme allo schema JSON.
Memoria occupata osservata: 1080 MiB prima dell'avvio, 8975 MiB dopo due
richieste; **non** è un picco campionato né un benchmark completo. Il
container è stato fermato al termine della prova; il proxy resta fermo e
l'allowlist vuota.

La descrizione ha riconosciuto l'edificio, la scritta «TEATRO 2» e la
sovrimpressione «Boris». Ha trascritto male la riga piccola del logo e
indicato «parcheggio» fra le azioni, benché il fotogramma statico non mostri
l'azione. La qualità sul campione completo e i tempi del lotto richiedono
ancora una prova; i modelli non sono stati attivati né è stata
pubblicata una run. Restano inoltre la verifica amministrativa delle licenze
e la prima run `phased`.

### Misura campionata del VLM 6

Il 2026-10-08 è stata ripetuta una prova isolata del record 6 sulla GPU 0,
con vLLM 0.27.0, `gpu_memory_utilization=0.8`, `max_model_len=4096` e
`max_num_seqs=1`. `nvidia-smi` ha prodotto 178 campioni ogni 500 ms durante
avvio, richiesta e stato a riposo
([campioni CSV](prove-reali-M04-vlm-gpu-2026-10-08.csv)). Memoria occupata:
949 MiB al primo campione prima dell'avvio, massimo 8835 MiB, delta osservato
7886 MiB. Il picco è
comparso durante la richiesta; la misura rappresenta l'intera GPU, quindi
include l'eventuale carico di altri processi. Non è una misura del lotto.

La richiesta su `run-1/video-1/scenes/scene-00000.jpg`, tramite
`VllmClient.describe` e schema `VisualDescription`, è riuscita in 3,52 s con
`temperature=0` e `max_tokens=1024`. Una prima richiesta con 256 token ha
restituito `invalid_structured_output`; questa osservazione non dimostra una
soglia minima generale. La seconda descrizione non ha attribuito persone;
ha riconosciuto «TEATRO 2» e «BORIS», ma ha ancora riportato una riga piccola
del logo in modo inesatto. Il controllo qualitativo del campione resta aperto.

Il delta di 7886 MiB è registrato in `ModelProfileValidation` per modello 6
e profilo 1 (record 4). `benchmark_passed=False`, `enabled=False`, licenza
non ancora revisionata. Il container vLLM è stato fermato dopo la prova;
nessuna run è stata pubblicata.

## Stato del gate sul profilo 1 — 2026-10-09

Interrogazione di sola lettura del registro: modelli 1/2/4/6 con delta VRAM
rispettivamente 2419/4454/2333/7886 MiB. Per tutti e quattro:
`benchmark_passed=False`, `benchmarked_at=None`, `license_reviewed_at=None`,
`enabled=False`. La run 10 è `complete`, ma `published_at=None`. Il controllo
VRAM del lotto 6, 10612 MiB liberi contro 8398 MiB richiesti prima di vLLM,
conferma che quella fase ha superato il controllo di ingresso; non misura il
picco del lotto né certifica throughput o margine stabile. Il primo tentativo
della run 9 ha invece fallito lo stesso gate per `insufficient_gpu_memory`, con
causa transitoria non chiarita. Prima di abilitare il profilo servono un
campionamento GPU durante un lotto rappresentativo, revisione qualitativa
degli output e decisione esplicita sul benchmark per ogni modello.
