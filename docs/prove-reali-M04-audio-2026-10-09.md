# M04 — revisione oggettiva audio e diarizzazione

Prove locali del 2026-10-09: `.work/trials/run-4/report.json` e `.work/trials/run-10/report.json`, entrambi esportati con `--include-evidence`. La run 4 copre i sette clip brevi ma non i due video lunghi; la run 10 contiene i video 5, 7 e 9. I rapporti restano locali perché includono percorsi e trascrizioni.

| Controllo | Risultato |
|---|---|
| Run 4: segmenti trascritti | 25: video 4 = 2, 7 = 2, 8 = 20, 9 = 1; gli altri = 0. |
| Run 4: etichette voce | 13 `Voce 1`, 10 `Voce 2`, 2 senza assegnazione; nessun nome di persona nel campo `speaker`. |
| Run 4: integrità | 25/25 segmenti con testo non vuoto, inizio ≥ 0 e fine > inizio; tutti entro la durata del rispettivo video. |
| Run 10: segmenti trascritti | 3: video 7 = 2 e 9 = 1; coincidono per testo, tempi e voce con quelli della run 4. Il video 5 non contiene segmenti. |

I due segmenti non assegnati del video 7 hanno confidenza circa 0,48; uno contiene una parola sospetta. Nel video 8, che include canto, alcune trascrizioni di nomi o parole sono plausibilmente errate e un segmento dura circa 31 secondi per una sola parola. Questi sono segnali da verificare ascoltando l'audio, non errori accertati dalla sola lettura del testo. L'integrità del report non misura accuratezza ASR, copertura del parlato o correttezza dell'attribuzione `Voce 1`/`Voce 2`.

Per accettare l'audio del POC serve ascolto con confronto temporale almeno dei video 7, 8 e 9, registrando trascrizioni errate, parlato mancato e scambi di voce nel CSV di revisione. Il canto del video 8 resta un'estensione della demo: non usarlo come criterio di successo della ricerca parlata. Nessun modello audio o profilo viene approvato sulla base di questo controllo.

**Per la demo circoscritta:** l'ascolto è un gate per ogni video e per ogni query parlata effettivamente inclusi. Se il video 8 e il canto sono esclusi dalla demo, la loro revisione può seguire il POC; i video 7 e 9 richiedono comunque ascolto se restano nel campione. Il controllo strutturale dei 25 segmenti non sostituisce questa verifica qualitativa.

## Controllo mirato della run 10 per la demo (2026-10-09)

Interrogazione del database e controllo dei WAV locali `.work/run-10/video-{7,9}/audio.wav`:

| Video | Segmenti nel DB | Audio locale | Voce e confidenza |
|---|---|---|---|
| 7 | 1,460–2,480 s; 3,180–3,820 s | WAV mono PCM 16 kHz, 18,027 s | Entrambi senza voce assegnata; confidenza 0,483 ciascuno. |
| 9 | 5,040–10,130 s | WAV mono PCM 16 kHz, 10,147 s | `Voce 1`; confidenza 0,775. |

I tre intervalli rientrano nei rispettivi WAV. Per ciascun video esiste un blocco `TranscriptChunk`: il testo è esattamente la concatenazione dei segmenti collegati, i tempi ne coprono l'intervallo e il documento full-text è presente. Entrambi i blocchi hanno embedding del modello registrato 1, con 1024 componenti finite e norma circa 1; il loro hash coincide con quello della run 10. I passi audio ed embedding delle trascrizioni risultano completi. La run resta non pubblicata. Questo conferma la coerenza dei dati indicizzati, non la correttezza delle parole o delle voci.

Per rendere rapido l'ascolto sono stati estratti tre WAV locali, con 0,5 s di contesto prima e dopo ciascun segmento, in `.work/trials/run-10/audio-review/` (`video-7-segment-1.wav`, `video-7-segment-2.wav`, `video-9-segment-1.wav`). Non sono versionati. In questa sessione non era disponibile un canale di ascolto dell'audio: **nessuno dei tre segmenti è stato verificato all'orecchio**. Il secondo segmento del video 7 resta sospetto per la parola segnalata sopra; non si può classificarla come errore dalla sola trascrizione. Restano da confrontare i tre segmenti con i WAV, ascoltare anche gli intervalli senza trascrizione per rilevare parlato omesso e verificare l'attribuzione della voce nel video 9. Il gate audio della demo per i video 7 e 9 resta aperto.
