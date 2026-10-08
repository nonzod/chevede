# Prova di backup e ripristino — 2026-10-08

**Decisione.** Conservare insieme un dump PostgreSQL in formato custom e i fotogrammi nell'area di lavoro, mantenendo i percorsi relativi usati da `Scene.representative_frame`. Verificare il ripristino in un PostgreSQL isolato prima di considerare utilizzabile il backup. Archivi video e modelli locali richiedono una propria copia secondo la politica dell'installazione; questa prova riguarda database e fotogrammi.

**Motivo.** Il database contiene le relazioni e i percorsi, mentre i JPEG sono file esterni. Ripristinare solo una delle due parti lascia scene senza fotogramma.

**Prova locale.** Da PostgreSQL 17/pgvector 0.8.6 è stato prodotto `pg_dump -Fc`; sono stati archiviati i JPEG sotto `.work/run-*/video-*/scenes/`. Il dump è stato caricato con `pg_restore --no-owner --no-acl` in un container temporaneo della stessa immagine, senza porte esposte e senza modificare il database originale. I conteggi prima/dopo coincidono: 1.794 scene, 10 video, 3 run, 79 migrazioni Django. Tutti i 1.794 percorsi `representative_frame` del database ripristinato esistono nell'estrazione e i contenuti coincidono con gli originali per SHA-256; 0 mancanti e 0 differenze. Il container temporaneo è stato rimosso. Gli artefatti di prova restano in `/tmp/chevede-backup-trial-20261008/` e non sono un backup durevole.

**Limite operativo.** Questa verifica controlla il campione locale al momento della prova. Per un backup ordinario consistente, sospendere i job che scrivono database o area di lavoro durante l'acquisizione delle due parti, oppure usare uno snapshot coerente di entrambi. Provare periodicamente il ripristino e custodire il backup fuori dalla workstation.
