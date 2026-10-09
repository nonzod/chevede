# Percorso minimo per mostrare CHEVEDE al cliente

**Stato al 2026-10-09:** il POC non è ancora utilizzabile end-to-end. La run 10
di prova (snapshot `ec93c31286caff22afb5ba2ac48c9dea0abd0c19fba118bb9a687b9213501cd2`)
è `complete`: i video 5, 7 e 9 sono indicizzati e le tre descrizioni sono JSON
validi. La revisione visiva è però negativa e la run **non è pubblicata**.
La precedente run 8 è `with_errors`. Nessuna delle due va presentata come
ricerca chat riuscita; le prove non certificano ancora i modelli sul profilo.
Anche la [prova isolata del prompt minimale](../docs/prove-reali-M04-diagnosi-prompt-minimale-2026-10-09.md)
fallisce sul campione: attribuisce azioni, legge male una scritta e assegna
certezza alta a una scena incerta. È una diagnostica, non una nuova run; il
gate visivo per le tre query resta aperto.

**Distanza dalla demo usabile:** la pipeline ha già prodotto una run completa
su tre clip; manca la prova del percorso *ricerca → risposta* su una run
pubblicata. Per la demo visiva servono, nell'ordine: (1) tre descrizioni visive
fedeli ai video, (2) ascolto dei segmenti audio inclusi e decisione sul loro
uso, (3) revisione amministrativa delle licenze dopo la conferma dell'uso
locale, (4) misura del
picco GPU di un lotto rappresentativo e approvazione dei quattro modelli sul
profilo, (5) nuova run completa, pubblicazione e prova delle tre query con
permessi. Non c'è ancora una stima affidabile in giorni: il numero di cicli
necessari dipende soprattutto dall'esito della nuova prova VLM. Il primo POC
può avere copertura limitata e risposte poco raffinate, purché i fatti mostrati
siano veri, i risultati siano rintracciabili nel catalogo e i permessi tengano.

**Percorso alternativo minimo:** mostrare una ricerca nel parlato con il
[caso 7](prompts/casi.md#caso-7--parlato), la frase «Tu la firmi senza date»
nel video `boris2_anello_del_conte.webm` intorno a 1:02–1:04, già confermata
all'ascolto dal committente. Il video non era nella run 10: va elaborato e
indicizzato in una nuova run, con trascrizione e minuto verificati nel DB e
risultato effettivo controllato in chat. L'ASR campionato ha trascritto
«data» al singolare: provare la domanda reale, non attribuire in anticipo un
recupero corretto. La run deve comunque essere completa, priva di passi
falliti e pubblicabile; gli eventuali dati visivi che essa indicizza vanno
revisionati prima di pubblicarla. Se la pipeline non permette di evitare
descrizioni visive inattendibili, occorre implementare e testare un percorso
parlato che non le indicizzi. Il caso parlato offre una demo più stretta delle
tre query visive, da dichiarare al cliente.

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
- [ ] Il committente ha confermato il 2026-10-09 l'uso locale, per la demo,
  dei video campione e dei modelli registrati, incluso pyannote. Registrare
  nell'admin revisione della licenza, revisione del modello, checksum e
  decisione per ciascuno dei quattro modelli. La
  [ricognizione delle licenze](../docs/prove-reali-M04-licenze-2026-10-08.md)
  e la conferma d'uso non attestano compatibilità tecnica, qualità o benchmark.
- [ ] Campionare il picco GPU durante un lotto rappresentativo e verificare
  che il cambio di fase liberi abbastanza memoria. I delta VRAM dei quattro
  modelli sono già registrati, ma il controllo prima del VLM non misura il
  picco del lotto. Registrare esito qualitativo e benchmark per ciascun
  modello sul profilo in uso. Solo dopo licenza e benchmark approvati, il
  superutente può attivare le verifiche modello/profilo nell'admin. Non
  attivare i modelli per aggirare una prova fallita.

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
- [ ] Eseguire `preflight_chat_smoke` nel container `web` con
  `--authorized-user`, `--denied-user` e `--video-id` ripetuto per ogni video
  della demo, usando due utenti attivi già creati. Il comando deve trovare
  una sola run completa pubblicata, gli embedding previsti e accesso ai soli
  video selezionati. Il suo esito non sostituisce le domande nella UI.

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
La stabilità e il picco del lotto **scelto per la demo** restano invece nel
gate del profilo sopra indicato; non servono ora benchmark di capacità
sull'intero archivio o precisione sui casi fuori campione.
