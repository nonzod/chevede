# Sotto-code per GPU

**Data:** 2026-10-01.

Il committente ha autorizzato la precisazione di AGENTS.md: la famiglia `gpu`
usa sotto-code `gpu:<indice fisico>`, con lo stesso nome per il lock.
Una coda condivisa non garantisce che il job destinato a una GPU venga
prelevato dal worker vincolato a quella GPU.

`CHEVEDE_WORKER_QUEUES=gpu` viene risolto dal worker nella propria sotto-coda,
usando il singolo indice in `CUDA_VISIBLE_DEVICES`. È ammesso anche indicare
esplicitamente `gpu:<n>`; una discordanza, più GPU visibili o code CPU/GPU
mescolate fanno fallire l'avvio. I produttori dei job usano `gpu_queue_name`.
Il job di prova è già instradato; `run_batch` userà lo stesso helper.

Il worker legge all'avvio la concorrenza dal parametro del catalogo relativo
a CPU o GPU. Il lock per GPU resta necessario anche se si aumenta la
concorrenza, per impedire due proprietari della stessa GPU.

Dieci test verificano routing, configurazioni errate e coppia coda/lock
effettivamente salvata in PostgreSQL. La modifica non avvia worker GPU
reali né certifica il comportamento hardware.
