# Parametri diversi per lo stesso snapshot — 2026-10-08

**Decisione.** Più record immutabili del registro possono condividere `local_path`,
revisione e checksum, con parametri runtime diversi. L'importazione di un record
identico resta idempotente. Una revisione o un checksum diverso sullo stesso
percorso è rifiutato.

**Motivo.** La taratura di vLLM per un profilo GPU richiede nuovi record senza
duplicare i pesi né modificare una configurazione già referenziata da una run.
