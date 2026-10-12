# Percorso POC sul parlato

**Data:** 2026-10-09.

**Decisione:** `analysis_sources` è un `SystemSetting` versionato, con default
`full` e scelta `speech`. La scelta entra nello snapshot prima di creare la
run. Per `speech` si selezionano i soli modelli ASR, diarizzazione ed embedding;
non serve un prompt visivo. Il preprocessing prepara l'audio, il lotto salta
descrizione ed embedding delle scene, e l'indicizzazione richiede soltanto i
blocchi del parlato. Il preflight verifica che questi abbiano modello e hash
della run e che non esistano embedding visivi per i video selezionati.

**Motivo:** le descrizioni visive del campione non superano la revisione.
La frase nel video Boris può invece essere verificata all'ascolto. Una run
separata permette di mostrare un risultato sul parlato senza pubblicare le
descrizioni visive inattendibili. La nuova run richiede comunque trascrizione
e minuto verificati nel DB, revisioni dei modelli, prova GPU, permessi e smoke
chat prima della pubblicazione.
