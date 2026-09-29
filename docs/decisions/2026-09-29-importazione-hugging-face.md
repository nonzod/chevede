# 2026-09-29 — Importazione Hugging Face

## Decisione

L'importazione remota usa `huggingface_hub==1.33.0` solo nell'immagine
`worker-cpu`, sulla coda `maintenance`. Il committente ha autorizzato
esplicitamente l'eccezione limitata alla dipendenza transitiva `fsspec`.
L'applicazione non usa `fsspec` per accedere agli archivi: restano percorsi
locali montati in sola lettura.

Il token è nel file ignorato `.secrets/hf_token`, montato soltanto nel worker
CPU. Il worker rimane offline (`HF_HUB_OFFLINE=1`); avvia un processo figlio con
accesso online esclusivamente per risolvere il commit e scaricare lo snapshot.
Il token non compare nella richiesta admin, negli argomenti del processo o
nel record del modello. Si scarica in staging sotto `/models`, si usa il SHA
del commit come revisione e si calcola il checksum prima di registrare il
modello inattivo. Una cartella esistente non viene sovrascritta.

## Motivo e verifica

La revisione immutabile e il checksum permettono run riproducibili; l'immagine
separata limita la dipendenza aggiuntiva e il file segreto evita credenziali
nel DB o in Git. I test usano un downloader finto e non richiedono rete né
token. La prova reale di download e il benchmark del modello restano pendenti.
