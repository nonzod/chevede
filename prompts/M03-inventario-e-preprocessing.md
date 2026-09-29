# M03 — Inventario e preprocessing

**Obiettivo:** preparare video reali senza modificare gli archivi.
**Dipende da:** M02.
**Riferimenti PDF:** Pipeline di analisi, inventario e preprocessing; Regole di affidabilità (pp. 7, 11–12).

## Attività

- [ ] Implementare `scan_archives`: filtri, impronta dei file, metadati ffprobe, riconoscimento di modifiche, spostamenti e duplicati.
- [ ] Gestire mount indisponibili interrompendo la scansione senza segnare file mancanti.
- [ ] Implementare `preprocess_video`: audio, scene con PySceneDetect/PyAV, unione/divisione e fotogrammi rappresentativi.
- [ ] Salvare `Scene`, stati e configurazione; tenere gli artefatti nell'area di lavoro e conservare i fotogrammi per revisione.
- [ ] Introdurre upsert, ripresa e gestione separata degli errori transitori e di formato.

## Domande da fare qui

Quali metadati di catalogo esistono già? Come trattare i codec non decodificabili e i duplicati rilevati?

## Completata quando

Scansionare ed elaborare due volte lo stesso campione non duplica dati. Sono verificati mount interrotto, file corrotto, video modificato e frame rate variabile. Le soglie sono configurabili.
