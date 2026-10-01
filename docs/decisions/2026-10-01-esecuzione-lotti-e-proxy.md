# Esecuzione dei lotti e proxy vLLM

## Decisione

Il job `run_batch` usa sotto-coda e lock `gpu:<indice fisico>` già autorizzati.
Esegue ASR, diarizzazione, embedding del parlato, descrizioni per scena,
embedding visivi e indicizzazione. Ogni unità salva dati e stato atomicamente;
le unità complete vengono saltate alla ripresa. Un errore permanente esclude
solo il video interessato; gli errori transitori hanno tentativi limitati e
backoff configurabile. La run diventa completa quando tutti i video selezionati
sono indicizzati; la pubblicazione resta esplicita.

Il runtime `phased` arresta vLLM prima dei modelli locali e scarica questi ultimi
prima di avviare vLLM. Misura la memoria disponibile e mantiene la riserva del
profilo operativo. Un profilo `coresident` viene rifiutato fino alla sua
implementazione: non viene reinterpretato come `phased`.

Solo il servizio `docker-proxy` monta il socket Docker. La sua API consente
start, stop e inspect di ID completi esplicitamente autorizzati. Non permette
creazione, exec, cancellazione, query aggiuntive né corpi di richiesta.
L'ispezione restituisce solo stato, comando, etichette CHEVEDE e GPU assegnata.
Il controllore confronta questi dati con modello e GPU della run prima di agire.
Il servizio non pubblica porte sull'host.

Gli argomenti vengono generati dal registro. Il percorso del modello è
posizionale, coerente con l'entrypoint `vllm serve` dell'immagine fissata:
[CLI vLLM v0.27.0](https://github.com/vllm-project/vllm/blob/v0.27.0/vllm/entrypoints/cli/serve.py).
Nessun nome di modello viene aggiunto al codice.

## Parametri amministrabili

- `docker_proxy_base_url`, lista `docker_proxy_allowed_container_ids`, timeout
  richiesta e arresto Docker: effetto immediato sul proxy. Il controllore
  conserva endpoint e timeout letti al proprio avvio.
- `vllm_gpu_bindings`: oggetto con una chiave per indice GPU, valore
  `{ "container_id": "ID completo", "model_id": ID, "api_base_url": "http://servizio:8000/v1" }`.
  Validazione rigorosa all'avvio del lotto; effetto dal prossimo lotto.
- `vllm_startup_poll_seconds`: intervallo delle verifiche di avvio, dal prossimo
  lotto. Si usa anche il timeout di avvio già presente nel catalogo.
- `gpu_memory_utilization`: parametro facoltativo validato nel record vLLM,
  immutabile quando il modello è referenziato da una configurazione.

Le impostazioni JSON ammettono liste e oggetti vuoti mantenendo la validazione
del tipo; i default vuoti non autorizzano alcun container.

## Preparazione di una prova reale

1. Importare i modelli offline, registrare licenza e benchmark del profilo,
   quindi creare una run con modelli e prompt versionati e video preprocessati.
2. Generare la specifica con `python manage.py vllm_container_spec MODEL_ID
   --gpu-index INDICE`. Salvare il JSON come file Compose aggiuntivo nella radice
   del progetto. Il comando genera la specifica senza avviare il modello.
3. Usare `docker compose -f compose.yaml -f FILE.json create vllm-gpu-INDICE`
   per creare il container. Ricavare l'ID completo con Docker inspect e
   configurare lista autorizzata e binding nell'admin. Il percorso registrato
   deve essere leggibile nel mount `/models`.
4. Avviare proxy e worker GPU configurato per il medesimo indice. Per più GPU
   predisporre un servizio worker per indice, con `CUDA_VISIBLE_DEVICES`
   distinto; non replicare indiscriminatamente il servizio Compose di base.
5. Creare il lotto tramite `build_batch`, poi usare
   `python manage.py run_analysis_batch BATCH_ID --gpu-index INDICE`.
   Il comando accoda il lavoro con il lock corretto.
6. Controllare stati, artefatti, VRAM e qualità degli output, quindi pubblicare
   esplicitamente la run e verificare ricerca e chat sul campione.

I flag `pause_requested` e `stop_requested` sono persistiti e controllati tra
unità. Per riprendere, rimuovere il flag e riaccodare il lotto. L'interfaccia
admin per questi comandi operativi resta da aggiungere.

## Verifiche e attività pendenti

167 test passati su PostgreSQL con adattatori finti, inclusi errori parziali,
backoff, crash/ripresa, stop, sospensione, instradamento reale del job,
sequenza/unload/memoria dei runtime e restrizioni HTTP del proxy.
`ruff`, formattazione, `mypy` e controllo delle migrazioni superati.
Nessuna inferenza reale né compatibilità GPU/vLLM certificata da questi test.

M04/M05 restano aperte. Prossime attività: recupero periodico dei worker senza
heartbeat e degli errori del controllore, assegnazione/avvio automatico dei
lotti dopo preprocessing, azioni admin, `coresident`, convivenza con la chat,
pulizia dei temporanei e prove reali. Gli errori di inizializzazione del runtime
o di uscita da una fase restano visibili nel job: il recupero automatico non è
ancora implementato. Il proxy è verificato contro un trasporto Docker finto;
la prova su container modello reali resta da eseguire.
