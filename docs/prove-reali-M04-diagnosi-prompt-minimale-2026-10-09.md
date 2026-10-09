# Diagnosi del prompt visivo minimale — 2026-10-09

## Metodo

Tre richieste isolate sui fotogrammi rappresentativi delle scene 1819, 1820 e
1821 della run 10, rispettivamente video 5, 7 e 9. Stesso modello e schema
`VisualDescription` della run, senza creare una nuova configurazione o salvare
descrizioni nel database. Script e risposte grezze in
`.work/trials/run-10/diagnose_minimal.py` e nelle directory locali `minimal/`
e `minimal-neutral/`. L'esecuzione valida usa l'immagine `worker-gpu` della
run 10. Il container `web` aveva un'immagine precedente, riconoscibile dal
campo `confidence` invece di `certainty_level`: quella prima esecuzione non è
stata considerata nel confronto.

Il primo prompt chiede un inventario breve e cita «gatto» e «cane» come esempi.
Il secondo elimina tali esempi e chiede di non copiare oggetti assenti
dall'immagine. Entrambi impongono `actions=[]`, `people_count=null` e
`readable_text=[]` per contenere inferenze, conteggi e testo incerto.

## Confronto con i fotogrammi

| Video | Con esempi | Senza esempi | Verifica visiva |
|---|---|---|---|
| 5, Gatto | JSON valido, ma aggiunge un cane assente. | JSON valido; elimina il cane, ma dice «gattino» e interpreta un oggetto nero come piedistallo. | Si vede un gatto bianco e arancione sul pavimento, con porzioni di scarpa e gamba in primo piano. |
| 7, Flora e Frida | JSON valido; chiama i due cani «un gatto e un cane» e attribuisce gioco. | JSON valido; riconosce due cani, ma dice «cuccioli», attribuisce gioco, duplica «cane» nella lista e descrive la persona parziale come intera. | Due cani su prato e parti di una persona ai bordi del fotogramma; un singolo frame non attesta movimento o gioco. |
| 9, Tuffi | JSON valido; aggiunge gatto e cane assenti e trascrive una scritta in modo inesatto. | JSON valido; toglie gatto e cane ma trascrive ancora `PHSILOGEN center`, malgrado `readable_text=[]`, e assegna certezza `alta`. | Piscina affollata, con scritta in alto a sinistra tagliata dal bordo. |

Tutte le sei risposte terminano con `finish_reason=stop`. Il prompt neutro
riduce la contaminazione dagli esempi ma non impedisce inferenze e testo
inesatto. Nessuno dei due prompt supera il gate qualitativo; non promuoverli a
`PromptVersion` né indicizzare queste descrizioni per la demo. Nessuna run è
stata pubblicata e nessun modello è stato abilitato da questa prova.

## Implicazione per il POC

La tabella `Correction` conserva revisioni con autore, run e hash, ma il codice
di ricerca/chat non applica ancora tali correzioni ai testi indicizzati.
Creare soltanto record `Correction` non riparerebbe i risultati mostrati.
Un POC circoscritto può usare domande basate su trascrizioni ascoltate e scene
selezionate con verifica umana; per usare descrizioni visive corrette nella
ricerca serve un flusso esplicito che produca e indicizzi testi curati in una
run tracciata. La qualità visiva generale resta da validare separatamente.
