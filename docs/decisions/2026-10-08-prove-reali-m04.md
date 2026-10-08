# Raccolta delle prove reali e collaudo co-residente

**Data:** 2026-10-08.

## Decisione

`export_trial_report` legge una run e stampa JSON con snapshot, modelli,
verifiche del profilo, video, output contati, lotti e passi con tempi ed
errori. Non legge i file degli archivi, non carica modelli e non assegna un
giudizio automatico alla qualità. Commit, campionamento GPU e valutazione
dei casi si conservano accanto al rapporto seguendo `docs/prove-reali-M04.md`.

Per ottenere la prima misura combinata, `run_coresident_trial` esegue
sincronamente un lotto in attesa di una run non pubblicata usando lo snapshot
co-residente. Solo questo comando passa al runtime l'eccezione esplicita al
controllo della `CoresidentValidation`; il job ordinario continua a
richiederla. La prova richiede GPU riservata e worker sospesi dall'operatore.
Il comando verifica la GPU visibile e l'assenza di altri lotti già in
esecuzione sulla stessa GPU, chiude i modelli anche in errore e registra un
errore del controllore nel lotto. Non pubblica né certifica automaticamente
la run. Un benchmark favorevole viene registrato separatamente da un
superutente, dopo revisione delle misure e degli output. La pubblicazione
di una run `coresident` richiede verifiche positive per tutte le GPU usate
dai suoi lotti, così una prova completata non diventa visibile alla chat
prima dell'approvazione.

## Motivo e limiti

Il primo benchmark combinato non può richiedere la validazione che serve a
produrre. Un percorso di collaudo separato evita di allentare il controllo
del job normale. I test fake verificano il flusso, la chiusura e gli errori;
non certificano compatibilità o qualità dei modelli reali. La verifica di
esclusività include uno stato DB ma richiede anche il fermo operativo dei
worker e l'assenza di chat GPU concorrenti.
