# Run di analisi e pubblicazione

**Data:** 2026-09-29

**Decisione:** una `AnalysisRun` conserva uno snapshot immutabile della configurazione e un insieme di video fissato all'avvio. Lotti, passi e correzioni riportano la run e il suo hash. Una sola run può risultare pubblicata; il cambio avviene in una transazione con lock PostgreSQL.

**Motivo:** confronti e ricalcoli devono convivere senza mescolare risultati. La chat userà soltanto i dati della run pubblicata.

**Stato:** la creazione della run salva snapshot e video atomicamente. La pubblicazione richiede un passo `indexed` completo per ogni video. I permessi e l'azione admin saranno aggiunti dopo la decisione sui ruoli; la pipeline dovrà produrre i passi e i dati derivati corrispondenti.
