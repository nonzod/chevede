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
