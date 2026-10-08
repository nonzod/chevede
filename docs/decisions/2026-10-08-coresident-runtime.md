# Esecuzione co-residente sul profilo GPU

**Data:** 2026-10-08.

## Decisione

La strategia nello snapshot del profilo sceglie il ciclo di vita dei modelli.
In `phased` il controllore scarica il modello locale prima di vLLM e ferma
vLLM prima dell'unità locale successiva. In `coresident` avvia vLLM prima
della prima unità, lo conserva tra unità locali e visive e lo ferma alla fine
del job. Ogni caricamento locale misura la VRAM libera mentre vLLM è attivo;
se non basta per modello misurato e riserva configurata, l'unità fallisce con
errore di memoria. Lo stesso lock `gpu:<n>` continua a serializzare il lotto.

Per avviare `coresident` serve una `CoresidentValidation` positiva per lo
snapshot esatto della run e l'indice GPU. Il record contiene picco VRAM
combinato misurato, data e verificatore; il picco deve rientrare nella capacità
del profilo. L'operatore registra l'esito soltanto dopo un benchmark favorevole
della combinazione di modelli, verificando qualità, stabilità e memoria reale.
Le verifiche individuali dei modelli e il controllo dinamico della VRAM sono
necessari ma non certificano la convivenza. I test fake esercitano il ciclo di
vita e il rifiuto per memoria insufficiente; non abilitano da soli un profilo
reale. La strategia predefinita resta `phased`.

## Motivo

Mantenere vLLM in memoria può evitare riavvii frequenti quando la GPU ha
capacità sufficiente. La scelta resta per profilo e nello snapshot della run,
così un cambio successivo non modifica i lotti già creati.
