# Prova phased del prompt visivo 4 — 2026-10-09

Le run 9 e 10 sono prove isolate, non pubblicate, sui video 5 (`Gatto`), 7
(`Flora e Frida`) e 9 (`Tuffi`), con i modelli 2/4/1/6. Usano lo stesso
snapshot `ec93c31286caff22afb5ba2ac48c9dea0abd0c19fba118bb9a687b9213501cd2`,
che include `PromptVersion` visiva 4 (`a724a86202de92f11c2260b1c2efd56e1880325e85c166f134d76399ea15a7e7`).
Nessun modello o profilo è stato approvato o attivato.

## Run 9: immagine GPU non aggiornata

Il lotto 5 ha completato preprocessing, audio ed embedding delle trascrizioni,
poi ha fallito le tre scene con `insufficient_gpu_memory`. Il controllo prima
dell'avvio di vLLM richiedeva 7886 MiB misurati per il modello visivo più
512 MiB di riserva. A riposo la GPU aveva circa 10,7 GiB liberi; un nuovo
processo ha misurato 10774 MiB liberi al medesimo controllo. Dopo il reset
dei soli passi visivi falliti, lo stesso lotto è terminato `complete` con
tre JSON validi. La causa del primo difetto di memoria resta da misurare:
il container vLLM non era stato avviato nel primo tentativo. La durata totale
del lotto include la pausa tra i tentativi e non è una misura di throughput.

Questa run **non valida il nuovo contratto**: l'immagine `worker-gpu` era
precedente alla modifica di `VisualDescription`. I JSON hanno `confidence`
numerica e non `certainty_level`. Il rapporto completo è locale in
`.work/trials/run-9/report.json`.

## Run 10: schema corretto

L'immagine `worker-gpu` è stata ricostruita. Una verifica nel container ha
confermato che lo schema richiede `certainty_level` con valori
`bassa`/`media`/`alta` e non contiene `confidence`. Run 10, lotto 6:
`complete`, 3/3 scene descritte e indicizzate, nessun passo fallito, durata
del lotto 85,548 s. Il controllo VRAM dopo le fasi locali misurava
10612 MiB liberi contro 8398 MiB richiesti. Il rapporto e il CSV di
revisione sono locali in `.work/trials/run-10/`.

Il confronto delle descrizioni con i tre fotogrammi mostra:

| Video | Esito visivo osservato |
|---|---|
| 5, `Gatto` | `people_count=null` è coerente con il corpo parziale in primo piano. Il gatto seduto, il pavimento e l'oggetto scuro sono visibili. |
| 7, `Flora e Frida` | Restano inferenze non supportate: i cani sono chiamati «cuccioli» e l'interazione «attacco». La persona è visibile parzialmente; `people_count=null` è prudente. |
| 9, `Tuffi` | `people_count=1` non rappresenta le varie persone visibili. «Bambino», «cappello blu» e «in acqua» non sono sicuri dal fotogramma. La scritta `PHSIOGEN center` non corrisponde esattamente alla scritta visibile. |

Tutte e tre le scene riportano `certainty_level=alta`, anche dove sono
presenti dettagli incerti. Lo schema JSON funziona nella pipeline, ma il
prompt non ha risolto la qualità. La run resta **non pubblicata**. Prima di
una demo servono revisione audio, correzione delle attribuzioni visive,
licenze e benchmark approvati, attivazione dei modelli, controllo dei permessi
e prova della chat su una run pubblicata.
