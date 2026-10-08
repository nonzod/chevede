# Distribuzione automatica dei lotti

## Decisione

Il job periodico `build_ready_batches` sulla coda CPU cerca le run in corso e
non pubblicate. Riutilizza `build_next_batch` per selezionare i video con audio
e scene preprocessati e costruire lotti della durata configurata.

Sono ammesse solo run con GPU nello snapshot, ruoli ASR/diarizzazione/embedding/
visiva, prompt visivo e modelli ancora abilitati con benchmark e misura VRAM
sul profilo. Le run create soltanto per il preprocessing restano in attesa.
Il controllore conserva la validazione dei runtime e del binding vLLM all'avvio:
il dispatcher non certifica che un container o una GPU siano disponibili.

Per ogni lotto si sceglie la GPU del profilo con minore durata complessiva già
assegnata a lotti in attesa, in corso o sospesi. A parità di carico si usa
l'indice minore. Questa è una stima del carico, non un benchmark di velocità.
In modalità `phased` si escludono prima le GPU la cui capacità dichiarata non
copre il massimo della VRAM misurata dei modelli più la riserva configurata.
Il controllore verifica comunque la memoria libera effettiva prima dei carichi.
Il lock di coda `gpu:<n>` continua a serializzare il lavoro effettivo sulla GPU.
Non si aggiungono lock distribuiti sulle GPU.

Creazione, assegnazione e accodamento sono nella stessa transazione Django,
con blocco della run. Due dispatcher concorrenti non assegnano due volte gli
stessi video; un errore di accodamento annulla anche la creazione del lotto.
Si riutilizza il manager Django introdotto per i retry atomici del controllore.

Il dispatcher prende anche i lotti in attesa costruiti manualmente, se non
ancora assegnati e privi di errori del controllore. Rispetta stop e sospensione.
I job già assegnati restano gestiti da esecuzione, retry e recupero heartbeat.
Ogni giro considera un lotto per run e ripete fino al limite del passaggio.

## Parametri

- `batch_dispatch_cron`: default `*/2 * * * *`, effetto al riavvio worker;
  sintassi cron verificata prima dell'avvio.
- `batch_dispatch_limit`: default 100 lotti per passaggio, intero positivo,
  effetto immediato.

La registrazione periodica avviene nel worker che serve `maintenance`; il job
viene eseguito dai worker CPU. Il servizio Compose ordinario serve entrambe
le code. La finestra notturna e il coordinamento con gli utenti attivi restano
attività operative successive. Nessuna nuova dipendenza o migrazione.

## Verifiche

198 test PostgreSQL superati; `ruff`, formattazione e `mypy` superati. I nuovi
test coprono zero/una/tre GPU, distribuzione e idempotenza, preprocessing o
validazioni mancanti, rollback dopo errore di accodamento, limite per passaggio,
lotti manuali, stop/sospensione, dispatcher concorrenti, registrazione CPU e
run completate, capacità eterogenee e memoria insufficiente su tutte le GPU.
Nessuna inferenza reale o prestazione hardware certificata.

Registrazione periodica verificata nel worker locale: job 44 eseguito con
successo, seguito dall'esecuzione manuale di verifica 45. Le run del campione
non dispongono ancora dei modelli richiesti e restano correttamente in attesa.

Prossimi passi: azioni admin per controllo e rilancio, strategia `coresident`,
pulizia dei temporanei, coordinamento chat e prove sul campione reale.
