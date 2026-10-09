# Seconda prova phased non pubblicata — 2026-10-09

## Configurazione e copertura

- Codice: commit iniziale `0201e03`; profilo 1, GPU 0, modelli ASR 2, diarizzazione 4, embedding 1 e VLM 6.
- `PromptVersion` visivo 2, checksum `3ac1844e097a1808f430ddf7abc8a9bfab564461676d0b886e90f312b439f3e3`: istruzioni più brevi e richiesta di un solo JSON completo. La versione 1 e la run 4 restano immutate.
- Run 5, `trial=true`, non pubblicata, snapshot `02b7a5758c4187ec8bf125d06362954159f40d411ce5e16a1476bd72c01208b8`. Il limite versionato rimane `vllm_generation_max_tokens=1024`, versione 1.
- Un solo video, ID 5 (`gatto.mp4`, 4,139 s), una scena. Preprocessing audio e scene completato. Lotto 2 eseguito isolato su GPU 0; run e lotto `complete`.

Rapporto completo e campionamento GPU: `.work/trials/run-5/report.json` e `.work/trials/run-5/gpu.csv` (locali, esclusi da Git). Il rapporto può contenere dati del campione e non va aggiunto al repository.

## Esito osservato

| Misura | Risultato |
|---|---:|
| Durata lotto, inclusi caricamenti dei modelli | 104,808 s |
| Campioni GPU a 500 ms | 266 |
| Memoria GPU, primo campione / picco | 640 / 9169 MiB |
| Delta rispetto al primo campione | 8529 MiB |
| Scene descritte e indicizzate | 1/1 |
| Passi del video falliti | 0 |
| Tempo della fase visiva | 68,830 s |

Il client ha accettato lo schema JSON strict e la chiusura `finish_reason=stop`; un output troncato sarebbe stato rifiutato. Non è stata ripetuta la richiesta diagnostica grezza, quindi questa prova non isola la causa degli spazi osservati nella run 4. Il picco è della memoria GPU totale e di questo singolo lotto, non una capacità certificata del profilo.

La revisione del fotogramma della scena 1809 conferma il gattino e il pavimento. L'output aggiunge però una «persona in primo piano che guarda verso di lui», assegna `people_count=1` e dice che il gatto «guarda verso la persona». Nel fotogramma compare solo una porzione di corpo in primo piano; sguardi, persona distinguibile e conteggio non sono verificabili. `confidence=0.95` è quindi eccessiva per queste affermazioni. L'output supera il contratto tecnico, ma **non** la revisione qualitativa richiesta per il modello.

I quattro `ModelProfileValidation` restano `enabled=false` e `benchmark_passed=false`. Nessun modello è stato approvato o attivato, nessuna run è stata pubblicata. Il video scelto non contiene segmenti trascritti: questa prova non valuta ASR o diarizzazione. Restano la correzione qualitativa del prompt/modello, la revisione degli altri clip e dei video lunghi, le licenze e le domande del campione.
