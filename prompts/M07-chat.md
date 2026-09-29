# M07 — Chat e conversazioni

**Obiettivo:** rendere interrogabile l'archivio con risposte fondate sulle evidenze.
**Dipende da:** M06.
**Riferimenti PDF:** Modello per la chat; Chat e interrogazione (pp. 10, 14–15).

## Attività

- [ ] Definire piano Pydantic con le chiavi del documento (`vincoli`, `fonte`, `combinazione`, `granularita`, `filtri`, `limite`) e output vLLM strutturati.
- [ ] Implementare LangGraph: pianifica → SQL deterministico → eventuale allargamento limitato e dichiarato → motivazioni dalle evidenze → salvataggio.
- [ ] Usare checkpointer PostgreSQL e registrare domanda, piano, risultati, allargamenti e latenza; gestire raffinamenti e approfondimenti con permessi verificati.
- [ ] Creare UI italiana con titolo, archivio, file, percorso, intervallo, estratti, punteggi e incertezza; senza player o streaming.
- [ ] Implementare ricerca ridotta senza motivazioni quando vLLM manca, segnalata nella UI; embedding della domanda su CPU con il modello usato in indicizzazione.

## Domande da fare qui

Il modello condiviso soddisfa la qualità dei piani o serve un modello separato? Quali dettagli dei risultati e comportamenti conversazionali risultano più utili sul campione?

## Completata quando

Con client vLLM finto si verificano piani invalidi, zero risultati, limite di allargamento, persistenza, isolamento delle conversazioni e modalità ridotta. Il modello non può fornire metadati autorevoli né modificare i permessi.
