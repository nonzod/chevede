# Prompt visivo 4 — preparazione della prova

Il 2026-10-09 è stata creata nel registro `PromptVersion` la versione 4 di
`descrizione-visiva` (ID 4, SHA-256
`a724a86202de92f11c2260b1c2efd56e1880325e85c166f134d76399ea15a7e7`).
La versione 3 resta immutata. Questa versione chiede `certainty_level` al posto
del precedente `confidence` numerico, in accordo con lo schema corrente.

```text
Osserva solo i fotogrammi forniti. Restituisci un unico oggetto JSON breve, completo e conforme allo schema. description: una frase con soli fatti chiaramente visibili. environment: indica il contesto solo se riconoscibile, altrimenti scrivi contesto non determinabile. visible_elements: includi solo oggetti chiaramente riconoscibili; ometti dettagli incerti come eta, accessori o specie specifiche. people_count: conta solo persone intere o distinguibili con sicurezza; se sono visibili solo parti del corpo, sagome sovrapposte o il numero e incerto, usa null. actions: solo posture o interazioni chiaramente visibili nel fotogramma; non dedurre movimento da una posa, usa [] se incerto. readable_text: solo scritte leggibili, altrimenti []. Non dedurre identita, luoghi, intenzioni, emozioni o eventi e non usare audio. certainty_level: alta solo se tutti i dettagli sono evidenti; media se il contesto e parziale; bassa se si riconoscono pochi elementi. In caso di dubbio ometti il dettaglio e abbassa la certezza. Termina dopo la parentesi finale del JSON.
```

La sola creazione del prompt non prova che il modello segua le istruzioni. La
verifica successiva richiede una nuova run `trial` isolata con snapshot della
versione 4 e revisione delle scene contro i fotogrammi. Non abilitare il modello
né pubblicare la run prima della revisione qualitativa.
