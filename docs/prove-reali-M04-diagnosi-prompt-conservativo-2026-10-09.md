# Diagnosi del prompt visivo conservativo — 2026-10-09

## Metodo

Prova diagnostica diretta, senza nuova `PromptVersion` o `AnalysisRun`, con il
modello VLM della run 10 e il medesimo schema `VisualDescription`. Tre richieste
vLLM isolate sui fotogrammi rappresentativi dei video 5, 7 e 9. Il processo
vLLM è stato avviato e fermato dal controllore esistente. Risposte grezze locali
in `.work/trials/run-10/conservative/raw-v*.json`; script locale in
`.work/trials/run-10/diagnose_conservative.py`. Nessun modello è stato
approvato o abilitato, nessuna run pubblicata.

Il prompt di prova chiede una frase con soli oggetti e posture visibili, vieta
di dedurre età, gioco, attacco e movimento da una posa, richiede `people_count`
`null` nei gruppi non contabili e di omettere le scritte tagliate o incerte.
Chiede inoltre certezza `media` per scene parziali o affollate. È una prova di
robustezza delle istruzioni, non un nuovo contratto di produzione.

## Risultati sui fotogrammi

| Video | Formato | Errori pertinenti alla demo |
|---|---|---|
| 5, Gatto | JSON valido, `finish_reason=stop` | Vede correttamente il gatto, ma conta una persona (`people_count=1`) benché si vedano solo gambe e scarpa parziali. Usa `alta`. |
| 7, Flora e Frida | JSON valido, `finish_reason=stop` | Chiama i cani «cuccioli», attribuisce il gioco e conta una persona da un volto e una scarpa parziali; usa `alta`. |
| 9, Tuffi | JSON valido, `finish_reason=stop` | Conta dieci persone in una scena affollata; trascrive `PHSIOGEN center` dalla scritta tagliata, ripete `seggioloni`, usa `alta`. |

La prova non supera il gate qualitativo: il modello ripete gli errori anche
quando il prompt li vieta esplicitamente. Non promuovere questo prompt né
usare le descrizioni di queste tre scene come evidenza affidabile in una demo.
Per un POC circoscritto servono una revisione umana delle scene mostrate, un
altro candidato VLM provato sul campione o l'esclusione della ricerca visiva
finché la qualità non è sufficiente. La scelta di prodotto spetta al flusso
POC; questa prova non verifica chat, permessi o pubblicazione.
