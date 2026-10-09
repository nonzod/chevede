# Percorso minimo per mostrare CHEVEDE al cliente

**Stato al 2026-10-09:** il POC non è ancora utilizzabile end-to-end. La run 8
di prova è `with_errors`: tre scene su tre non hanno una descrizione visiva
valida. Non esiste una run completa e pubblicata da interrogare nella chat.
Le prove precedenti non certificano i modelli sul profilo hardware.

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

## 1. Sbloccare l'analisi reale

- [ ] Ottenere output JSON visivi validi nella pipeline per le clip scelte;
  confrontare manualmente ogni descrizione con il fotogramma e respingere
  identità, luoghi o azioni non sostenuti dall'immagine. Ripetere in una nuova
  run se cambiano prompt, modello o parametri. La diagnostica della
  [run 8](../docs/prove-reali-M04-phased-2026-10-09-array-limit.md) è il punto
  di partenza.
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
