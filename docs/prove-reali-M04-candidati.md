# Candidati per la prima prova reale M04

**Proposta confermata il 2026-10-08.** I quattro candidati iniziali sono stati
importati; vedi i [primi esiti](prove-reali-M04-esiti-2026-10-08.md). Nessuno
è ancora attivato o verificato integralmente sulla workstation. Registrare
ogni modello con revisione immutabile, checksum, licenza e profilo hardware
prima dell'uso. Non dedurre la VRAM necessaria dalla dimensione dei file:
misurarla durante le prove.

| Ruolo | Prima prova | Alternativa da confrontare | Accesso e licenza dichiarata |
|---|---|---|---|
| ASR multilingue | [Systran/faster-whisper-large-v3](https://huggingface.co/Systran/faster-whisper-large-v3) | [Systran/faster-whisper-medium](https://huggingface.co/Systran/faster-whisper-medium) se tempi o memoria richiedono un modello più piccolo | MIT, download pubblico nelle schede |
| Diarizzazione | [pyannote/speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) | Nessuna alternativa nella prima prova | CC-BY-4.0; accesso vincolato all'accettazione delle condizioni sulla pagina del modello |
| Embedding per parlato e descrizioni | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | Nessuna: è già la scelta iniziale per le colonne a 1024 dimensioni | MIT, download pubblico |
| Descrizioni visive e, se idoneo, chat | [Qwen/Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct) | [Qwen/Qwen3-VL-4B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct) solo se la qualità del 2B non basta e il profilo consente la prova | Apache-2.0 nelle schede, download pubblico |

La scelta di BGE-M3 e della dimensione degli embedding è già registrata nella
[decisione sulla ricerca](decisions/2026-09-30-ricerca-chat-runtime.md); cambiarla
richiederebbe migrazione e ricalcolo. La [lista dei modelli vLLM 0.27.0](https://docs.vllm.ai/en/v0.27.0/models/supported_models/)
include l'architettura Qwen3-VL. Questo indica una compatibilità da provare, non
certifica che il container locale produca gli output JSON richiesti o che il
modello entri nella VRAM disponibile.

## Ordine delle prove

1. Ottenere i file da repository e revisioni autorizzati; per pyannote
   l'accettazione delle condizioni di accesso spetta al titolare dell'account.
   Importare gli snapshot nel registro senza abilitarli automaticamente.
2. Verificare ogni modello da solo con gli adattatori del progetto; misurare
   VRAM, tempo e qualità sul campione, compresi VAD, voci anonime, descrizioni
   senza attribuzioni non sostenute e JSON strutturato via vLLM.
3. Eseguire la run `phased` con i quattro candidati iniziali. Confrontare ASR
   medium o VLM 4B soltanto se emerge una ragione misurabile; ogni combinazione
   usa una nuova run e un nuovo rapporto.
4. Tentare `coresident` solo con GPU riservata e dopo il riferimento `phased`,
   seguendo la [procedura di prova](prove-reali-M04.md). Registrare una verifica
   positiva soltanto dopo aver esaminato il picco VRAM e gli output.

La rosa è stata confermata e gli snapshot sono stati importati. Nessun nome
qui è fissato nel codice: il registro conserva le scelte effettive di ogni run.
