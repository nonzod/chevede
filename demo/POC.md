# Percorso minimo per mostrare CHEVEDE al cliente

**Stato al 2026-10-09:** il POC non è ancora utilizzabile end-to-end. La run 10
di prova (snapshot `ec93c31286caff22afb5ba2ac48c9dea0abd0c19fba118bb9a687b9213501cd2`)
è `complete`: i video 5, 7 e 9 sono indicizzati e le tre descrizioni sono JSON
validi. La revisione visiva è però negativa e la run **non è pubblicata**.
La precedente run 8 è `with_errors`. Nessuna delle due va presentata come
ricerca chat riuscita; le prove non certificano ancora i modelli sul profilo.

Questa checklist riguarda una demo circoscritta a clip rappresentative del
campione. Annotare prima i video selezionati, le domande e gli attesi in
[prompts/casi.md](prompts/casi.md); non occorre elaborare il film lungo per
mostrare il primo percorso completo.

**Perimetro verificabile della prima demo:** le prove tecniche sui video 5
(`gatto.mp4`), 7 (`cani.mp4`) e 9 (`piscina.mp4`) riguardano alcuni attesi
dei casi visivi 2 e 4; non dimostrano il recupero di quegli attesi.
Se la demo deve mostrare anche la ricerca nel parlato, includere
`boris2_anello_del_conte.webm` e verificare il caso 7 sulla frase ascoltata.
Scegliere prima i casi da mostrare e includere nella run tutti i loro video
attesi. Dichiarare gli altri casi **non eseguiti**; i test con fake e le
diagnostiche VLM isolate non valgono come esito della ricerca.

### Campione candidato: tre domande semplici, ancora da provare in chat

Fonte: rapporto `.work/trials/run-10/report.json`, CSV di revisione
`.work/trials/run-10/review.csv` e fotogrammi indicati nella tabella. Sono
artefatti locali non tracciati, quindi i percorsi vanno consultati nel
workspace e non sono disponibili su GitHub. Il confronto qui sotto è una
**preselezione visiva**, non una
revisione umana né un esito di ricerca. I percorsi dei file video e i titoli
provengono dal catalogo esportato nel rapporto; il minuto `0:00` deriva
dall'inizio delle scene, non dal testo generato dal VLM.

| Domanda da provare | Atteso di catalogo | Evidenza visiva candidata | Cosa escludere dalla descrizione attuale |
|---|---|---|---|
| «Dove si vede un gatto?» | `Gatto`, `gatto.mp4`, `/archives/gatto.mp4`, `0:00` | Video 5, scena 1819, fotogramma `.work/run-10/video-5/scenes/scene-00000.jpg`: gatto bianco e arancione su pavimento di legno | L'azione «sedere» non è necessaria alla domanda; non dedurre altre azioni dal fotogramma. |
| «In quale video si vedono due cani su un prato?» | `Flora e Frida`, `cani.mp4`, `/archives/cani.mp4`, `0:00` | Video 7, scena 1820, fotogramma `.work/run-10/video-7/scenes/scene-00000.jpg`: due cani su erba | «Cuccioli», «giocano» e «attaccare» non sono accertati dal singolo fotogramma. |
| «Dove si vede una piscina con corsie?» | `Tuffi`, `piscina.mp4`, `/archives/piscina.mp4`, `0:00` | Video 9, scena 1821, fotogramma `.work/run-10/video-9/scenes/scene-00000.jpg`: vasca e corsie visibili | Non usare conteggio delle persone, azione «immerso», «seggioloni» o trascrizione della scritta tagliata. |

Queste sono domande esplorative per una demo ristretta: **non sostituiscono**
i casi 2 e 4 di [valutazione](prompts/casi.md), che chiedono attività sportive
e animali che giocano. Il fotogramma del gatto non dimostra il gioco; quello
dei cani non basta a certificarlo. Il parlato dei video 7 e 9 richiede ascolto
e non sostiene le tre domande. Il caso 7 sul parlato richiede inoltre il video
di Boris, assente dalla run 10.

**Prima di mostrarle al cliente:** un revisore umano conferma i tre fatti
visivi sul video originale e registra accettazione o rifiuto per scena nel
CSV; si corregge la generazione in una **nuova run** se i fatti non supportati
restano indicizzati. Si completano i gate di licenza e profilo sotto indicati,
poi si pubblica soltanto una run idonea. Infine si eseguono le tre domande in
chat con un utente autorizzato, si confrontano titolo, file, percorso, minuto
ed evidenza con la tabella e si registrano attesi trovati, persi e falsi
positivi. Si ripete almeno una domanda con un utente senza accesso. Fino a
quel momento il campione documenta **evidenze candidate**, non una demo
superata.

## 1. Sbloccare l'analisi reale

- [ ] La run 10 ha ottenuto JSON visivi validi per le tre clip, ma la qualità
  non passa: confrontare manualmente ogni descrizione con video e fotogramma,
  respingendo identità, luoghi, azioni, conteggi o scritte non sostenuti.
  Ripetere in una nuova run se cambiano prompt, modello o parametri. Vedere
  la [diagnosi successiva](../docs/prove-reali-M04-diagnosi-prompt-conservativo-2026-10-09.md).
- [ ] Esaminare gli output audio e gli embedding della stessa run. Registrare
  errori e minuti sui video scelti nel rapporto della
  [prova reale](../docs/prove-reali-M04.md), senza attribuire un risultato
  positivo ai soli test con fake.
- [ ] Far decidere al committente la verifica delle licenze, inclusa
  l'accettazione delle condizioni del modello di diarizzazione; registrare
  revisione, checksum e decisione per ciascun modello. La
  [ricognizione delle licenze](../docs/prove-reali-M04-licenze-2026-10-08.md)
  non è un'approvazione.
- [ ] Misurare e registrare benchmark e VRAM dei modelli sul profilo in uso.
  Solo dopo licenza e benchmark approvati, il superutente può attivare le
  verifiche modello/profilo nell'admin. Non attivare i modelli per aggirare
  una prova fallita.

## 2. Completare e pubblicare una run

- [ ] Elaborare **tutti** i video selezionati nella stessa run fino al passo
  `indicizzato`, senza passi falliti. Controllare nell'admin lo stato
  `complete`, i segmenti e le scene; esportare il rapporto con
  `export_trial_report` prima della decisione di pubblicazione.
- [ ] Verificare nell'admin che gli archivi siano abilitati e che ogni gruppo
  di utenti della demo sia in `Archive.allowed_groups`. Il superutente vede
  tutti gli archivi abilitati; gli altri utenti vedono solo quelli dei loro
  gruppi. Provare anche un utente senza accesso all'archivio.
- [ ] Il superutente seleziona **una** run completa in **Run di analisi** e usa
  **Pubblica la run selezionata**. La pubblicazione richiede almeno un video
  e il passo `indicizzato` completo per ciascun video selezionato; una run di
  prova richiede anche tutti i modelli abilitati sul profilo. Registrare ID,
  hash dello snapshot e data della run pubblicata.

## 3. Prova di accettazione della demo

- [ ] Aprire `/` come utente autorizzato, creare una conversazione e porre
  domande dai [casi di valutazione](prompts/casi.md). Per ogni risposta
  verificare titolo, nome file, percorso e minuto **contro il catalogo**,
  oltre alla fonte e all'evidenza che giustifica il risultato. Registrare
  attesi trovati, attesi persi e falsi positivi.
- [ ] Ripetere una domanda come utente privo di permesso: i risultati
  dell'archivio escluso non devono apparire, neppure nella cronologia.
- [ ] Provare l'indisponibilità di vLLM: la chat deve segnalare la modalità
  ridotta e permettere la ricerca ibrida diretta. Annotare l'esito senza
  presentare questa prova come valutazione della qualità delle motivazioni.

## Taratura successiva alla prima demo

L'elaborazione dei nove video, la misura di capacità e latenza con ingestione
e chat simultanee, la taratura del ranking e delle soglie, il confronto
`coresident`, l'ascolto completo del campione audio e il riconoscimento del
canto restano verifiche successive. Le funzioni richieste dai casi che non
sono ancora implementate vanno dichiarate come tali durante la demo.
