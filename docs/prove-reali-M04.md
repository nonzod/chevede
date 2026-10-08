# Prove reali riproducibili — M04

**Stato 2026-10-08:** procedura e raccolta delle evidenze preparate. Nessun
modello o profilo GPU è dichiarato verificato da questo documento. I test con
fake non misurano qualità, compatibilità CUDA o prestazioni.

La [rosa proposta per la prima prova](prove-reali-M04-candidati.md) indica
modelli, licenze e ordine di valutazione.

## Preparazione

1. Completare il campione in `demo/README.md`, annotando autorizzazione,
   caratteristiche audio/video e domande attese in `demo/prompts/casi.md`.
   Includere almeno un caso con parole pronunciate; il riconoscimento del
   canto richiede una componente ancora da progettare.
2. Registrare o importare i modelli locali e un profilo hardware con le GPU
   realmente disponibili. Verificare revisione, checksum e licenza nel
   registro. Il percorso dei modelli deve essere accessibile nei container.
3. Misurare singolarmente la VRAM dei modelli sul profilo e registrarla senza
   segnare il benchmark come superato. Preparare vLLM e il worker della
   GPU seguendo la [procedura dei lotti](decisions/2026-10-01-esecuzione-lotti-e-proxy.md#preparazione-di-una-prova-reale).
4. Per la prima prova `phased`, usare `create_phased_trial_run` da Django shell
   con i quattro record del profilo, un `PromptVersion` visivo e i video del
   campione. La funzione richiede una `ModelProfileValidation` per ogni
   modello, ma non modelli già abilitati. Annotare ID della run, hash dello
   snapshot e commit del codice.
   Ogni variazione di modello, prompt, soglia o strategia richiede una nuova
   run: non modificare lo snapshot durante la prova.

## Esecuzione e raccolta

Scegliere una directory locale **fuori dagli archivi** per le evidenze. Nei
comandi seguenti `RUN_ID`, `GPU_INDEX`, `SAMPLE_MS` e `REPORT_DIR` sono valori
scelti per la prova; l'intervallo di campionamento non è una costante del
prodotto.

```bash
git rev-parse HEAD > "$REPORT_DIR/commit.txt"
nvidia-smi -i "$GPU_INDEX" --query-gpu=timestamp,index,memory.used,memory.total,utilization.gpu --format=csv,noheader,nounits --loop-ms "$SAMPLE_MS" > "$REPORT_DIR/gpu.csv"
```

Avviare il campionamento in un terminale dedicato. Per la prova iniziale
`phased`, eseguire preprocessing e costruzione del lotto sulla run di prova,
quindi fermare i worker ordinari e usare il comando isolato con una sola GPU
visibile:

```bash
docker compose stop worker-cpu worker-gpu
docker compose --profile gpu run --rm --no-deps -e CUDA_VISIBLE_DEVICES="$GPU_INDEX" worker-gpu python manage.py run_phased_trial "$BATCH_ID" --gpu-index "$GPU_INDEX"
```

Il comando richiede un lotto in attesa di una run di prova non pubblicata,
non abilita modelli e non crea verifiche positive. Per run ordinarie con
modelli già attivati, accodare il lotto dall'admin o con `run_analysis_batch`.
Al termine fermare `nvidia-smi` e acquisire il rapporto:

```bash
docker compose exec -T web python manage.py export_trial_report "$RUN_ID" --include-evidence > "$REPORT_DIR/report.json"
```

Il JSON contiene snapshot, modelli e loro verifiche, video selezionati,
conteggi di segmenti e descrizioni, lotti, passi, stati, errori e tempi. I
segmenti con voce anonima e le scene con fotogramma, descrizione e JSON
strutturato sono in `evidence`; senza `--include-evidence` il rapporto resta
compatto e contiene solo i conteggi. I tempi dei passi riguardano l'ultimo
tentativo; il tempo del lotto include attese e retry. Le VRAM nelle verifiche
del registro sono misure precedenti:
il picco della prova corrente va calcolato da `gpu.csv` e registrato a parte.
Non pubblicare la run prima di aver valutato gli output.

## Valutazione e decisione

Per ogni video controllare nell'admin segmenti con tempi e voci anonime,
scene e descrizioni. Segnare errori di trascrizione, diarizzazione e
attribuzioni visive non sostenute dai fotogrammi; il prompt visivo non deve
attribuire identità o luoghi non verificati. Eseguire le domande di
`demo/prompts/casi.md` e registrare per ciascuna attesi trovati, attesi persi,
falsi positivi, fonte e minuto. Conservare con `report.json` una tabella come:

| Caso/video | Esito e qualità osservata | Evidenza DB (run, video, minuto) | Limite o errore |
|---|---|---|---|
| Da compilare | Da compilare | Da compilare | Da compilare |

Registrare separatamente durata totale, picco VRAM e decisione per ciascun
modello/profilo. Un errore di memoria o incompatibilità vale per la
combinazione provata, non per tutti i profili hardware. Pubblicare la run
solo dopo la revisione dei risultati e dei permessi.

Per `coresident`, una run `phased` fornisce il riferimento di confronto.
Creare una **nuova run non pubblicata** con strategia `coresident` e la stessa
combinazione di modelli. Preparare audio e fotogrammi, poi fermare i worker
CPU e della GPU interessata per escludere il dispatcher e altri job. Verificare
che non sia attivo un altro lotto né una chat GPU sulla stessa GPU. Con proxy
e database ancora avviati, eseguire il lotto di prova in un container GPU
dedicato:

```bash
docker compose stop worker-cpu worker-gpu
docker compose --profile gpu run --rm --no-deps -e CUDA_VISIBLE_DEVICES="$GPU_INDEX" worker-gpu python manage.py run_coresident_trial "$BATCH_ID" --gpu-index "$GPU_INDEX"
docker compose exec -T web python manage.py export_trial_report "$RUN_ID" --include-evidence > "$REPORT_DIR/coresident-report.json"
```

Campionare la GPU durante il comando come sopra, poi riavviare i worker
secondo la configurazione dell'installazione. Il comando di prova esegue la
pipeline e scarica i modelli, ma accetta **solo** un lotto in attesa di run non
pubblicata e non crea alcuna verifica positiva. Annotare commit, input,
picco VRAM, errori e qualità delle evidenze. Solo dopo un esito combinato
favorevole registrare `CoresidentValidation` per lo snapshot e l'indice GPU
con picco VRAM, data e verificatore. Il percorso ordinario rifiuta
`coresident` senza questa verifica.
