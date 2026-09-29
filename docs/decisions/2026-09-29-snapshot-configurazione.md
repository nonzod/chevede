# Snapshot immutabile della configurazione

**Data:** 2026-09-29.

**Decisione:** prima di una run si produce un JSON canonico con le revisioni
delle `SystemSetting` che influenzano i risultati, il profilo hardware e le sue
GPU, le revisioni/checksum/parametri dei modelli e le versioni/checksum dei
prompt. Il suo SHA-256 identifica una riga immutabile `ConfigurationSnapshot`.

**Motivo:** le impostazioni e i profili possono cambiare dopo l'analisi. Lo
snapshot conserva i valori effettivamente usati e distingue le run che
producono risultati diversi. I parametri solo operativi non cambiano l'hash.

**Passo successivo:** il registro modelli e `AnalysisRun` useranno questa riga;
ogni dato derivato dovrà referenziare la run e l'hash.
