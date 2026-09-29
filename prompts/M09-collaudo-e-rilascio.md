# M09 — Osservabilità, recupero e rilascio

**Obiettivo:** consegnare un'installazione misurata, gestibile e recuperabile.
**Dipende da:** M08.
**Riferimenti PDF:** Monitoraggio; Backup e aggiornamenti; Rischi e misure (pp. 18–21).

## Attività

- [ ] Completare Prometheus/Grafana e metriche di applicazione, vLLM, GPU, host e PostgreSQL; integrare GlitchTip tramite SDK Sentry senza tracing LLM.
- [ ] Configurare allarmi per heartbeat, mancato avanzamento, OOM, vLLM, mount, spazio, errori e latenza; soglie modificabili.
- [ ] Verificare health check, riavvio automatico e rotazione log di tutti i servizi.
- [ ] Automatizzare backup di database e fotogrammi su destinazione separata, con conservazione configurabile; provare ripristino e ricostruzione del registro modelli.
- [ ] Documentare installazione, aggiornamento con dump preventivo e migrazioni, recupero, importazione offline e operazioni ordinarie.
- [ ] Eseguire collaudo sul campione concordato, inclusi permessi, ripresa, guasti e qualità della ricerca; misurare capacità e latenza con chat e ingestione insieme.

## Domande da fare qui

Dove conserviamo i backup e chi ne verifica il ripristino? Chi riceve gli allarmi? I risultati consentono il rilascio e l'ingestione dell'archivio previsto?

## Completata quando

Installazione e ripristino sono ripetibili da istruzioni scritte; il collaudo soddisfa i criteri concordati. Nell'indice restano evidenze, limiti noti, decisione di rilascio e prossimo passo operativo, senza segnare conclusa l'ingestione prima che lo sia.
