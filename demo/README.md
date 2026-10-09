# Campione di valutazione

Il [percorso minimo del POC](POC.md) indica le verifiche necessarie per una
prima demo utilizzabile e distingue la taratura che può seguire.

Inserire i video in `demo/video/` e le domande con i risultati attesi in
`demo/prompts/casi.md`. Il campione deve coprire audio difficile, silenzi,
musica, interviste, video lunghi e codec diversi. Annotare per ogni video il
permesso di uso nella prova e, per ogni domanda, il risultato atteso nel
catalogo: titolo, nome file, percorso e minuto approssimativo.

Non spostare i file originali durante una scansione. In esecuzione l'archivio
viene montato in sola lettura; file temporanei e dati derivati vanno nell'area
di lavoro configurata.

Stato aggiornato al 2026-09-30: nove video presenti (un WebM e otto MP4),
cinque casi forniti dal committente e un caso di catalogo aggiunto su sua
delega. La richiesta di proseguire autorizza la prova locale del campione;
video e fotogrammi non vengono aggiunti al repository.

I criteri funzionali sono in [prompts/casi.md](prompts/casi.md). Inventario,
run, orientamento dei fotogrammi e limiti osservati sono nel
[rapporto di valutazione](valutazione-2026-09-30.md). Restano da completare
la verifica uditiva della copertura e una domanda su parole effettivamente
pronunciate.

## Caratterizzazione tecnica dell'audio — 2026-10-08

`ffprobe` conferma le seguenti tracce nel campione locale. Le etichette di
lingua sono metadati del contenitore, non una verifica della lingua parlata.

| Video | Traccia audio | Campionamento e canali |
|---|---|---|
| `boris2_anello_del_conte.webm` | Opus, etichetta `eng` | 48 kHz, stereo |
| `karate.mp4` | AAC, etichetta `eng` | 48 kHz, stereo |
| `arrampicata.mp4` | AAC, etichetta `eng` | 48 kHz, stereo |
| `gatto.mp4` | AAC, etichetta `eng` | 48 kHz, stereo |
| `spiaggia_slow.mp4` | nessuna | — |
| `cani.mp4` | AAC, etichetta `eng` | 48 kHz, stereo |
| `capitano_canta.mp4` | AAC, etichetta `eng` | 48 kHz, stereo |
| `piscina.mp4` | AAC, lingua non specificata | 44,1 kHz, mono |
| `Star.Wars.Attack.of.the.Clones.ITA.ENG.AC3.BDRip.1080p.X265_ZMachine.mp4` | AAC, etichetta `ita` | 48 kHz, stereo |

Con `ffmpeg silencedetect=noise=-35dB:d=0.5` sono stati esaminati i primi
due minuti di `boris2_anello_del_conte.webm` e `capitano_canta.mp4`, le clip
brevi per intero e 90 secondi del film a partire da 58:20. Sono stati
rilevati intervalli sotto soglia, per esempio 1,33–2,84 s in
`arrampicata.mp4` e 18,53–22,28 s nella finestra del film. La soglia misura
il livello del segnale: non dimostra assenza di voce né identifica musica o
interviste. Il resto dei video lunghi non è stato esaminato con questo filtro.

**Verifica del parlato — 2026-10-08:** faster-whisper locale con VAD ha
restituito «Tu la firmi senza data» a 1:03–1:05 in
`boris2_anello_del_conte.webm`. Il committente ha ascoltato la clip 1:00–1:30
e corretto la frase in «Tu la firmi senza date», a 00:02–00:04 della clip,
ossia circa 1:02–1:04 del file originale. Il [caso 7](prompts/casi.md)
usa questa verifica come atteso reale; la ricerca non è ancora stata eseguita.
Per ascoltare il tratto, estrarre 1:00–1:30 con
`ffmpeg -ss 60 -t 30 -i demo/video/boris2_anello_del_conte.webm -vn /tmp/chevede-boris-60-90.wav`
e riprodurre `/tmp/chevede-boris-60-90.wav`. Il file originale dura 23:08,86;
la clip estratta dura circa 30 secondi. I tempi indicati sulla clip vanno
quindi sommati a 1:00 per ottenere quelli del file originale.

**Verifica ancora necessaria:** ascoltare porzioni del campione e annotare
per file intervalli di parlato difficile, musica, silenzio e interviste.
Il caso 7 fornisce già una frase pronunciata confermata all'ascolto; la
ricerca non è ancora stata eseguita. Il caso sul canto non vale come prova
di ricerca nelle trascrizioni.

### Scheda per completare l'ascolto M00

Gli estratti seguenti sono stati creati il 2026-10-08 con `ffmpeg`, solo in
`/tmp`, senza alterare i video. `ffprobe` ne conferma la durata indicata.
I nomi e i casi di valutazione suggeriscono cosa controllare, ma non
costituiscono una classificazione uditiva.

| Estratto locale | Posizione nel video | Durata | Da verificare ascoltando |
|---|---|---:|---|
| `/tmp/chevede-m00-capitano-40-75.ogg` | `capitano_canta.mp4`, 0:40–1:15 | 35 s | Voce che canta attorno a 0:49; eventuale musica riprodotta, voce coperta o più interlocutori. |
| `/tmp/chevede-boris-60-90.ogg` | `boris2_anello_del_conte.webm`, 1:00–1:30 | 30 s | Frase del caso 7 già confermata; eventuale parlato difficile o sovrapposto. |
| `/tmp/chevede-m00-boris-600-630.ogg` | `boris2_anello_del_conte.webm`, 10:00–10:30 | 30 s | Eventuali turni di parola o musica. |
| `/tmp/chevede-m00-film-3500-3530.ogg` | film, 58:20–58:50 | 30 s | Intervallo sotto soglia 58:38,53–58:42,28 rilevato da `silencedetect`; verificare se è davvero silenzio e se vi sono dialoghi o musica. |
| `/tmp/chevede-m00-arrampicata-0-10.ogg` | `arrampicata.mp4`, 0:00–0:10 | 10 s | Intervallo sotto soglia 0:01,33–0:02,84; verificare se è davvero silenzio. |

Per ricreare un estratto mancante: `ffmpeg -ss INIZIO_IN_SECONDI -t DURATA_IN_SECONDI -i demo/video/NOME_FILE -vn -c:a libopus -b:a 64k /tmp/NOME_ESTRATTO.ogg`.
Annotare il file, l'intervallo originale e ciò che si sente per ogni categoria;
se una categoria manca in questi estratti, ascoltare altre porzioni del
campione o aggiungere un video concordato. Non segnare completata la prima
attività di M00 finché la copertura non è stata confermata.
