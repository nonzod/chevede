# M06 — Ricerca ibrida e permessi

**Obiettivo:** ottenere risultati verificabili prima di aggiungere la conversazione.
**Dipende da:** M05.
**Riferimenti PDF:** Modello dati e ricerca; Piano di query (pp. 13–15).

## Attività

- [x] Completare colonne vettoriali a dimensione fissa, HNSW coseno e full-text italiano con `unaccent`, conservando i testi.
- [x] Implementare ricerca per fonte, fusione RRF in SQL, filtri nel `WHERE` e scansioni iterative pgvector.
- [x] Applicare sempre dal codice i permessi dell'utente e il filtro sulla run pubblicata, anche per dettagli ed estratti.
- [x] Combinare i vincoli per video e restituire evidenze, fonte, vincolo e punteggio; titolo, file, percorso e tempi provengono dal DB.
- [ ] Prevedere migrazione e job di ricalcolo per cambi di dimensione degli embedding, senza ripetere l'analisi dei video.

## Domande da fare qui

**Avanzamento 2026-09-30:** migrazione 0014 e sei test specifici della ricerca
su PostgreSQL, più controlli della cronologia chat; suite complessiva 107 test
superati. Permessi applicati prima del limite candidati; test con archivi
negati, revoca, fonte errata, intersezione dei vincoli, RRF esatta e testo
simile a SQL trattato come dato. Modello iniziale da valutare e dimensione
1024 delegati dal committente. Mancano ricalcolo, integrazione M05 e verifica
delle domande sui video reali: milestone non completata.

Quali filtri di catalogo sono prioritari? I risultati sul campione soddisfano i criteri concordati? Un eventuale reranker si valuta solo con un beneficio misurato e approvazione.

## Completata quando

Test su PostgreSQL verificano RRF, combinazione dei vincoli, filtri e isolamento di utenti/run. Le domande del campione trovano evidenze coerenti, distinguendo ciò che si vede da ciò che si dice.
