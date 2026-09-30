# Valutazione del campione — 2026-09-30

## Inventario

Archivio locale `demo`, montato in sola lettura su `/archives`. La scansione
5 (job 10) ha visto nove file, senza errori ffprobe. Il precedente WebM
`Full Metal Jacket…` non è più presente; il catalogo conserva il suo record
come assente. Gli otto MP4 citati nei casi sono presenti e tutti i minuti
indicati rientrano nelle rispettive durate. I titoli forniti dal committente
sono stati salvati nel DB, senza ricavarli dal contenuto dei fotogrammi.

| File | Durata da ffprobe | Video / audio | ID video |
|---|---:|---|---:|
| `boris2_anello_del_conte.webm` | 23:08.861 | AV1 / Opus | 1 |
| `karate.mp4` | 00:08.224 | H.264 / AAC | 3 |
| `arrampicata.mp4` | 00:47.701 | H.264 / AAC | 4 |
| `gatto.mp4` | 00:04.139 | H.264 / AAC | 5 |
| `spiaggia_slow.mp4` | 00:14.533 | H.264 / senza audio | 6 |
| `cani.mp4` | 00:18.097 | H.264 / AAC | 7 |
| `capitano_canta.mp4` | 04:22.455 | H.264 / AAC | 8 |
| `piscina.mp4` | 00:10.148 | H.264 / AAC | 9 |
| `Star.Wars.Attack.of.the.Clones.ITA.ENG.AC3.BDRip.1080p.X265_ZMachine.mp4` | 2:22:27.904 | H.264 / AAC italiano | 10 |

Il nome dell'ultimo file contiene `X265`, ma il codec rilevato è H.264.
La durata del contenitore può includere una coda audio oltre l'ultimo
fotogramma: per `gatto.mp4` la scena termina a 3.709 s, il contenitore a
4.139 s. Non usare automaticamente la durata del contenitore come ultimo
timestamp visivo.

## Run e verifiche

- Run 2: otto nuovi video, job CPU 11–18, configurazione
  `8e74307954d2786ab7f93e99fe80dcea88c2d84ebff7d33cf0002402ea0141ac`.
  Sette clip completate: 14 scene complessive. Audio della spiaggia saltato
  con `no_audio_stream`; sei WAV prodotti per le altre clip. Film lungo:
  audio completato, scene ancora in elaborazione all'ultima lettura.
- Run 3: verifica della correzione di orientamento su karate e cani,
  configurazione
  `024144c039ab7945464c44f163fb835d75fa24de3c0d4618a74afda149fb6612`.
  Due scene, quattro passi completati; seconda esecuzione con gli stessi
  ID e senza ricalcolo. JPEG esaminati visivamente, correttamente orientati.
- Nessuna di queste run è pubblicata o indicizzata. Ricerca e chat non
  sono ancora implementate. Queste verifiche riguardano il preprocessing,
  non la capacità di rispondere automaticamente alle domande.
- Build web/worker CPU riuscita; 67 test passati nel container aggiornato
  con PostgreSQL. `ruff check`, `ruff format --check` e `mypy` passano.
  Il totale include i test del primo client vLLM (M04), eseguiti con un
  trasporto finto. Nessun server o modello vLLM reale è stato provato.

## Riscontri sui casi

| Caso | Riscontro | Verifica ancora necessaria |
|---|---|---|
| 1 — mare | Il JPEG della spiaggia mostra il mare. A 00:37 della barca l'acqua e la costa sono visibili. La scena 00:12.092–00:52.568 ha però un JPEG centrale a circa 00:32.330, quasi tutto interno. | Il singolo fotogramma può perdere l'evento breve; valutare più fotogrammi o una diversa segmentazione su una nuova configurazione. Verificare esclusione della piscina con ricerca reale. |
| 2 — sport | I fotogrammi mostrano pratica di arti marziali, arrampicata e piscina. Orientamento del karate corretto nella run 3. | Qualità delle descrizioni e recupero dei tre risultati. |
| 3 — canto | Il committente richiede di riconoscere il canto dall'audio. | Capacità non coperta da ASR/diarizzazione: progettare l'estensione e l'esclusione di radio/TV. Nessun esito positivo attribuito al caso. |
| 4 — animali | Gatto visibile; cani con un oggetto tra le bocche. Orientamento dei cani corretto nella run 3. | Distinguere gioco da altre azioni richiede contesto temporale; un'immagine non dimostra da sola l'azione. |
| 5 — sonno e agitazione | A 58:58 si vede una persona distesa a occhi chiusi. Il committente accetta segni visibili e ±2 minuti, senza inferire sogni o incubi. | Verificare l'agitazione su più istanti e confrontare le scene prodotte dal film lungo. |

I riscontri visivi sono una revisione del campione, non output di un VLM
registrato e non misure di precisione o richiamo. I fotogrammi di confronto
estratti con ffmpeg sono temporanei; gli originali sono rimasti invariati.

## Criteri ancora da completare (M00)

- Mare dalla barca confermato. Su delega del committente sono stati adottati
  criteri di pertinenza nell'intervallo e annotazione dello scarto temporale
  per i casi 1–4; il caso 5 mantiene ±2 minuti. Esito positivo solo con tutti
  gli attesi recuperati e senza esclusioni esplicite.
- Aggiunto un caso di catalogo sul titolo «Karate». Resta da annotare almeno
  un caso di parole effettivamente pronunciate: il canto non sostituisce
  una prova di ricerca nella trascrizione.
- Copertura di audio difficile, musica, interviste e silenzi ancora da
  annotare; l'assenza di una traccia audio è già verificata nella spiaggia.
- Responsabile dei risultati attesi e delle tolleranze: committente.
  Responsabile delle verifiche tecniche: sviluppo.

## Ripresa

Il preprocessing del film nella run 2 è terminato: audio e scene completi,
1468 scene. Il worker è stato aggiornato dopo la conclusione del video.
Resta la revisione delle scene intorno a 58:58. Adattatori, ricerca e chat
sono verificati con fake e dati di test; proseguire M04 con controllore GPU
e M05 con popolamento automatico degli indici. Nessun modello reale è ancora
registrato o validato sul profilo hardware.
