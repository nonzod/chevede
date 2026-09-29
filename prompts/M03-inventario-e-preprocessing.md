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

## Domande da fare qui

Quali metadati di catalogo esistono già? Come trattare i codec non decodificabili e i duplicati rilevati?

## Completata quando

Scansionare ed elaborare due volte lo stesso campione non duplica dati. Sono verificati mount interrotto, file corrotto, video modificato e frame rate variabile. Le soglie sono configurabili.
