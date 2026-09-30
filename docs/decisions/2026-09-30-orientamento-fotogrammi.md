# Orientamento dei fotogrammi di scena

**Data:** 2026-09-30.

**Decisione:** applicare ai JPEG la rotazione della display matrix letta dal
primo fotogramma PyAV. Le rotazioni di 90°, −90° e 180° sono applicate prima
del ridimensionamento. Angoli diversi dai multipli di 90° producono un errore
di formato esplicito, senza retry automatico. Le trasformazioni speculari
non sono ancora gestite.

**Motivo:** i casi reali `karate.mp4` e `cani.mp4` hanno mostrato fotogrammi
ruotati rispetto alla riproduzione corretta. PyAV espone la rotazione ma la
conversione in array usata da PySceneDetect non la applica.

**Configurazione:** `scene_apply_display_rotation`, booleano con default
`true`, effetto dal prossimo lotto, influenza l'hash della configurazione.
Gli snapshot precedenti senza questo parametro conservano il comportamento
originale (`false`). Una nuova run produce gli artefatti corretti, senza
sovrascrivere quelli della run precedente. Nessuna nuova dipendenza.

**Verifica:** video sintetici con display matrix nelle tre rotazioni,
confronto con l'autorotazione di ffmpeg, intervalli temporali conservati,
compatibilità degli snapshot precedenti. La prova reale dei due video e
il riepilogo del campione sono in `demo/valutazione-2026-09-30.md`.

Riferimento: [proprietà `VideoFrame.rotation` di PyAV](https://github.com/PyAV-Org/PyAV/blob/main/av/video/frame.py).
