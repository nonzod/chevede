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
