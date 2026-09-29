# Registro modelli e verifica per profilo

**Data:** 2026-09-29

**Decisione:** `ModelRecord` conserva identità, runtime, percorso sotto `/models`, revisione, checksum, parametri validati e licenza dichiarata. Il record è immutabile. `ModelProfileValidation` conserva separatamente VRAM misurata, esito del benchmark, verifica della licenza e attivazione per ogni profilo hardware.

**Motivo:** le prove dipendono dalla combinazione modello e hardware. Un modello appena importato deve restare inattivo e una nuova revisione non deve alterare le run precedenti.

**Stato:** schema e vincoli implementati; admin in sola lettura. La registrazione da cartella locale avviene nella coda `maintenance`, calcola il checksum dell'albero e rifiuta link simbolici e sovrascritture. Mancano l'interfaccia admin autorizzata, l'importazione Hugging Face, benchmark reale, ruoli e attivazione. Nessun profilo è dichiarato validato da test fake.
