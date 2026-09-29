# Sviluppo indipendente dall'hardware

**Data:** 2026-09-29.

**Decisione:** su indicazione esplicita del committente, lo sviluppo procede in base ai requisiti funzionali e all'architettura configurabile. I benchmark della macchina disponibile non determinano quali funzionalità implementare e non costituiscono un passaggio obbligatorio per proseguire lo sviluppo.

**Motivo:** la prima macchina dispone di una RTX 4070 Ti con 12 GB di VRAM, ma il software potrà essere installato anche su hardware professionale e con più GPU. Questa macchina è un primo ambiente di prova, non il riferimento generale né il requisito minimo del prodotto.

**Conseguenze:** capacità, modelli, quantizzazioni e lotti restano in registro, impostazioni e profili. I test automatici coprono configurazioni diverse con fake. Le misure reali servono a tarare e validare ciascuna installazione, senza estrapolare prestazioni non verificate. Restano necessarie le verifiche di VRAM per attivare modelli e combinazioni `coresident`; un limite del profilo iniziale non restringe l'architettura.

La roadmap sostituisce la PoC preliminare come condizione di proseguimento con una milestone di adattatori e integrazione funzionale. Questa precisazione aggiorna la priorità delle misure descritta nel PDF, senza cambiare lo stack concordato.
