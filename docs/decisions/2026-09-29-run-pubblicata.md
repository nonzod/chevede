# Run di analisi e pubblicazione

**Data:** 2026-09-29

**Decisione:** una `AnalysisRun` conserva uno snapshot immutabile della configurazione e un insieme di video fissato all'avvio. Lotti, passi e correzioni riportano la run e il suo hash. Una sola run può risultare pubblicata; il cambio avviene in una transazione con lock PostgreSQL.

**Motivo:** confronti e ricalcoli devono convivere senza mescolare risultati. La chat userà soltanto i dati della run pubblicata.

**Limite attuale:** la verifica della completezza dei risultati e i permessi di pubblicazione saranno aggiunti insieme alla pipeline e ai ruoli. L'azione di pubblicazione non è esposta nell'admin.
