# M07 — Chat e conversazioni

**Obiettivo:** rendere interrogabile l'archivio con risposte fondate sulle evidenze.
**Dipende da:** M06.
**Riferimenti PDF:** Modello per la chat; Chat e interrogazione (pp. 10, 14–15).

## Attività

- [x] Definire piano Pydantic con le chiavi del documento (`vincoli`, `fonte`, `combinazione`, `granularita`, `filtri`, `limite`) e output vLLM strutturati.
- [x] Implementare LangGraph: pianifica → SQL deterministico → eventuale allargamento limitato e dichiarato → motivazioni dalle evidenze → salvataggio.
- [x] Usare checkpointer PostgreSQL e registrare domanda, piano, risultati, allargamenti e latenza; gestire raffinamenti e approfondimenti con permessi verificati.
- [x] Creare UI italiana con titolo, archivio, file, percorso, intervallo, estratti, punteggi e incertezza; senza player o streaming.
- [x] Implementare ricerca ridotta senza motivazioni quando vLLM manca, segnalata nella UI; embedding della domanda su CPU con il modello usato in indicizzazione.

Persistenza e ripresa PostgreSQL sono implementate e verificate, insieme a
isolamento del proprietario, CSRF e revoca dei permessi nella cronologia.
Raffinamenti tra più domande e lock fra connessioni concorrenti sono
verificati; l'integrazione sul campione dipende ancora da M05/M06.

**Verifica 2026-09-30:** sei test del grafo, cinque di servizio con checkpoint
reali, tre della UI/cronologia; 107 test complessivi passati. Modalità ridotta
senza motivazioni, allargamenti limitati, citazioni vincolate alle evidenze,
richieste idempotenti e ripresa senza nuova pianificazione verificati.
Milestone in corso, non completata.

## Domande da fare qui

Il modello condiviso soddisfa la qualità dei piani o serve un modello separato? Quali dettagli dei risultati e comportamenti conversazionali risultano più utili sul campione?

## Completata quando

Con client vLLM finto si verificano piani invalidi, zero risultati, limite di allargamento, persistenza, isolamento delle conversazioni e modalità ridotta. Il modello non può fornire metadati autorevoli né modificare i permessi.
