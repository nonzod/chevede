# M01 — Fondazioni

**Obiettivo:** avere una base eseguibile e verificabile senza GPU.
**Dipende da:** M00.
**Riferimenti PDF:** Decisioni prese; Architettura; Code e worker; Monitoraggio (pp. 1–3, 6–7, 18–19).

## Attività

- [x] Creare progetto Python/Django LTS, autenticazione, admin e validazione Pydantic; fissare le versioni nei file delle dipendenze.
- [x] Preparare Docker Compose con PostgreSQL/pgvector, web e worker CPU; separare immagini worker GPU e vLLM.
- [x] Predisporre migrazioni, estensioni PostgreSQL, test e controlli `ruff`/`mypy`.
- [x] Incapsulare Procrastinate in `chevede.jobs`, con code `cpu`, `gpu`, `maintenance` e uso esclusivo di `lock`.
- [x] Impostare mount in sola lettura, area di lavoro configurabile, gestione segreti, modalità offline, log JSON correlati e health check dei servizi introdotti.

**Avanzamento 2026-09-29:** Compose avvia PostgreSQL 17 con pgvector, migra il
database e avvia web e worker CPU. `vector` e `unaccent` sono presenti; Django
admin e auth sono disponibili. Il job `probe_job` è stato accodato ed eseguito
dal worker con stato `succeeded`. `/health/` risponde e Procrastinate segnala
connessione, migrazioni e app corrette. Passano `pytest -q` (2 test), `ruff
check .`, `ruff format --check .` e `mypy .`. L'archivio di prova è montato in
sola lettura, l'area di lavoro è configurabile, i segreti locali sono in `.env`
non versionato e i log sono JSON con i quattro identificatori correlati.

**Ulteriori verifiche 2026-09-29:** immagine `worker-gpu` costruita separatamente;
Dockerfile vLLM verificato senza scaricare l'immagine pesante. Un job fake sulla
coda `gpu` è stato accodato con `lock=gpu:0` e senza `queueing_lock`, poi eseguito
con stato `succeeded` senza GPU. Il worker CPU usa un avvio che lascia tutte le
righe operative in JSON; un nuovo job CPU è riuscito. I bind non creano
automaticamente percorsi host mancanti; `/archives` è confermato in sola lettura.
Passano 4 test, `ruff check`, `ruff format --check` e `mypy`, anche dall'immagine
web di sviluppo. Compose resta sano.

**Verifica finale della base:** il web di sviluppo usa `runserver_json`; avvio e
richieste HTTP osservati come righe JSON. Il worker CPU produce log JSON,
elabora i job e risulta sano; anche PostgreSQL e web risultano sani. Da ambiente
pulito Compose ha creato il database, applicato le migrazioni e completato un
job senza GPU. I comandi sono documentati in `README.md` e `AGENTS.md`.

**Accesso LAN 2026-09-29:** il committente ha confermato percorsi locali (`demo/video`, `.work`, `./models`) e accesso tramite qualunque IP locale. Web è pubblicato su `0.0.0.0:8000`; `DJANGO_ALLOWED_HOSTS=*` accetta i nomi Host della LAN. Una richiesta di prova con Host `192.168.1.123:8000` ha ricevuto la risposta di `/health/`. Il firewall della workstation definisce quali reti raggiungono la porta.

**Pendenze:** l'immagine vLLM non è stata avviata e il
worker GPU contiene solo le dipendenze di base: runtime, adattatori e prove su
più GPU appartengono a M04/M05. I fake non certificano l'hardware. I criteri
funzionali di M01 sono soddisfatti; M00 resta da chiudere con i casi reali.

## Domande da fare qui

Quali percorsi usare per archivi, modelli e area di lavoro? Come verranno raggiunti il web e l'admin sulla rete locale?

## Completata quando

Da ambiente pulito si avviano database e applicazione, si applicano le migrazioni e si esegue un job di prova. I controlli automatici passano senza GPU. I comandi reali sono documentati.
