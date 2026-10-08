# M00 — Perimetro e valutazione

**Obiettivo:** definire casi d'uso e criteri funzionali indipendenti dalla macchina di prova.
**Riferimenti PDF:** Scopo e principi; Rischi e punti aperti; Da misurare nella prova di fattibilità (pp. 1, 19–21).

## Attività

- [ ] Concordare un campione con audio difficile, silenzi, musica, interviste, riprese lunghe e codec diversi.
- [x] Raccogliere domande reali e risultati attesi, distinguendo visivo, parlato e catalogo.
- [x] Registrare la RTX 4070 Ti con 12 GB di VRAM come hardware iniziale; raccogliere spazio locale, mount e disponibilità dei modelli come dati di configurazione.
- [x] Concordare criteri funzionali per qualità e recupero degli errori; tenere gli obiettivi prestazionali legati alla singola installazione.

**Avanzamento 2026-10-08:** completato l'inventario tecnico delle tracce
audio dei nove video con `ffprobe`: Opus, AAC, stereo, mono e assenza di
traccia; campionati intervalli sotto soglia con `ffmpeg silencedetect`.
Metodo, finestre e limiti sono in `demo/README.md`. La prima attività resta
aperta: i metadati non attestano parlato difficile, musica o interviste e
non sostituiscono l'ascolto del resto del campione. Il caso parlato 7 ha ora
un atteso confermato all'ascolto in `demo/prompts/casi.md`.

**Preparazione ascolto 2026-10-08:** trascritti automaticamente 30 secondi di
`boris2_anello_del_conte.webm` con faster-whisper e VAD, usando il modello
locale già provato in M04. Registrato in `demo/prompts/casi.md` un candidato
parlato a 1:03–1:05. Il committente ha corretto il testo e il tempo dopo
l'ascolto; serve ancora classificare parlato difficile, musica e interviste
nel campione.

**Verifica 2026-10-08:** il committente ha ascoltato la clip 1:00–1:30
estratta in `/tmp/chevede-boris-60-90.ogg`: «Tu la firmi senza date» a
00:02–00:04 della clip, pari a circa 1:02–1:04 del video originale. Il caso 7
è un atteso reale, ancora non eseguito sulla ricerca.

**Consegna ascolto 2026-10-08:** preparati e verificati con `ffprobe` cinque
brevi estratti locali (compresa la clip Boris già confermata). La scheda in
`demo/README.md` riporta percorsi, tempi originali e categorie da controllare.
L'attività sul campione resta aperta fino alla classificazione uditiva di
parlato difficile, musica, silenzi e interviste; lo sviluppo prepara gli
estratti, il committente conferma ciò che si sente e indica eventuali esempi
mancanti. Il caso parlato 7 soddisfa già il requisito della frase verificata.

**Avanzamento 2026-09-30:** nove video censiti senza errori; cinque casi
forniti dal committente e uno di catalogo aggiunto su sua delega. Criteri
di pertinenza e successo definiti in `demo/prompts/casi.md`; mare valido
anche dalla barca, caso 5 limitato ai segni visibili con ±2 minuti. Il caso
3 richiede riconoscimento del canto nell'audio, capacità aggiuntiva ancora
da progettare. Autorizzata la prova locale tramite la richiesta di proseguire.
Restano da annotare la copertura di audio difficile, silenzi, musica e
interviste e almeno un atteso su parole pronunciate. Responsabile: sviluppo
per la revisione del campione, committente per eventuali esempi mancanti.
Prossimo passo: completare questa copertura, senza bloccare M04. Vedi
`demo/valutazione-2026-09-30.md` per run, scene e limiti osservati.

**Avanzamento 2026-09-29:** `demo/video/` contiene due WebM, letti in sola
lettura tramite `/archives`: uno AV1/Opus di circa 23 minuti e uno VP9/Opus
di circa 2 minuti. `ffprobe` legge entrambi; la copertura di silenzi, audio
difficile, interviste e frame rate variabile non è ancora verificata.
`demo/prompts/casi.md` non contiene domande né risultati attesi. La macchina
iniziale è una RTX 4070 Ti nominale da 12 GB; `nvidia-smi` riporta 12282 MiB,
senza costituire un benchmark. Sul volume locale c'erano circa 374 GB liberi;
`./models` era vuota. Nessun criterio funzionale o prestazionale è stato ancora
concordato. Prossimo passo: annotare permesso d'uso, 3–5 domande con risultati
attesi e copertura dei casi mancanti, poi definire criteri di valutazione.

## Domande da fare qui

Quali video possiamo usare? Quali scadenze, orari di chat e finestre di elaborazione dobbiamo considerare? L'hardware futuro potrà essere definito in seguito, senza bloccare lo sviluppo.

**Risposta 2026-09-29:** il committente non fissa obiettivi di tempo di risposta né fasce orarie di elaborazione; i relativi limiti operativi saranno configurabili. Il video in `demo/video/` è stato elaborato localmente per verificare M03. I casi reali e i risultati attesi sono ancora in compilazione in `demo/prompts/casi.md`; serviranno per valutare la qualità delle scene e della futura ricerca.

## Completata quando

Campione e domande sono accessibili, le risposte attese sono annotate e i criteri di valutazione sono concordati. Le informazioni mancanti hanno un responsabile e un prossimo passo.
