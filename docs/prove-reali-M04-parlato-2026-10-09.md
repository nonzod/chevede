# M04 — prova reale del percorso parlato Boris

Prove eseguite il 2026-10-09 sulla GPU 0 del profilo 1; ricontrollate il
2026-10-12. I rapporti dettagliati e le trascrizioni sono locali in
`.work/trials/run-11/report.json` e `.work/trials/run-12/report.json`.
Lo stato dopo la pubblicazione è in
`.work/trials/run-11/report-published.json`.
Lo snapshot di entrambe le run contiene `analysis_sources=speech` e i soli
modelli 1 (embedding), 2 (ASR) e 4 (diarizzazione). Il setting corrente è
stato riportato a `full` dopo ogni creazione.

| Evidenza | Risultato |
|---|---|
| Run 11, lotto 7 | `complete`, video Boris 1 indicizzato, nessun passo fallito. Pubblicata il 2026-10-12 alle 16:00:16 UTC. Snapshot `ed8f3e709013a95ef4439612e11f287453c663f6ea5114c66d58844af7722df9`. |
| Run 12, lotto 8 | `complete`, stesso video, nessun passo fallito, non pubblicata. Snapshot `362e125f3e5c6453a2e50aad0fc49b74abe5e9bef3f908226a72b663fd1d7b7a`. |
| Frase nella run 11 | Segmento 63.080–70.880 s, voce anonima `Voce 2`: «Tu la firmi, senza data, ecco…». Il blocco 16 copre 58.140–82.830 s, ha embedding del modello 1 (1024 componenti) e hash della run. Tutti i 37 blocchi hanno embedding; nessun embedding visivo. La run 12 produce la stessa frase, con 36 blocchi. |
| Recupero preliminare | La query `Tu la firmi senza date` produce `firm & senz & dat` nel full-text italiano e trova il blocco 16. Lo stesso blocco è il primo vicino vettoriale fra i blocchi della run 11 (distanza coseno 0,3746). È una prova SQL sulla run non pubblicata; non certifica ancora il ranking completo né la chat. |
| Benchmark run 12 | 285 campioni GPU a 500 ms, salvati in `.work/trials/run-12/gpu.csv`. Memoria iniziale 905 MiB, picco 6564 MiB, delta 5659 MiB su 12282 MiB. Picchi per fase: ASR 6564, diarizzazione 3567, embedding 4177 MiB. ASR 75 s, diarizzazione 43 s, embedding 7 s circa. Nessun errore di memoria o cambio fase. |
| Integrità modelli | I checksum ricalcolati delle directory dei record 1, 2 e 4 coincidono con il registro. Le schede delle revisioni dichiarano rispettivamente [MIT](https://huggingface.co/BAAI/bge-m3/tree/5617a9f61b028005a4858fdac845db406aefb181), [MIT](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) e [CC-BY-4.0](https://huggingface.co/pyannote/speaker-diarization-community-1/tree/3533c8cf8e369892e6b79ff1bf80f7b0286a54ee). |

La clip per l'ascolto qualitativo è in
`.work/trials/run-11/audio-review/boris-00m58-01m23.wav`. Il committente
aveva confermato all'ascolto «Tu la firmi senza date»; l'ASR della nuova run
scrive `data` al singolare. Il 2026-10-12 Nicola Tomassoni ha confermato di
aver ascoltato la nuova clip e di accettare trascrizione e voce per la demo.

Nel DB sono stati creati `demo_reader`, `demo_denied` e il gruppo
`demo_readers`. Il primo vede l'archivio demo; il secondo non vede video.
Le credenziali casuali sono solo nel file locale
`.work/trials/run-11/demo-credentials.txt` (permessi `0600`).

**Approvazione e prova chat, 2026-10-12:** Nicola Tomassoni ha confermato
l'uso locale per la demo, l'accettazione delle condizioni di accesso pyannote,
l'ascolto della clip, il benchmark del profilo e l'attivazione dei modelli
1/2/4. Le verifiche dei tre modelli sono state registrate dall'account
superutente `admin`; il modello visivo 6 resta disabilitato. La run 11 è
stata pubblicata; la run 12 resta prova non pubblicata. Il preflight con
`demo_reader`, `demo_denied` e video 1 è passato.

La domanda del caso 7, `In quale video si dice «Tu la firmi senza date»?`,
è stata inviata tramite l'endpoint chat come `demo_reader`. In modalità
ridotta ha restituito Boris come primo risultato, con titolo, file e percorso
identici al catalogo. Dopo la localizzazione del segmento, l'intervallo
mostrato è 01:03–01:10 (63.080–70.880 s), riferito al segmento 48 del DB.
La pagina della conversazione risponde HTTP 200 e mostra `01:03`.
`demo_denied` ottiene zero risultati e riceve HTTP 404 tentando di aprire la
conversazione dell'altro utente.

**Limite del POC:** la run non ha planner/reasoner vLLM, quindi la chat è
sempre in modalità ridotta, segnalata nella UI, senza motivazioni generate.
La query restituisce anche altri intervalli meno pertinenti dello stesso video
(10 risultati complessivi); il primo è quello corretto. La qualità del ranking
e la copertura visiva restano lavori successivi.
