# M04 — estensione POC parlato alle clip, 2026-10-13

La run di prova 13 usa `analysis_sources=speech`, profilo 1 `phased` e i
modelli già abilitati 1/2/4. Lo snapshot è
`9e7c8ed798a281052cafbfb3d8b017b0fadff5e38341f00bfc1c5700db87f295`.
Il valore corrente di `analysis_sources` è stato riportato a `full` dopo la
creazione. La run 11 resta pubblicata; la 13 non è pubblicata.

Il lotto 9, GPU 0, ha indicizzato i video 1 e 3–9 in 160,1 s, senza errori.
Otto passi `indexed` e otto `transcript_embedding` risultano completi. Ci sono
41 blocchi parlati con embedding: 35 in Boris, 1 in arrampicata, 1 in cani,
3 in capitano e 1 in piscina. Karate, gatto e spiaggia non hanno blocchi
parlati; la spiaggia è priva di traccia audio. Nessuna scena ha embedding
visivo. Il rapporto completo con segmenti, tempi e snapshot è in
`.work/trials/run-13/report.json`.

La frase Boris «Tu la firmi, senza data» compare nel segmento a 63,08 s e
nel blocco 58,14–82,83 s con embedding del modello 1. Il preflight esplicito
`--run-id 13` passa per tutti gli otto video: `demo_reader` li vede,
`demo_denied` non li vede. Il preflight segnala separatamente i video
indicizzati senza parlato, senza scambiare lo zero per un embedding mancante.

## Revisione ancora necessaria

Le clip WAV per confrontare audio e trascrizione sono in
`.work/trials/run-13/audio-review/`: arrampicata 00:30–00:42, cani
00:00–00:10, capitano 00:00–00:48 e 02:15–02:47, piscina 00:00–00:10.
Alcune parole sembrano incerte nel testo automatico, per esempio «Poi
naccio» nei cani. Non dichiariamo verificata la qualità senza ascolto.
Il canto nel capitano produce parole trascritte, ma ASR e diarizzazione non
dimostrano da soli che la voce canti o che sia distinta da radio/TV: il caso
funzionale sul canto resta aperto. Prima di pubblicare la run 13 servono
ascolto, verifica dei risultati di ricerca e della chat sulla nuova run.
