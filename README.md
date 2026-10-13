# CHEVEDE

Ricerca semantica locale su un archivio video. Il progetto segue le milestone
in [prompts/README.md](prompts/README.md). L'architettura tecnica è in
[`docs/CHEVEDE_Architettura_tecnica_v1.pdf`](docs/CHEVEDE_Architettura_tecnica_v1.pdf).

## Avvio della base di sviluppo

Servono Docker Compose e spazio locale per PostgreSQL e l'area di lavoro.
I video di prova andranno in `demo/video/` e sono montati in sola lettura.

1. Copiare `.env.example` in `.env` e sostituire le due chiavi segrete con valori
   casuali distinti. Verificare i percorsi dell'archivio, dell'area di lavoro e
   dei modelli; creare le directory locali se mancano. La configurazione LAN
   concordata usa `CHEVEDE_WEB_BIND=0.0.0.0` e `DJANGO_ALLOWED_HOSTS=*`, così
   l'admin risponde a qualsiasi IP locale della macchina. Limitare la porta
   8000 alla rete desiderata tramite il firewall della workstation.
   Se l'app è raggiunta tramite un proxy HTTPS, impostare
   `DJANGO_CSRF_TRUSTED_ORIGINS` con l'origine esatta (per esempio
   `https://multivac.tail60df09.ts.net`); per più origini usare una lista
   separata da virgole. Riavviare `web` dopo la modifica di `.env`.
2. Eseguire `docker compose up -d postgres web worker-cpu`. Il servizio
   `migrate` applica automaticamente le migrazioni prima di avviare web e worker.
3. Verificare `http://127.0.0.1:8000/health/` e creare l'utente admin con
   `docker compose exec web python manage.py createsuperuser`.

Per verificare la coda: `docker compose exec web python manage.py procrastinate healthchecks`.
Il job di prova si accoda con:

```bash
docker compose exec web python manage.py shell -c 'from chevede.jobs.tasks import enqueue_probe; enqueue_probe("prova")'
```

Il worker `cpu` consuma la coda `cpu` e quella `maintenance`. Lo stato del job
si può controllare con `docker compose logs worker-cpu` o nell'admin di
Procrastinate. Inventario e preprocessing CPU sono disponibili; pipeline GPU,
ricerca e chat arriveranno nelle milestone successive.

`./models` è il percorso locale configurabile per i modelli: il worker di
manutenzione vi scriverà durante l'importazione, mentre il worker GPU lo monta
in sola lettura. L'immagine separata `worker-gpu` si costruisce con
`docker compose --profile gpu build worker-gpu`; il Dockerfile vLLM è in
`docker/vllm.Dockerfile`. Sono predisposizioni: l'elaborazione GPU e l'avvio
controllato di vLLM arriveranno con gli adattatori GPU. L'indice
visibile al worker è configurabile in `.env`, senza assumere il numero di GPU.

Per registrare una cartella già presente in `./models`, preparare un JSON in
`.work/metadata.json` con `name`, `type`, `runtime`, `folder` (relativo a
`./models`), `revision` e `license_name`. Quindi accodare il job dall'admin,
in **Modelli → Importa modello locale**, oppure con
`docker compose exec web python manage.py import_local_model /work/metadata.json`.
Il worker `maintenance` calcola il checksum e registra il modello inattivo.

Per importare da Hugging Face, scrivere il token personale nel file locale
`.secrets/hf_token` (ignorato da Git) e usare nell'admin **Modelli → Importa da
Hugging Face**. Il JSON richiede `repo_id` nel formato `organizzazione/modello`,
`requested_revision`, `folder`, `name`, `type`, `runtime` e `license_name`.
Il worker di manutenzione risolve la revisione a un commit, scarica in `./models`
e registra il modello inattivo con checksum. Il token non va inserito nel JSON
o nella chat. Il primo download reale e il benchmark richiedono un modello
scelto per l'installazione.
Il superutente registra la misura del benchmark, conferma la licenza e attiva
il modello sul profilo; può pubblicare una run solo se completa e indicizzata.

Il profilo hardware della prima postazione si importa una sola volta con
`docker compose exec web python manage.py import_hardware_profile config/profiles/initial.json`.
È poi modificabile nell'admin. Il file JSON registra la capacità dichiarata;
non costituisce una misura reale della VRAM disponibile.

I parametri operativi iniziali si installano con
`docker compose exec web python manage.py seed_system_settings`. Il comando è
idempotente e conserva i valori modificati nell'admin.

Per l'inventario, creare un `Archive` nell'admin con mount `/archives` e
abilitare nelle impostazioni le estensioni dei video presenti. Il campione
attuale usa WebM, da aggiungere a `inventory_extensions`. Avviare la scansione
con `docker compose exec web python manage.py scan_archives`; il comando
accoda un job CPU per ogni archivio abilitato. Stato ed errori sono visibili
nelle scansioni dell'admin. Gli archivi sono montati in sola lettura.

## Controlli

I test usano il database PostgreSQL del progetto e si eseguono senza GPU:

```bash
docker compose exec web pytest -q
docker compose exec web ruff check .
docker compose exec web ruff format --check .
docker compose exec web mypy .
```

Il database e la coda richiedono Compose. Nessun test funzionale richiede GPU.
