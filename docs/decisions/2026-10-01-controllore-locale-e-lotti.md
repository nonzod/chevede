# Controllore dei runtime locali e costruzione dei lotti

**Data:** 2026-10-01.

Il controllore locale mantiene un solo modello pesante caricato. Al cambio
scarica l'adattatore, sincronizza CUDA, raccoglie i riferimenti Python,
svuota la cache e misura la memoria libera prima del nuovo caricamento.
La misura del modello proviene dalla verifica del profilo; il margine
`gpu_memory_reserve_mib` è un parametro admin (default 512 MiB, prossimo lotto).
Un caricamento fallito impedisce nuove unità finché non viene effettuata
una pulizia esplicita. Stop e sospensione sono controllati solo prima
dell'unità; richieste di cambio/scaricamento durante l'unità sono rifiutate.

Gli indici del profilo restano fisici. `CUDA_VISIBLE_DEVICES` li traduce
negli indici logici del processo: una GPU fisica 3 isolata diventa `cuda:0`.
Configurazioni ordinali assenti o ambigue sono rifiutate. UUID/MIG non sono
ancora rappresentabili dal campo intero `HardwareGpu.device_index`.

La cache libera soltanto memoria non occupata da tensori: il controllo
della memoria successivo resta necessario. Riferimenti ufficiali:
[mem_get_info](https://docs.pytorch.org/docs/2.11/generated/torch.cuda.memory.mem_get_info.html)
e [empty_cache](https://docs.pytorch.org/docs/2.11/generated/torch.cuda.memory.empty_cache.html).

`build_batch` sulla coda CPU costruisce un lotto usando il target modificabile
`batch_video_hours`. Usa un lock della run e una transazione anche per le
chiamate dirette, esclude video già assegnati e richiede audio/scene preparati.
L'assenza di traccia audio è ammessa. Un file oltre la durata obiettivo resta
intero in un lotto dedicato. Durate mancanti sono segnalate nei log; una run
senza GPU non genera lotti. La GPU sarà assegnata dal futuro `run_batch`.

**Verificato:** test con zero/una/più GPU fake, rimappatura degli indici,
memoria insufficiente, riuso del modello, unload fra fasi, stop al confine,
errore di caricamento e ripresa della pulizia; lotti PostgreSQL senza duplicati,
durata configurabile, file lunghi, preprocessing incompleto e assenza audio.

**Ancora da collegare:** avvio automatico del builder, `run_batch` e lock GPU,
persistenza dell'inferenza, proxy e avvio vLLM, gestione `coresident`, retry
dei lotti. Questo incremento non avvia analisi reali né valida un profilo
hardware. Il codice è verificato tramite mount nei container di test;
le immagini operative non sono state ricostruite per questo incremento.
