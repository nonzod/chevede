# M04 — Adattatori e integrazione funzionale

**Obiettivo:** implementare contratti e integrazione dei runtime, indipendentemente dalla capacità dell'hardware disponibile.
**Dipende da:** M02. Il campione preparato da M03 servirà alle prove reali.
**Riferimenti PDF:** Adattatori; Candidati da confrontare; Pipeline; Rischi e misure PoC (pp. 9–14, 20–21).

## Attività

**Prova `phased` del prompt 4, 2026-10-09:** la run 9 ha usato un'immagine
`worker-gpu` obsoleta (`confidence` anziché `certainty_level`), quindi non
valida il nuovo contratto. Ricostruita l'immagine e verificato lo schema nel
container, la run 10 ha completato 3/3 scene e l'indicizzazione dei video
5/7/9 in 85,548 s. La qualità non è accettata: restano inferenze su età e
azioni, conteggio delle persone e testo leggibile inesatti, con certezza `alta`.
Nessuna run pubblicata né modello abilitato.
[Evidenze](../docs/prove-reali-M04-phased-2026-10-09-prompt-4.md).

**Audit dei gate 2026-10-09:** la verifica del registro conferma le quattro
misure VRAM dei modelli 1/2/4/6 sul profilo 1, ma nessun benchmark superato,
nessuna licenza revisionata nell'admin e nessun modello abilitato. La run 10
è completa ma non pubblicata. Il controllo VRAM del lotto conferma solo il
superamento della soglia prima della fase VLM, non il picco o la stabilità del
profilo. I dettagli sono nelle verifiche di
[VRAM e profilo](../docs/prove-reali-M04-esiti-2026-10-08.md#stato-del-gate-sul-profilo-1--2026-10-09),
[licenze](../docs/prove-reali-M04-licenze-2026-10-08.md) e
[audio](../docs/prove-reali-M04-audio-2026-10-09.md).
Per il POC circoscritto restano la selezione di scene e query sostenute dalle
evidenze, ascolto dell'audio incluso, decisione amministrativa sulle licenze,
misura e approvazione del profilo, run idonea pubblicata e smoke test della
chat con permessi. Tuning visivo generale, ranking, canto e copertura dei
video fuori campione possono seguire la demo; i difetti visivi nelle scene
scelte non sono rinviabili.

**Diagnostica VLM 2026-10-09:** il campo float `confidence` dello schema
visivo blocca la generazione dopo `readable_text`; anche senza limiti numerici
la risposta esaurisce 1024 token in spazi. Il livello di certezza è ora una
categoria obbligatoria (`bassa`/`media`/`alta`), conforme al contratto tecnico.
Su tre fotogrammi della run 8 la richiesta isolata termina con 3/3 JSON validi
in 123–241 token. Restano attribuzioni visive non supportate e manca una
run versionata accettata sul piano qualitativo; nessun modello è stato
abilitato o pubblicato.
[Evidenze](../docs/prove-reali-M04-phased-2026-10-09-array-limit.md#diagnostica-del-campo-di-certezza).

**Diagnostica client 2026-10-09:** le risposte VLM con `finish_reason=length`
sono ora classificate come `truncated_structured_output`; altri motivi di
terminazione diversi da `stop` sono `unexpected_completion`. Il client non
salva il corpo grezzo. I 17 test mirati del client, Ruff e mypy passano.
Questa modifica permette di distinguere il troncamento dagli errori di
schema nel prossimo lotto, ma non cambia le 0/3 descrizioni valide della run 8
né certifica la qualità del modello.

**Quarta prova `phased` 2026-10-09:** limite versionato alle liste visive
(`vllm_visual_array_max_items=8`) nella run 8 non pubblicata. Tre scene su tre
ancora rifiutate come `invalid_structured_output`; audio ed embedding delle
trascrizioni completi. La causa precisa del rifiuto e la qualità visiva restano
da verificare. [Evidenze](../docs/prove-reali-M04-phased-2026-10-09-array-limit.md).

**Terza prova `phased` 2026-10-09:** `PromptVersion` 3 vieta conteggi di persone basati su parti del corpo e inferenze su sguardi, movimento o intenzioni; run 6 e snapshot separati, non pubblicati. Su tre clip rappresentative, preprocessing, audio ed embedding sono riusciti, ma 3/3 descrizioni visive sono state rifiutate come `invalid_structured_output`. La qualità del nuovo prompt non è ancora valutabile. [Evidenze e fotogrammi](../docs/prove-reali-M04-phased-2026-10-09-prompt-3.md).

**Seconda prova `phased` 2026-10-09:** nuovo prompt visivo 2 e snapshot della
run 5 non pubblicata. Sul video 5 (4,139 s) il lotto isolato ha completato
una scena con JSON strict valido e indicizzazione; picco GPU 9169 MiB.
La [revisione del fotogramma](../docs/prove-reali-M04-phased-2026-10-09.md)
trova ancora una persona e sguardi non verificabili. Il modello non supera la
verifica qualitativa; abilitazione, benchmark e pubblicazione restano sospesi.

**Prima prova `phased` 2026-10-08:** run 4 non pubblicata, lotto 1 sui sette
clip brevi completato `with_errors`: audio ed embedding trascrizioni riusciti,
2 descrizioni visive su 14 scene, 7 unità rifiutate per JSON incompleto.
Campionati durata e picco VRAM; il modello visivo richiede un nuovo esperimento
con prompt e impostazioni versionati. [Esiti e ripresa](../docs/prove-reali-M04-phased-2026-10-08.md).

**Preparazione prova `phased` 2026-10-08:** risolto il ciclo fra benchmark
e attivazione: una run `trial` non pubblicata può usare modelli con VRAM
misurata ma ancora inattivi, e `run_phased_trial` esegue il lotto con una sola
GPU visibile. La pubblicazione della run di prova richiede poi l'abilitazione
dei modelli. [Decisione](../docs/decisions/2026-10-08-prova-phased-senza-attivazione.md)
e [procedura](../docs/prove-reali-M04.md). Le licenze dichiarate sulle
[revisioni importate](../docs/prove-reali-M04-licenze-2026-10-08.md) coincidono
con il registro; revisione amministrativa e prova del lotto restano aperte.

**Misura VLM 2026-10-08:** prova reale isolata del record 6 sul profilo 1:
178 campioni GPU a 500 ms, baseline 949 MiB, picco 8835 MiB, delta 7886 MiB;
richiesta JSON valida in 3,52 s con 1024 token. Il delta è nel DB, mentre
`benchmark_passed` ed `enabled` restano falsi. [Evidenze e limiti](../docs/prove-reali-M04-esiti-2026-10-08.md#misura-campionata-del-vlm-6).
Restano revisione qualitativa del campione, licenze e prova del lotto completo.

**Ulteriore avanzamento 2026-10-08, VLM:** il record 6 con parametri tarati
per la GPU 0 ha avviato vLLM e prodotto una descrizione visiva conforme allo
schema JSON. La [prova](../docs/prove-reali-M04-esiti-2026-10-08.md) registra
anche due errori qualitativi; revisione completa e benchmark restano aperti.

**Ulteriore avanzamento 2026-10-08:** i quattro
[modelli confermati](../docs/prove-reali-M04-candidati.md) sono stati importati
con revisione e checksum. ASR con VAD, diarizzazione anonima ed embedding sono
stati eseguiti su un estratto reale; [misure ed esiti](../docs/prove-reali-M04-esiti-2026-10-08.md).
Il primo avvio VLM si è fermato per il parametro di memoria predefinito;
servono un nuovo record parametrizzato e la verifica del JSON visivo. Nessuna
run pubblicata e nessuna attivazione anticipata.

**2026-10-08:** preparata la [procedura riproducibile](../docs/prove-reali-M04.md)
per le prove su modelli del registro e profili configurabili. Comandi separati
esportano evidenze JSON e permettono la prima prova `coresident` non pubblicata
prima della validazione, con GPU riservata. 221 test con fake passati; nessuna
prova reale eseguita. Stato locale: GPU visibile, zero modelli registrati e
`models/` vuota. Preparata anche una [rosa di candidati](../docs/prove-reali-M04-candidati.md).
Vedi [decisione](../docs/decisions/2026-10-08-prove-reali-m04.md).

**Stato corrente 2026-10-01:** adattatori collegati a `run_batch`, argomenti
vLLM dal registro e controllo tramite proxy ristretto. Test della sequenza
locale/vLLM, pulizia dopo errori e memoria insufficiente; suite 167 test passati.
Le note successive documentano gli incrementi precedenti. Istruzioni per la
[prova reale](../docs/decisions/2026-10-01-esecuzione-lotti-e-proxy.md);
nessun modello o profilo reale certificato in questo incremento.

**2026-10-01:** controllore dei runtime locali implementato, con misura VRAM,
scaricamento/cache, rimappatura CUDA e stop solo tra unità. Factory collegata
ai modelli della run e alle misure del profilo. Proxy vLLM e integrazione con
`run_batch` ancora pendenti; nessuna nuova prova hardware dichiarata.

- [x] Collegare gli adattatori minimi: faster-whisper con VAD, pyannote con voci anonime, embedding e client vLLM con JSON validato da Pydantic.
  - [x] Client HTTP vLLM per testo e JPEG, schema Pydantic e validazione strict, classificazione degli errori, modello/prompt/parametri dalla run.
  - [x] Adattatori ASR/VAD, diarizzazione anonima ed embedding, loader offline dal registro, controlli di dimensione e test con fake.
- [x] Collegare gli adattatori al controllore e generare gli argomenti di avvio vLLM dal registro.
- [x] Verificare con fake contratti, output validati, errori e sequenza delle fasi, inclusi unload, cache CUDA e controllo VRAM; usare il proxy ristretto per il controllo vLLM.
- [ ] Verificare segmenti, turni anonimi e descrizioni visive senza attribuire identità o luoghi non verificati.
  - [x] Esportare facoltativamente segmenti, voci anonime e descrizioni delle scene nel rapporto JSON, per consentire la revisione qualitativa della run.
  - [x] Controllare integrità e anonimato dei 25 segmenti della run 4; ascolto dei video 7/8/9 ancora necessario per la qualità. [Esito](../docs/prove-reali-M04-audio-2026-10-09.md).
- [x] Preparare prove reali riproducibili per modelli selezionati dal registro e profili configurabili, partendo dalla macchina disponibile. Procedura e raccolta evidenze verificate con fake; esecuzione reale pendente.
- [ ] Raccogliere, quando si eseguono prove reali, tempi, VRAM e qualità come dati del profilo; registrare incompatibilità o memoria insufficiente senza ridurre il supporto previsto per altri hardware.
- [x] Registrare sul profilo 1 i delta VRAM osservati per ASR, diarizzazione ed embedding, mantenendo le verifiche non abilitate e il benchmark non superato; qualità e picchi rappresentativi ancora da valutare.
- [x] Campionare il picco VRAM del VLM 6 su una richiesta reale e registrare il delta sul profilo 1 senza abilitarlo; la prova del lotto resta aperta.
- [x] Preparare un percorso di prova `phased` per modelli misurati ma inattivi, con esecuzione isolata e pubblicazione bloccata fino all'attivazione; test con fake, lotto reale da eseguire.
  - [x] Eseguire il primo lotto breve non pubblicato e conservare rapporto e campionamento GPU; esito con errori visivi documentato.
  - [x] Riprovare il VLM con nuovo prompt e snapshot immutabile sul video breve; JSON valido, ma attribuzioni visive non supportate.
  - [x] Eseguire la run 10 su tre clip con immagine GPU aggiornata: JSON `certainty_level` 3/3, indicizzazione completa, revisione visiva negativa documentata.
  - [x] Provare il prompt conservativo sui tre fotogrammi della run 10: JSON valido 3/3, ma persistono inferenze non supportate e certezza `alta`; prova diagnostica non promossa. [Esito](../docs/prove-reali-M04-diagnosi-prompt-conservativo-2026-10-09.md).
  - [x] Riprovare i tre fotogrammi con prompt minimale e poi neutro: JSON valido 3/3 in entrambi, ma restano azioni inferite, testo inesatto e certezza eccessiva. Gate visivo ancora aperto. [Esito](../docs/prove-reali-M04-diagnosi-prompt-minimale-2026-10-09.md).
  - [x] Implementare il percorso POC `speech` con snapshot versionato, preprocessing e lotto senza fase visiva, ricerca che esclude evidenze visive e preflight dedicato. Due run Boris complete; la run 11 è pubblicata. Full-text e primo vicino vettoriale trovano il blocco a 1:03. [Esito](../docs/prove-reali-M04-parlato-2026-10-09.md).
  - [x] Campionare il lotto Boris della run 12: 285 campioni a 500 ms, picco 6564 MiB su 12282 MiB; cambio fase senza errore. Benchmark del percorso parlato approvato il 2026-10-12.
  - [x] Dopo conferma di Nicola Tomassoni su audio, condizioni pyannote e benchmark, abilitare i modelli 1/2/4 sul profilo 1 e pubblicare la run 11. Preflight passato; domanda reale del caso 7 in chat ridotta: Boris primo risultato a 01:03, metadati dal catalogo, permessi e cronologia negata verificati. Il modello 6 e la run 10 restano fuori dalla demo.
  - [x] Estendere la prova parlato alle clip brevi con la run 13 non pubblicata: otto video indicizzati senza errori, 41 blocchi con embedding, nessun dato visivo. Preflight esplicito della run e permessi superati, comprese le clip senza parlato. [Evidenze e clip da ascoltare](../docs/prove-reali-M04-parlato-clip-2026-10-13.md).
- [x] Evitare falsi positivi visivi nella POC parlato: in modalità ridotta le richieste esplicite di scene cercano solo evidenze visive; la run `speech` risponde senza risultati e la UI spiega che le scene non sono indicizzate. Test mirati e verifica sulla run pubblicata 11 superati il 2026-10-13.
  - [ ] Correggere e verificare la qualità visiva, poi completare la revisione degli altri clip e dei video lunghi.
- [x] Provare un primo backup/ripristino di database e fotogrammi; registrare le decisioni in `docs/decisions/`. [Prova isolata del 2026-10-08](../docs/decisions/2026-10-08-prova-backup-ripristino.md): 1.794 fotogrammi e conteggi DB verificati.

## Domande da fare qui

**Aggiornamento successivo 2026-09-30:** dipendenze autorizzate dal committente
e fissate nel lock. Web con embedding CPU, extra GPU separato. Loader e
adattatori verificati con fake; import reale CPU riuscito. Suite complessiva
107 test, `ruff`/formattazione/`mypy` superati. Colonne embedding 1024 e modello
amministrabile, BGE-M3 scelto come base da misurare, non ancora attivato.
Restano ciclo GPU/unload/cache/VRAM, proxy/argomenti vLLM e backup/ripristino.
Vedi [decisione aggiornata](../docs/decisions/2026-09-30-ricerca-chat-runtime.md).

**Avanzamento 2026-09-30:** `chevede/adapters/vllm.py` e
`chevede/core/vllm_client.py` implementano il primo client senza nuove
dipendenze. Il limite token e la temperatura sono versionati; il timeout
viene riletto a ogni richiesta. Test con trasporto finto coprono JSON
invalido, schema errato, troncamento, HTTP e timeout, immagini e snapshot.
Suite complessiva: 67 test passati su PostgreSQL; `ruff`, formattazione e
`mypy` passano. Nessuna inferenza reale né benchmark dichiarati superati.
Server vLLM/proxy, ciclo GPU, altri runtime e backup/ripristino restano
pendenti. Prossimo passo: adattatore faster-whisper con VAD e caricamento
offline, quindi diarizzazione ed embedding; le dipendenze nuove vanno
sottoposte al committente prima dell'installazione.

Quali modelli configuriamo per le prime prove? Confermiamo modello e dimensione degli embedding prima delle colonne definitive? La scelta vale per la configurazione iniziale e conserva il percorso di migrazione previsto. Runtime aggiuntivi richiedono approvazione delle dipendenze.

## Completata quando

Gli adattatori sono implementati e i test con fake verificano contratti, validazione e gestione degli errori. Le prove reali hanno istruzioni riproducibili e uno stato esplicito, anche se ancora da eseguire. Benchmark e disponibilità di una GPU adeguata non bloccano M05; l'attivazione dei singoli modelli e di `coresident` resta subordinata alle verifiche del relativo profilo.
