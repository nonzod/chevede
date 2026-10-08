# Prima prova phased non pubblicata — 2026-10-08

## Configurazione e copertura

- Codice iniziale: commit `cfa98df194a6a3f1689a49ade47d932263675675`.
- Profilo 1, GPU 0, modelli ASR 2, diarizzazione 4, embedding 1 e VLM 6.
- `PromptVersion` visivo 1, checksum `5e6eb5476fd749122fec63c37b4f736fad76aedfbc104e4f1fe1a05ef82996c2`.
- Run 4, `trial=true`, non pubblicata, snapshot `08112a4c3668ac49db32cf07f9c9adaee733326739ce466c20c7d40ed963e19d`.
- Run su nove video del campione (ID 1, 3–10). Preprocessing audio e scene completato per i sette clip brevi, ID 3–9. Il video 6 non ha traccia audio ed è stato correttamente saltato per quella fase. ID 1 e 10 non sono ancora preprocessati in questa run.
- Lotto 1: ID 3–9, durata sorgenti 365,297 s, eseguito isolato su GPU 0. Stato finale `with_errors`; la run resta `running` per consentire le prove successive.

Il rapporto completo con segmenti e descrizioni e il campionamento GPU sono in `.work/trials/run-4/report.json` e `.work/trials/run-4/gpu.csv` (locali, esclusi dal repository). Le trascrizioni possono contenere materiale del campione: non aggiungere questi file a Git.

## Esito misurato

| Misura | Risultato |
|---|---:|
| Durata lotto, comprese attese e avvio VLM | 179,676 s |
| Campioni GPU a 500 ms | 470 |
| Memoria GPU usata, primo campione / picco | 749 / 9723 MiB |
| Delta osservato rispetto al primo campione | 8974 MiB |
| ASR e fase audio completati | 7/7 video |
| Embedding trascrizioni completato | 7/7 video |
| Segmenti trascritti | 25 su 4 video |
| Scene preprocessate / descrizioni riuscite | 14 / 2 |
| Unità visive fallite | 7, tutte `invalid_structured_output` |

Il campionamento misura la memoria GPU totale, non la sola memoria del processo; il picco vale per questo lotto e profilo, senza certificare una capacità generale. Le due descrizioni riuscite sono entrambe sul video 8, ai minuti circa 0:00 e 0:12. Le cinque scene successive dello stesso video non sono state tentate dopo il suo errore. Gli altri sei video hanno fallito alla prima scena. Nessun embedding visivo o video indicizzato è stato completato.

I segmenti riportano voci anonime `Voce 1` e `Voce 2` dove attribuite. Due segmenti del video 7 non hanno voce assegnata. La correttezza della trascrizione e della diarizzazione non è ancora stata verificata all'ascolto. Una descrizione riuscita del video 8 ipotizza che la cabina visibile sia di un battello o di un veicolo: il fotogramma mostra una cabina, un tessuto colorato e il cielo, ma da solo non sostiene quel tipo di mezzo. Il vincolo qualitativo del prompt non è quindi soddisfatto.

## Diagnosi visiva e prossimo esperimento

Una richiesta diagnostica ripetuta sulla scena 1795, senza salvare dati nella run, ha restituito un corpo JSON incompleto seguito da spazi ripetuti fino a `max_tokens=1024`; vLLM ha risposto `finish_reason=length`. La validazione strict del client ha correttamente rifiutato la risposta. Il modello ha inoltre generato testo leggibile non verificato e un conteggio persone incoerente con la propria descrizione. Questa osservazione riguarda il modello 6, il prompt 1, lo schema e i parametri di questa prova; la causa specifica della ripetizione non è ancora stabilita.

Prima di un altro lotto, provare **senza alterare lo snapshot** un prompt visivo più conciso e una generazione con limite token valutato esplicitamente su pochi fotogrammi; controllare `finish_reason`, JSON strict, conteggio persone, testo leggibile e inferenze non sostenute. Versionare ogni variazione in un nuovo `PromptVersion` o `SystemSetting` e creare una nuova run `trial` non pubblicata. Verificare prima il lotto breve e poi preprocessare ID 1 e 10. Conservare modelli `enabled=false` e `benchmark_passed=false` finché qualità, licenze e profilo non saranno approvati; non pubblicare la run 4.
