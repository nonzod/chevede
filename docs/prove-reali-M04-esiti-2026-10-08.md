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

Il prossimo esperimento è creare **un nuovo record immutabile** dello stesso
snapshot con `gpu_memory_utilization`, `max_model_len` e `max_num_seqs`
espliciti e tarati sul profilo, quindi verificare una descrizione visiva con
JSON strutturato. Il container fallito resta fermo; l'allowlist del proxy è
stata riportata a vuota e il servizio proxy fermato. Dopo il test VLM restano
la revisione qualitativa del campione, il benchmark individuale e la verifica
amministrativa delle licenze prima dell'attivazione dei modelli e della prima
run completa.
