# Livello di certezza visiva categoriale — 2026-10-09

## Decisione

Il JSON della descrizione visiva usa `certainty_level` con i soli valori
`bassa`, `media`, `alta`, anziché un numero `confidence` tra 0 e 1. Il campo
resta obbligatorio e validato da Pydantic; rappresenta il livello di certezza
richiesto dal contratto tecnico. I vecchi snapshot restano immutabili; la
prossima prova richiede una nuova versione del prompt e una nuova run.

## Motivo

Nella run 8, tre risposte su tre si interrompono dopo `readable_text`: il
modello emette solo spazi quando deve generare il campo float e raggiunge il
limite di 1024 token. Nella diagnostica isolata, togliere il campo float ha
prodotto un JSON completo in 114 token; lasciarlo come float senza limiti ha
riprodotto il blocco. Con la categoria, tre richieste su tre hanno terminato
con `finish_reason=stop` e JSON valido in 123, 172 e 241 token. Le categorie
non sono probabilità calibrate; il valore del modello non certifica la qualità
del contenuto.
