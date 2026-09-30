# M03 — Inventario e preprocessing

**Obiettivo:** preparare video reali senza modificare gli archivi.
**Dipende da:** M02.
**Riferimenti PDF:** Pipeline di analisi, inventario e preprocessing; Regole di affidabilità (pp. 7, 11–12).

## Attività

- [x] Implementare `scan_archives`: filtri, impronta dei file, metadati ffprobe, riconoscimento di modifiche, spostamenti e duplicati.
- [x] Gestire mount indisponibili interrompendo la scansione senza segnare file mancanti.
- [x] Implementare `preprocess_video`: audio, scene con PySceneDetect/PyAV, unione/divisione e fotogrammi rappresentativi.
- [x] Salvare `Scene`, stati e configurazione; tenere gli artefatti nell'area di lavoro e conservare i fotogrammi per revisione.
- [x] Introdurre upsert, ripresa e gestione separata degli errori transitori e di formato.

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

**Preprocessing audio 2026-09-29:** `preprocess_video_audio` è accodato su CPU con lock per coppia run/video. Estrae WAV PCM mono 16 kHz solo in `/work`, salva stato e hash della run in `PipelineStep`, salta l'artefatto già completo e riaccoda gli errori transitori con backoff entro il limite configurato. File senza traccia audio diventano `skipped`; audio invalido e sorgente cambiata fermano il passo. Quattro test PostgreSQL coprono idempotenza, ripresa, backoff e salto di video senza audio. L'estrazione reale del WebM VP9/Opus breve ha prodotto PCM 16 kHz mono. Vedi `docs/decisions/2026-09-29-preprocessing-audio.md`.

**Scene 2026-09-29:** dopo la conferma del committente sono state fissate PySceneDetect 0.7.1 e PyAV. `preprocess_video` esegue audio e scene con `AdaptiveDetector` sul backend PyAV. Unisce tagli contigui simili tramite istogrammi HSV, divide le riprese lunghe nei punti di maggiore cambiamento e salva un JPEG ridimensionato per scena nell'area di lavoro. Soglie, intervalli, larghezza e qualità sono impostazioni versionate nello snapshot della run. Scene e passi sono salvati con hash; la seconda esecuzione non duplica righe né ricalcola artefatti integri. Un test integrato con video VP9/Opus generato esegue il job due volte; altri test coprono recupero di un JPEG mancante, sorgente modificata durante l'analisi, frame rate variabile sintetico e file corrotto. Una clip AV1 reale di 20 secondi ha prodotto 5 scene e JPEG. 44 test complessivi passano su PostgreSQL, `ruff` e `mypy` passano. Restano da verificare l'elaborazione completa del video del committente, il suo permesso d'uso e la qualità delle soglie sul campione concordato.

## Domande da fare qui

**Chiusura funzionale 2026-09-29:** il video `demo/video/boris2_anello_del_conte.webm`
(AV1/Opus, circa 23 minuti) è stato censito e preprocessato nella run 1:
audio completato, 310 scene e relativi JPEG prodotti in `.work`. Il job
successivo sulla stessa run ha mantenuto 310 scene e i contatori dei passi a
un tentativo. La run resta non pubblicata, perché trascrizione e indicizzazione
non sono ancora implementate. I test coprono mount interrotto, file corrotto,
sorgente modificata e VFR sintetico; le soglie sono configurabili. M03 soddisfa
i criteri funzionali. La qualità dei tagli sul campione resta da valutare con i
casi attesi di M00.

Quali metadati di catalogo esistono già? Come trattare i codec non decodificabili e i duplicati rilevati?

## Completata quando

**Verifica sul nuovo campione 2026-09-30:** sette nuove clip hanno prodotto
14 scene nella run 2; audio della spiaggia correttamente saltato perché
privo di traccia. Il film lungo è ancora in elaborazione. Il campione ha
evidenziato JPEG ruotati: introdotto `scene_apply_display_rotation`,
versionato e attivo dal prossimo lotto, con compatibilità degli snapshot
precedenti. Run 3 sui due video ruotati completata e ripetuta senza
duplicati. Tre prove sintetiche confrontano le rotazioni con ffmpeg.
Il singolo JPEG della scena della barca può perdere il mare visibile a
00:37: qualità del campionamento da migliorare prima di certificare il caso.
Dettagli e stato del worker in `demo/valutazione-2026-09-30.md`.

Scansionare ed elaborare due volte lo stesso campione non duplica dati. Sono verificati mount interrotto, file corrotto, video modificato e frame rate variabile. Le soglie sono configurabili.
