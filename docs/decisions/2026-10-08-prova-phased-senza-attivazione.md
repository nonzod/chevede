# Prova `phased` prima dell'attivazione — 2026-10-08

**Decisione.** Una run di prova non pubblicata può fissare nello snapshot
modelli con una verifica sul profilo e VRAM misurata, anche se ancora inattivi.
La run è identificata dal campo `trial`.
Il comando `run_phased_trial` esegue il lotto solo con una GPU fisica isolata;
il runtime usa le misure esistenti senza interpretarle come benchmark superato.
La pubblicazione richiede comunque l'abilitazione di tutti i modelli dello
snapshot sul profilo.

**Motivo.** Il flusso ordinario richiedeva modelli già attivati per creare la
run, ma il benchmark necessario all'attivazione richiede proprio una run
reale. La prova separata permette di raccogliere tempi, picco VRAM e qualità
senza attribuire validità a una combinazione ancora da valutare.
