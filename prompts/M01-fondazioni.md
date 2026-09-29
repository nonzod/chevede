# M01 — Fondazioni

**Obiettivo:** avere una base eseguibile e verificabile senza GPU.
**Dipende da:** M00.
**Riferimenti PDF:** Decisioni prese; Architettura; Code e worker; Monitoraggio (pp. 1–3, 6–7, 18–19).

## Attività

- [ ] Creare progetto Python/Django LTS, autenticazione, admin e validazione Pydantic; fissare le versioni nei file delle dipendenze.
- [ ] Preparare Docker Compose con PostgreSQL/pgvector, web e worker CPU; separare immagini worker GPU e vLLM.
- [ ] Predisporre migrazioni, estensioni PostgreSQL, test e controlli `ruff`/`mypy`.
- [ ] Incapsulare Procrastinate in `chevede.jobs`, con code `cpu`, `gpu`, `maintenance` e uso esclusivo di `lock`.
- [ ] Impostare mount in sola lettura, area di lavoro configurabile, gestione segreti, modalità offline, log JSON correlati e health check dei servizi introdotti.

## Domande da fare qui

Quali percorsi usare per archivi, modelli e area di lavoro? Come verranno raggiunti il web e l'admin sulla rete locale?

## Completata quando

Da ambiente pulito si avviano database e applicazione, si applicano le migrazioni e si esegue un job di prova. I controlli automatici passano senza GPU. I comandi reali sono documentati.
