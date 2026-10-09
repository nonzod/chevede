# Terza prova phased non pubblicata — 2026-10-09

## Configurazione e campione

- Commit del codice: `69c79974a63b07c19820e6e24b33f5762cc53174`.
- `PromptVersion` visivo 3, checksum `c1267db620eb710dd10a044f68731222a7b358af58ad2baf2f8c4f4253d40788`. La nuova istruzione richiede `people_count=null` quando compaiono solo parti del corpo, vieta di dedurre sguardi, movimento e intenzioni e chiede di omettere i dettagli incerti. Le versioni 1 e 2 restano immutate.
- Run 6, `trial=true`, non pubblicata, snapshot `38d416b93c2241035162e2fe90ec7684bd9ffec6ed4c56361bdc6d0b5916e808`, modelli e impostazioni di generazione come nella run 5. I modelli del profilo restano inattivi e non approvati.
- Tre clip brevi, video 5 (gatto), 7 (cani) e 9 (piscina), una scena ciascuno. Rapporto locale: `.work/trials/run-6/report.json`, escluso da Git perché contiene dati del campione.

## Esito

Il lotto 3 è terminato `with_errors` in 104,132 s. Preprocessing, audio ed embedding delle trascrizioni sono completi per tutti e tre i video. Tutte e tre le unità visive sono fallite con `invalid_structured_output`; nessuna scena ha una descrizione o un JSON validato, quindi non è possibile misurare se il prompt 3 riduca le attribuzioni non supportate. Il limite versionato resta `vllm_generation_max_tokens=1024`. La prova precedente con prompt 2 aveva invece prodotto un JSON valido per il video 5, ma con conteggio e sguardi non sostenuti dal fotogramma.

La GPU è stata campionata direttamente a intervalli di 500 ms durante il lotto: 189 campioni letti, memoria osservata da 1073 a 9574 MiB. La raccolta diretta nel file `gpu.csv` è terminata subito con codice 9; quel file è incompleto e **non** prova la serie temporale. Il picco riportato è una misura indicativa letta dallo stream del comando, non una validazione del profilo.

## Confronto con i fotogrammi

| Video | Osservazione nel fotogramma rappresentativo | Output della run 6 |
|---|---|---|
| 5 | Gattino su pavimento di legno; in primo piano si vedono solo parti del corpo, senza persona distinguibile. | JSON rifiutato; nessuna descrizione. |
| 7 | Due cani sull'erba, recinzione e parte superiore di una persona sul lato destro. Movimento e intenzioni non si stabiliscono da un solo fotogramma. | JSON rifiutato; nessuna descrizione. |
| 9 | Piscina coperta, corsie e più figure umane; alcuni dettagli sono piccoli o coperti dagli spruzzi. | JSON rifiutato; nessuna descrizione. |

## Diagnosi successiva sulla stessa configurazione

La run 6 non conserva il corpo delle risposte VLM rifiutate. Una richiesta
diagnostica separata, con lo stesso snapshot, prompt 3 e fotogramma del video 5,
ha restituito `finish_reason=length` e 1024/1024 token. Il JSON comincia con
campi plausibili, poi prosegue con centinaia di righe vuote dopo
`readable_text` e non arriva a `confidence` né alla parentesi finale. Il client
lo rifiuta correttamente. Questo riproduce il difetto di formato; non dimostra
che i tre corpi originali della run 6 fossero identici. La risposta diagnostica
conta inoltre una persona, mentre il fotogramma mostra solo parti del corpo.
Il corpo grezzo è conservato solo localmente in `.work/trials/run-6/raw-v5.json`.

Due varianti di prompt provate **fuori dalla pipeline**, senza creare versioni
o snapshot, hanno chiarito il limite del candidato:

| Variante | Video 5 | Video 7 | Video 9 |
|---|---|---|---|
| JSON compatto con tutte le chiavi | Valido, 100 token; conta una persona e aggiunge `guardare`, non verificabili nel fotogramma | Valido, 172 token; attribuisce `giocare` e `posizione di attenzione` da un solo fotogramma | Non valido: ripete `seggiolini di riva` nella lista fino a 1024 token, `finish_reason=length` |
| Aggiunta del divieto di ripetere elementi | Non provato | Non provato | Non valido: ripete `bambini` fino a 1024 token, `finish_reason=length` |

Le risposte grezze delle varianti sono in `.work/trials/run-6/raw-v*-prompt*.json`,
escluse da Git. Il problema non è solo la dimensione del limite: il modello
ignora vincoli del prompt e produce affermazioni non sostenute. Aumentare
`vllm_generation_max_tokens` senza una nuova versione di configurazione
potrebbe prolungare le ripetizioni e non correggerebbe la qualità. Nessuna
variante è stata promossa a `PromptVersion`, perché non supera le tre scene
campione; nessuna nuova run è stata creata o pubblicata. vLLM è stato fermato
dopo ogni diagnosi; i modelli restano inattivi e non approvati.

**Prossima decisione:** confrontare un altro VLM registrato in una run separata
o introdurre un vincolo strutturale alle liste con parametro versionato e
validazione del risultato. Il criterio minimo prima dell'estensione del lotto
è JSON valido per tutte e tre le scene e assenza di persone, azioni o altri
dettagli non verificabili nei fotogrammi. Restano aperti gli altri clip, i
video lunghi e la revisione amministrativa delle licenze.
