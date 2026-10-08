# Casi reali di valutazione

## Criteri adottati il 2026-09-30

Il committente ha autorizzato ad adattare questi esempi di alto livello.
I minuti dei casi 1–4 sono riferimenti approssimativi: un risultato è
pertinente se l'evento richiesto è visibile o udibile nell'intervallo
restituito. Si annotano separatamente inizio/fine della scena e scarto
rispetto al riferimento, senza imporre una tolleranza numerica non tarata.
Il caso 5 conserva la tolleranza concordata di ±2 minuti.

Per ogni caso si registrano risultati attesi recuperati, risultati attesi
persi e falsi positivi. Un caso è superato quando recupera tutti gli attesi
e non include le esclusioni esplicite; senza pipeline di ricerca o senza
la capacità richiesta resta **non eseguito**, mai superato per analogia.
Titolo, file e percorso devono corrispondere al catalogo; ogni risultato
deve indicare la fonte e le evidenze. I casi visivi non provano la qualità
della trascrizione e un fotogramma statico non basta a dimostrare un'azione.

La verifica dei permessi, della ripresa senza duplicati e degli errori
transitori resta affidata anche ai test automatici con fake. Nessun
obiettivo prestazionale vincola l'implementazione: le misure appartengono
alla configurazione hardware provata.

Compilare una sezione per ogni domanda. Distinguere la fonte richiesta:
`visivo`, `parlato` o `catalogo`.

  • Visivo: ciò che si vede nei fotogrammi. Esempio: «Quando compare una persona con un cappello?»
  • Parlato: ciò che viene detto nell’audio. Esempio: «In quale punto viene nominata Roma?»
  • Catalogo: dati già associati al file, come titolo, percorso o altri metadati. Esempio: «Quali video hanno “intervista” nel titolo?»

  Una domanda può combinare più fonti. Per esempio, «Trova la scena in cui si vede un’auto mentre qualcuno parla di un viaggio» è visivo + parlato. Nel file dei casi puoi indicarle
  entrambe.

Note su adio o immagini difficili:
È uno spazio facoltativo per segnalare difficoltà del materiale che potrebbero influire sulla ricerca: per esempio audio coperto da musica, parlato poco chiaro, immagini buie, mosse o
  con il soggetto visibile solo per un istante.
Se non ci sono difficoltà particolari, puoi lasciare il campo vuoto.

## Caso 1

- Domanda: Dove posso trovare scene con il mare?
- Fonte: visivo
- Vincoli da rispettare: Mare visibile, anche dalla barca; non è necessaria una spiaggia (confermato il 2026-09-30).
- Risultati attesi (titolo, file, percorso, minuto): 
    - "Video al mare" file: demo/video/spiaggia_slow.mp4 dal minuto 0:00
    - "Gita in barca" file: demo/video/capitano_canta.mp4 dal minuto 00:37
- Risultati da escludere e motivo: 
    - file: demo/video/piscina.mp4 è una piscina non il mare
- Tolleranza sul minuto: 
- Note su audio o immagini difficili: il mare si vede solo per pochi secondi e in lontananza

## Caso 2

- Domanda: Video con attività sportive
- Fonte: visivo
- Vincoli da rispettare: Scene di attività sportive
- Risultati attesi (titolo, file, percorso, minuto): 
    - "Karate", file: demo/video/karate.mp4 dal minuto 0:00
    - "Arrampicata sportiva", file: demo/video/arrampicata.mp4 dal minuto 0:00
    - "Tuffi", file: demo/video/piscina.mp4 dal minuto 0:00
- Risultati da escludere e motivo:
- Tolleranza sul minuto:
- Note su audio o immagini difficili: 

## Caso 3

- Domanda: Una persona che canta
- Fonte: parlato
- Vincoli da rispettare: Riconoscere il canto dall'audio, non soltanto parole trascritte (confermato il 2026-09-30).
- Risultati attesi (titolo, file, percorso, minuto): 
    - "Gita in barca" file: demo/video/capitano_canta.mp4 00:49
- Risultati da escludere e motivo: Solo musica o canzoni riprodotte da radio/televisione.
- Tolleranza sul minuto:
- Note su audio o immagini difficili: solo musiche o scena con radio o televisione che trasmette canzoni

## Caso 4

- Domanda: Trovami aminali che giocano
- Fonte: visivo
- Vincoli da rispettare: Animali che giocano, non che cacciano o altre attività
- Risultati attesi (titolo, file, percorso, minuto): 
    - "Gatto" file: demo/video/gatto.mp4 00:00
    - "Flora e Frida" file: demo/video/cani.mp4 00:00
- Risultati da escludere e motivo:
- Tolleranza sul minuto:
- Note su audio o immagini difficili: 

## Caso 5

- Domanda: Una persona che dorme e appare agitata
- Fonte: visivo
- Vincoli da rispettare: Descrivere solo i segni visibili; non attribuire sogni o incubi.
- Risultati attesi (titolo, file, percorso, minuto): 
    - "Star Wars - Attack of the clones" file: demo/video/Star.Wars.Attack.of.the.Clones.ITA.ENG.AC3.BDRip.1080p.X265_ZMachine.mp4 58:58
- Risultati da escludere e motivo:
- Tolleranza sul minuto: ±2 minuti (confermato il 2026-09-30)
- Note su audio o immagini difficili: persona che dorme immobile

## Caso 6 — catalogo

- Domanda: Quale video ha titolo «Karate»?
- Fonte: catalogo
- Vincoli da rispettare: Corrispondenza del titolo nel DB, senza inferenza visiva.
- Risultati attesi: «Karate», file `karate.mp4`, percorso archivio `/archives/karate.mp4`.
- Risultati da escludere e motivo: Gli altri titoli del campione.
- Tolleranza sul minuto: Non applicabile; domanda sul video intero.
- Origine: Caso aggiunto dallo sviluppo su delega del committente.

## Caso 7 — parlato

- Domanda: In quale video si dice «Tu la firmi senza date»?
- Fonte: parlato.
- Risultato atteso: titolo di catalogo «Boris _ 1.2： L'anello del conte [NsYW3z1ZLf4]», file `boris2_anello_del_conte.webm`, percorso `/archives/boris2_anello_del_conte.webm`, minuto 1:02–1:04 circa.
- Evidenza: verifica d'ascolto del committente sulla clip estratta da 1:00–1:30: frase a 00:02–00:04 della clip. faster-whisper con VAD aveva restituito «Tu la firmi senza data» a 63,04–64,84 s del file originale; la parola finale e il tempo atteso sono stati corretti sulla base dell'ascolto.
- Stato: atteso reale confermato dal committente il 2026-10-08; caso non ancora eseguito sulla ricerca.
