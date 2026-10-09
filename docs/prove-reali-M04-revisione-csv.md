# M04 — Scheda di revisione per le prove reali

Il rapporto di una run si esporta con le evidenze e si converte in un CSV locale:

```bash
docker compose exec -T web python manage.py export_trial_report "$RUN_ID" --include-evidence > .work/trials/report.json
.venv/bin/python tools/review_trial_report.py .work/trials/report.json .work/trials/review.csv
```

Il CSV contiene una riga di conteggio per segmenti, scene e descrizioni di ogni video, seguita da una riga per ogni segmento e scena. `minute` è il minuto di inizio calcolato dai millisecondi del database. Il campo `frame` indica il fotogramma da confrontare con la descrizione. Compilare `review_result` e `review_note` nel CSV: ascoltare i segmenti per verificare testo e voci anonime; guardare i fotogrammi per trovare attribuzioni di identità, luoghi, azioni o conteggi non sostenute. Confrontare anche `structured_description`, che conserva i campi visivi validati.

Le righe di conteggio rendono visibili i risultati mancanti, come scene senza descrizione. Il foglio non approva modelli, non pubblica run e non misura la precisione: gli esiti richiedono giudizio umano e vanno riportati nella nota della prova. Conservare rapporto e CSV nell'area di lavoro, poiché includono percorsi dei file e trascrizioni.
