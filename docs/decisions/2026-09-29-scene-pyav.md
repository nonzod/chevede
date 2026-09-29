# Rilevamento e artefatti di scena

**Data:** 2026-09-29.

**Decisione:** `AdaptiveDetector` di PySceneDetect 0.7.1 usa esclusivamente il backend PyAV. I tagli adiacenti con istogrammi HSV simili sono uniti; scene oltre la durata massima sono divise al maggior cambiamento campionato. Se nessun cambiamento supera la soglia, la divisione avviene al limite di durata. Un JPEG ridimensionato per scena resta nell'area di lavoro della run; PostgreSQL conserva intervallo, percorso, posizione e hash dello snapshot. Le soglie e la qualità JPEG sono impostazioni tipizzate e versionate.

**Motivo:** l'archivio resta in sola lettura e gli artefatti sono riprendibili. Il backend PyAV conserva la temporizzazione dei fotogrammi anche con frame rate variabile. Il limite di durata impedisce scene troppo lunghe per la successiva analisi visiva. Un file sorgente modificato durante l'elaborazione non produce scene nel database.

**Limite:** un solo fotogramma per scena è disponibile alla prima analisi visiva; la qualità delle soglie va tarata sui video e sulle domande del committente. Una clip AV1 di 20 secondi e un video VP9/Opus sintetico sono stati elaborati; il video AV1 completo resta da provare dopo la conferma d'uso del campione.
