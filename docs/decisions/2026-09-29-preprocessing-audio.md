# Artefatti audio per run

**Data:** 2026-09-29.

**Decisione:** l'audio estratto è un WAV PCM mono 16 kHz in `WORK_DIR/run-<id>/video-<id>/audio.wav`. Il job CPU usa un file temporaneo e lo sostituisce solo a estrazione riuscita. `PipelineStep` registra l'unità `audio` della run e il suo hash; un video privo di traccia audio è `skipped`.

**Motivo:** la run mantiene artefatti indipendenti e riprendibili senza scrivere sull'archivio. La sostituzione atomica evita che un'interruzione lasci un WAV apparentemente valido. Il controllo di dimensione e data del sorgente prima e dopo l'estrazione impedisce di attribuire alla run un audio tratto da un file cambiato. Il timeout di ffmpeg è un'impostazione immediata versionata.

**Limite:** il controllo non è un hash integrale del sorgente. Scene e fotogrammi rappresentativi non sono ancora prodotti.
