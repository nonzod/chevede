# Quarta prova phased non pubblicata — 2026-10-09

La run 8 (`trial=true`, non pubblicata) ha ripetuto sui video 5, 7 e 9 la
prova del prompt visivo 3 con gli stessi quattro modelli della run 6. Il nuovo
snapshot `b26456ea4ab271cea7899005012fab30f60522174b695511b30696313492b56a`
include `vllm_visual_array_max_items=8` (versione 1): il client inserisce
`maxItems` nello schema JSON delle liste visive e rifiuta liste più lunghe.
Il modello visivo 6 resta inattivo, senza benchmark approvato.

Il lotto 4 è terminato `with_errors` in 134,526 s. Preprocessing, audio ed
embedding delle trascrizioni sono completi sui tre video. Tutte e tre le scene
visive sono fallite con `invalid_structured_output` (video 5: 79,557 s;
7: 9,739 s; 9: 9,110 s). Descrizioni valide: **0/3**; nessuna indicizzazione
visiva. Il limite sulle liste non ha risolto il problema. La run non conserva
il corpo grezzo delle risposte fallite, quindi questa prova non distingue tra
troncamento, violazione dello schema e contenuto semanticamente scorretto.

Una diagnostica separata dei corpi grezzi è stata interrotta per chiudere la
sessione; vLLM è stato fermato tramite il proxy. Serve una nuova diagnostica
breve che registri `finish_reason`, uso token e un estratto della risposta,
seguita da confronto manuale con i tre fotogrammi. Non abilitare il modello,
pubblicare la run o dichiarare valida la qualità visiva su questo esito.

La run 7 è una bozza non eseguita: fu creata con l'immagine web precedente al
nuovo parametro e non contiene il limite nello snapshot. Non usarla per la
prova. I worker ordinari sono stati fermati per l'esecuzione isolata.

## Diagnostica isolata successiva

Sulle scene già estratte della run 8 (video 5, 7 e 9), una richiesta per
fotogramma con lo stesso snapshot e prompt 3 ha terminato in tutti i casi con
`finish_reason=length` e 1024 token generati su 1024 disponibili. Ogni risposta
ha lasciato il JSON incompleto dopo una lunga sequenza di spazi o righe vuote;
descrizioni valide **0/3**. Il campione mostra inoltre conteggi di persone,
azioni o scritte che non sono supportati con sicurezza dai fotogrammi. I corpi
grezzi restano solo in `.work/trials/run-8/`, esclusa da Git; il processo vLLM
è stato fermato dopo la prova. Questo riproduce il troncamento su tre richieste
separate, senza dimostrare che i corpi originali del lotto fossero identici.

Il client ora distingue `finish_reason=length` con
`truncated_structured_output` e le altre terminazioni non `stop` con
`unexpected_completion`; JSON e schema invalidi restano
`invalid_structured_output`. L'immagine web usata nella diagnostica precede
questa modifica e riporta ancora il vecchio codice. Verifiche del codice:
17 test mirati passati, Ruff check/format e mypy superati. La distinzione
diagnostica richiede una nuova immagine e una nuova run per essere osservata
nella pipeline; non migliora la qualità né autorizza la pubblicazione.

## Diagnostica del campo di certezza

Una prova isolata, senza scritture nel DB, ha riutilizzato il modello, il
prompt e i fotogrammi della run 8. Sul video 5, lo schema senza il campo
numerico `confidence` termina con JSON valido in 114 token; lo stesso schema
con un float `confidence` non vincolato si interrompe di nuovo dopo
`readable_text`, seguito da spazi fino a 1024 token. Questo isola il problema
nel campo float dello schema usato con il runtime attuale.

Sostituendo il float con il campo categoriale obbligatorio `certainty_level`
(`bassa`/`media`/`alta`) e aggiornando la sola istruzione relativa alla
certezza nella richiesta diagnostica, le tre scene terminano con
`finish_reason=stop` e JSON validi: video 5 in 123 token, video 7 in 172,
video 9 in 241. I risultati restano in `.work/trials/run-8/certainty-v*.json`,
fuori da Git. Il codice usa ora lo schema categoriale, come annotato nella
[decisione](decisions/2026-10-09-livello-certezza-visiva.md).

La revisione dei tre fotogrammi mostra ancora errori qualitativi: sul video 5
una porzione di corpo viene contata come persona (`people_count=1`); sul video
7 i cani sono descritti come cuccioli e gli occhiali della persona non sono
verificabili con sicurezza; sul video 9 il conteggio di dieci persone e
l'azione di entrare in acqua non sono sicuri dal singolo fotogramma. La
categoria `alta` prodotta in tutti e tre i casi non è una probabilità
calibrata. Non abilitare il modello né pubblicare una run in base a questa
diagnostica. La prossima verifica è una nuova versione del prompt, un nuovo
snapshot e una breve run indicizzata con revisione umana.
