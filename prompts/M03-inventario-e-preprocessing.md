# M03 — Inventario e preprocessing

**Obiettivo:** preparare video reali senza modificare gli archivi.
**Dipende da:** M02.
**Riferimenti PDF:** Pipeline di analisi, inventario e preprocessing; Regole di affidabilità (pp. 7, 11–12).

## Attività

- [x] Implementare `scan_archives`: filtri, impronta dei file, metadati ffprobe, riconoscimento di modifiche, spostamenti e duplicati.
- [x] Gestire mount indisponibili interrompendo la scansione senza segnare file mancanti.
- [ ] Implementare `preprocess_video`: audio, scene con PySceneDetect/PyAV, unione/divisione e fotogrammi rappresentativi.
- [ ] Salvare `Scene`, stati e configurazione; tenere gli artefatti nell'area di lavoro e conservare i fotogrammi per revisione.
- [ ] Introdurre upsert, ripresa e gestione separata degli errori transitori e di formato.

**Inventario 2026-09-29:** `ffprobe` è installato nel container CPU. Il job
`scan_archives` usa la coda `cpu` e un lock per archivio. `ArchiveScan` conserva
stato e hash delle impostazioni; `Video` conserva impronta, metadati tecnici,
presenza ed eventuale possibile duplicato. Un mount assente o interrotto non
marca i video come mancanti. Un file sostituito mantiene un record separato se
già referenziato da una run. Tre scansioni reali dei due WebM hanno trovato
sempre 2 file, senza errori né duplicazioni nel catalogo. I test coprono
scansione ripetuta, spostamento, copia, sostituzione, mount interrotto, errore
di formato e retry di `ffprobe`; 32 test complessivi passano su PostgreSQL.
Il campione non prova ancora file corrotto reale o frame rate variabile. La
decisione è in `docs/decisions/2026-09-29-inventario-archivi.md`.

**Preprocessing audio 2026-09-29:** `preprocess_video_audio` è accodato su CPU con lock per coppia run/video. Estrae WAV PCM mono 16 kHz solo in `/work`, salva stato e hash della run in `PipelineStep`, salta l'artefatto già completo e riaccoda gli errori transitori con backoff entro il limite configurato. File senza traccia audio diventano `skipped`; audio invalido e sorgente cambiata fermano il passo. La tabella `Scene` e l'admin in sola lettura sono pronti, ma il rilevamento dei tagli, i fotogrammi e la persistenza delle scene sono ancora da implementare. Quattro test PostgreSQL coprono idempotenza, ripresa, backoff e salto di video senza audio; 36 test complessivi passano. L'estrazione reale del WebM VP9/Opus breve ha prodotto PCM 16 kHz mono. `ruff` e `mypy` passano. L'aggiunta di PySceneDetect/PyAV è in attesa della conferma richiesta al committente; non è una prova di scene o frame rate variabile.

## Domande da fare qui

Quali metadati di catalogo esistono già? Come trattare i codec non decodificabili e i duplicati rilevati?

## Completata quando

Scansionare ed elaborare due volte lo stesso campione non duplica dati. Sono verificati mount interrotto, file corrotto, video modificato e frame rate variabile. Le soglie sono configurabili.
