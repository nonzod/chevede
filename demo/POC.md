# Percorso minimo per mostrare CHEVEDE al cliente

**Stato al 2026-10-12:** il POC sul [parlato Boris](../docs/prove-reali-M04-parlato-2026-10-09.md)
è utilizzabile in modalità ridotta. La run 11 è pubblicata: la domanda del
caso 7 restituisce il video corretto a 01:03, con titolo, file e percorso del
catalogo. `demo_denied` non vede risultati né la conversazione di
`demo_reader`. La run 12 è una prova tecnica completa non pubblicata.
La chat non usa ancora planner o motivazioni vLLM e propone anche altri
intervalli meno pertinenti dello stesso video.

La demo **visiva** resta aperta. La run 10 è completa ma non pubblicata:
le descrizioni JSON non hanno superato la revisione. Anche il
[prompt minimale](../docs/prove-reali-M04-diagnosi-prompt-minimale-2026-10-09.md)
attribuisce azioni e scritte non sostenute; non usare la run 10 nella chat.

**Percorso POC sul parlato:** il [caso 7](prompts/casi.md#caso-7--parlato)
usa la frase «Tu la firmi senza date» nel video
`boris2_anello_del_conte.webm`. La run 11 fissa `analysis_sources=speech`
nello snapshot, con soli modelli ASR, diarizzazione ed embedding. L'ASR
scrive «data» al singolare; Nicola Tomassoni ha ascoltato la clip e accettato
questa trascrizione per la demo. La risposta reale in modalità ridotta mostra
il segmento 63.080–70.880 s. Vedere la
[decisione](../docs/decisions/2026-10-09-percorso-poc-parlato.md) e il
[rapporto](../docs/prove-reali-M04-parlato-2026-10-09.md).

**Estensione visiva:** servono descrizioni fedeli ai tre video, revisione dei
fotogrammi e dell'audio, prova GPU del VLM, approvazione del modello 6, una
nuova run completa e prova delle tre query con permessi. Il numero di cicli
necessari dipende dall'esito delle nuove prove VLM.

Per mostrare invece le tre query visive, un'alternativa ai tentativi di prompt
è implementare descrizioni curate e **realmente salvate, versionate e
indicizzate** nella nuova run, con embedding ricalcolati e revisione di ogni
scena mostrata. Una `Correction` registrata nell'admin da sola non aggiorna
la ricerca o le risposte della chat: non va presentata come correzione dei
risultati. Anche questo percorso richiede la prova end-to-end sotto indicata.

Questa checklist riguarda una demo circoscritta a clip rappresentative del
campione. Annotare prima i video selezionati, le domande e gli attesi in
[prompts/casi.md](prompts/casi.md); non occorre elaborare il film lungo per
mostrare il primo percorso completo.

**Perimetro verificabile della prima demo:** le prove tecniche sui video 5
(`gatto.mp4`), 7 (`cani.mp4`) e 9 (`piscina.mp4`) riguardano alcuni attesi
dei casi visivi 2 e 4; non dimostrano il recupero di quegli attesi.
Se si sceglie il percorso parlato, includere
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
  le diagnosi del [prompt conservativo](../docs/prove-reali-M04-diagnosi-prompt-conservativo-2026-10-09.md)
  e del [prompt minimale](../docs/prove-reali-M04-diagnosi-prompt-minimale-2026-10-09.md).
- [ ] Se si scelgono i tre video visivi, ascoltare i tre segmenti audio dei
  video 7 e 9 inclusi nella run 10;
  confrontare parole, tempi e voci con il video originale. Il video 5 non ha
  segmenti. Per il percorso parlato, confrontare la nuova trascrizione del
  video Boris con la frase ascoltata. Controllare che gli embedding delle
  scene e degli eventuali blocchi parlato della nuova run siano presenti.
  Registrare errori e minuti
  sui video scelti nel rapporto della
  [prova reale](../docs/prove-reali-M04.md), senza attribuire un risultato
  positivo ai soli test con fake.
  La [run 11 sul parlato](../docs/prove-reali-M04-parlato-2026-10-09.md) ha
  segmenti, blocchi e embedding verificati; Nicola Tomassoni ha ascoltato la
  clip e accettato trascrizione e voce il 2026-10-12. L'ascolto dei video
  visivi resta aperto.
- [ ] Il committente ha confermato il 2026-10-09 l'uso locale, per la demo,
  dei video campione e dei modelli registrati, incluso pyannote. Registrare
  nell'admin revisione della licenza, revisione del modello, checksum e
  decisione per ciascuno dei quattro modelli. La
  [ricognizione delle licenze](../docs/prove-reali-M04-licenze-2026-10-08.md)
  e la conferma d'uso non attestano compatibilità tecnica, qualità o benchmark.
  I record 1/2/4 sono stati approvati e abilitati il 2026-10-12 per il POC
  parlato; il record visivo 6 resta disabilitato.
- [ ] Campionare il picco GPU durante un lotto rappresentativo e verificare
  che il cambio di fase liberi abbastanza memoria. I delta VRAM dei quattro
  modelli sono già registrati, ma il controllo prima del VLM non misura il
  picco del lotto. Registrare esito qualitativo e benchmark per ciascun
  modello sul profilo in uso. Solo dopo licenza e benchmark approvati, il
  superutente può attivare le verifiche modello/profilo nell'admin. Non
  attivare i modelli per aggirare una prova fallita.
  Il lotto Boris della run 12 è stato campionato a 500 ms: picco 6564 MiB
  su 12282 MiB. Il benchmark/qualità per i modelli 1/2/4 è stato approvato
  il 2026-10-12; il VLM 6 resta fuori dal percorso parlato.

## 2. Completare e pubblicare una run

- [x] Elaborare **tutti** i video selezionati nella stessa run fino al passo
  `indicizzato`, senza passi falliti. Controllare nell'admin lo stato
  `complete`, i segmenti e le scene; esportare il rapporto con
  `export_trial_report` prima della decisione di pubblicazione.
  Run 11: Boris è l'unico video selezionato, `complete`, rapporto esportato;
  nessun passo fallito.
- [x] Verificare nell'admin che gli archivi siano abilitati e che ogni gruppo
  di utenti della demo sia in `Archive.allowed_groups`. Il superutente vede
  tutti gli archivi abilitati; gli altri utenti vedono solo quelli dei loro
  gruppi. Provare anche un utente senza accesso all'archivio.
  Verificato nel DB: archivio demo abilitato, `demo_reader` vede i video,
  `demo_denied` nessuno. La prova UI è nel punto 3.
- [x] Pubblicare **una** run completa tramite il servizio di pubblicazione.
  La pubblicazione richiede almeno un video
  e il passo `indicizzato` completo per ciascun video selezionato; una run di
  prova richiede anche tutti i modelli abilitati sul profilo. Registrare ID,
  hash dello snapshot e data della run pubblicata.
  Run 11 pubblicata il 2026-10-12 alle 16:00:16 UTC, snapshot
  `ed8f3e709013a95ef4439612e11f287453c663f6ea5114c66d58844af7722df9`.
- [x] Eseguire `preflight_chat_smoke` nel container `web` con
  `--authorized-user`, `--denied-user` e `--video-id` ripetuto per ogni video
  della demo, usando due utenti attivi già creati. Il comando deve trovare
  una sola run completa pubblicata, gli embedding previsti e accesso ai soli
  video selezionati. Il suo esito non sostituisce le domande nella UI.
  Passato con `demo_reader`, `demo_denied` e video 1.

## 3. Prova di accettazione della demo

- [x] Aprire `/` come utente autorizzato, creare una conversazione e porre
  la domanda del [caso 7](prompts/casi.md#caso-7--parlato). Per la risposta
  verificare titolo, nome file, percorso e minuto **contro il catalogo**,
  oltre alla fonte e all'evidenza che giustifica il risultato. Registrare
  attesi trovati, attesi persi e falsi positivi.
  Boris è il primo risultato a 01:03; titolo, file e percorso coincidono con
  il catalogo, fonte `parlato` e segmento 48. Nove altri intervalli dello
  stesso video sono meno pertinenti: tarare il ranking dopo il POC.
- [x] Ripetere una domanda come utente privo di permesso: i risultati
  dell'archivio escluso non devono apparire, neppure nella cronologia.
  `demo_denied` ottiene zero risultati e HTTP 404 sulla conversazione del
  lettore autorizzato.
- [x] Provare l'indisponibilità di vLLM: la chat deve segnalare la modalità
  ridotta e permettere la ricerca ibrida diretta. Annotare l'esito senza
  presentare questa prova come valutazione della qualità delle motivazioni.
  La run parlata non include planner/reasoner: la UI segnala `modalità ridotta`
  e la ricerca ibrida diretta ha trovato il caso 7.

## Taratura successiva alla prima demo

L'elaborazione dei nove video, la misura di capacità e latenza con ingestione
e chat simultanee, la taratura del ranking e delle soglie, il confronto
`coresident`, l'ascolto completo del campione audio e il riconoscimento del
canto restano verifiche successive. Le funzioni richieste dai casi che non
sono ancora implementate vanno dichiarate come tali durante la demo.
La stabilità e il picco del lotto **scelto per la demo** sono nel rapporto
Boris; non servono ora benchmark di capacità
sull'intero archivio o precisione sui casi fuori campione.
