# Inventario conservativo degli archivi

**Data:** 2026-09-29

**Decisione:** il catalogo `Video` conserva impronta parziale (dimensione e SHA-256 di inizio/fine), modifica, metadati `ffprobe` e presenza. Ogni scansione salva i parametri e il relativo hash. I dati del catalogo descrivono i file sorgente prima della selezione in una `AnalysisRun`; i dati derivati dall'analisi resteranno legati a run e hash.

**Motivo:** le scansioni devono riconoscere modifiche, spostamenti e possibili duplicati senza leggere interamente ogni video. Se la lettura del mount si interrompe, la scansione fallisce e non cambia la presenza dei file non visti. Un file sostituito che appartiene già a una run conserva un record storico separato.

**Limite:** l'impronta parziale segnala duplicati possibili, non prova l'identità integrale dei file. Le verifiche su codec corrotti reali e frame rate variabile restano da eseguire sul campione appropriato.
