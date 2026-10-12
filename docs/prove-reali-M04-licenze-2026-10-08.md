# M04 — verifica documentale delle licenze

Verifica del 2026-10-09 sulle revisioni importate. Il campo `license` delle schede locali coincide con la licenza dichiarata dalle rispettive pagine Hugging Face. Le schede sono conservate in `models/candidates/<modello>/README.md`; i checksum delle directory sono nel [rapporto delle prove](prove-reali-M04-esiti-2026-10-08.md). Questa verifica documentale non equivale all'approvazione amministrativa della licenza per l'uso previsto dal committente.

| Record locale | Revisione | Licenza dichiarata e fonte della revisione | Scheda locale |
|---|---|---|---|
| 1 — BGE-M3 | `5617a9f61b028005a4858fdac845db406aefb181` | [MIT](https://huggingface.co/BAAI/bge-m3/tree/5617a9f61b028005a4858fdac845db406aefb181) | `license: mit` |
| 2 — faster-whisper-large-v3 | `edaa852ec7e145841d8ffdb056a99866b5f0a478` | [MIT](https://huggingface.co/Systran/faster-whisper-large-v3/tree/edaa852ec7e145841d8ffdb056a99866b5f0a478) | `license: mit` |
| 3 e 6 — Qwen3-VL-2B-Instruct | `89644892e4d85e24eaac8bacfd4f463576704203` | [Apache-2.0](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct/tree/89644892e4d85e24eaac8bacfd4f463576704203) | `license: apache-2.0` |
| 4 — speaker-diarization-community-1 | `3533c8cf8e369892e6b79ff1bf80f7b0286a54ee` | [CC-BY-4.0](https://huggingface.co/pyannote/speaker-diarization-community-1/tree/3533c8cf8e369892e6b79ff1bf80f7b0286a54ee) | `license: cc-by-4.0` |

La [scheda pyannote](https://huggingface.co/pyannote/speaker-diarization-community-1) richiede l'accettazione delle condizioni di accesso e la comunicazione dei dati di contatto. L'importazione già effettuata dimostra l'accesso tecnico, non documenta chi abbia accettato le condizioni né l'idoneità della licenza per il POC al cliente. Prima dell'attivazione serve la decisione del committente sull'uso previsto e la conferma nell'admin da parte del superutente autorizzato. Le quattro `ModelProfileValidation` restano senza approvazione licenza e con `enabled=false`.

Per un POC eseguito localmente, le schede non indicano un divieto generale di uso commerciale. Se invece si distribuiscono modelli o derivati al cliente, [MIT](https://opensource.org/license/mit/) richiede la conservazione degli avvisi di copyright e licenza; [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0) richiede copia della licenza, indicazione delle modifiche e conservazione degli avvisi applicabili; [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/deed.en) richiede attribuzione, collegamento alla licenza e indicazione delle modifiche. Questa è una sintesi operativa delle licenze dichiarate, non una verifica dei diritti sui video del campione.

**Decisione amministrativa necessaria:** il committente deve confermare che il POC userà i quattro modelli in locale per la dimostrazione al cliente, che i video del campione possono essere mostrati, e chi ha accettato le condizioni di accesso pyannote. Il superutente può allora registrare nell'admin l'avvenuta revisione licenza per i record 1, 2, 4 e 6. L'attivazione resta subordinata anche al benchmark e alla qualità della run; non deriva da questa nota.

**Controllo del registro, 2026-10-09:** per i record 1, 2, 4 e 6 sul profilo 1, `license_reviewed_at` è ancora assente. La corrispondenza documentale è verificata; il gate di approvazione amministrativa resta aperto. Nessuna azione di revisione o abilitazione è stata eseguita durante questo controllo.

**Aggiornamento 2026-10-12:** Nicola Tomassoni ha confermato di aver accettato
le condizioni di accesso pyannote e ha approvato l'uso locale dei modelli
1, 2 e 4 per la demo parlata dopo l'ascolto della clip Boris e la prova GPU
documentata nel [rapporto parlato](prove-reali-M04-parlato-2026-10-09.md).
I checksum locali dei tre modelli sono stati ricalcolati e coincidono con il
registro. La revisione e l'attivazione sul profilo 1 sono state registrate
dall'account superutente `admin` sotto questa autorizzazione. Il modello
visivo 6 non è stato approvato né abilitato.
