# Roadmap operativa CHEVEDE

## Punto attuale

- **Ultimo aggiornamento:** 2026-09-29.
- **Fatto:** lettura dell'architettura, ricognizione del repository e roadmap aggiornata per sviluppo indipendente dall'hardware.
- **Stato del prodotto:** repository iniziale con documentazione; applicazione e infrastruttura ancora da sviluppare.
- **Milestone in corso:** nessuna.
- **Prossima azione:** avviare M00 e concordare campione e criteri funzionali di valutazione. Hardware iniziale già indicato: RTX 4070 Ti con 12 GB di VRAM.
- **Blocchi:** nessuno per la pianificazione; dati e accessi per le prove da concordare in M00.

## Fonti e perimetro

Fonte analizzata: [CHEVEDE_Architettura_tecnica_v1.pdf](../docs/CHEVEDE_Architettura_tecnica_v1.pdf), insieme ad [AGENTS.md](../AGENTS.md). Il percorso `docs/architettura-tecnica.pdf` citato in AGENTS.md non è presente: questa roadmap usa il PDF indicato nella richiesta, senza rinominare i documenti. Eventuali divergenze sostanziali vanno sottoposte al committente prima di implementare.

Le milestone definiscono risultati verificabili. Modelli, tarature e dettagli ancora aperti saranno decisi durante il lavoro, con domande dirette. I numeri del PDF sono default modificabili, non vincoli di capacità.

**Indirizzo concordato:** lo sviluppo è indipendente dall'hardware. La RTX 4070 Ti con 12 GB di VRAM è la prima macchina di prova, senza rappresentare il requisito minimo o il riferimento generale. Il software deve supportare anche hardware professionale e più GPU tramite profili e parametri. Le misure servono a tarare e validare una configurazione concreta; non decidono l'architettura e non sono una condizione per proseguire l'implementazione. Vedi [decisione sullo sviluppo indipendente dall'hardware](../docs/decisions/2026-09-29-sviluppo-indipendente-hardware.md).

## Avanzamento

Stati ammessi: **da iniziare**, **in corso**, **bloccata**, **completata**. Una milestone è completata solo quando i criteri indicati nel suo file sono verificati e le evidenze sono registrate qui.

| Milestone | Risultato | Dipende da | Stato |
|---|---|---|---|
| [M00](M00-perimetro-e-valutazione.md) | Campione e criteri di valutazione concordati | — | da iniziare |
| [M01](M01-fondazioni.md) | Applicazione, database e ambiente di sviluppo | M00 | da iniziare |
| [M02](M02-configurazione-e-modelli.md) | Configurazioni, registro modelli e run tracciabili | M01 | da iniziare |
| [M03](M03-inventario-e-preprocessing.md) | Video censiti e preparati in sicurezza | M02 | da iniziare |
| [M04](M04-adattatori-e-integrazione.md) | Adattatori e integrazione funzionale | M02 | da iniziare |
| [M05](M05-pipeline-gpu.md) | Lotti GPU affidabili e riprendibili | M03, M04 | da iniziare |
| [M06](M06-ricerca-ibrida.md) | Ricerca verificabile con permessi | M05 | da iniziare |
| [M07](M07-chat.md) | Chat persistente e modalità ridotta | M06 | da iniziare |
| [M08](M08-gestione-operativa.md) | Admin completo e convivenza chat/ingestione | M07 | da iniziare |
| [M09](M09-collaudo-e-rilascio.md) | Installazione recuperabile e collaudata | M08 | da iniziare |

M03 e M04 possono procedere indipendentemente dopo M02. L'integrazione automatica usa fake e non richiede benchmark GPU. Le prove sull'hardware disponibile accompagnano lo sviluppo e alimentano i profili. Health check, log e test accompagnano lo sviluppo fin da M01; M09 completa il collaudo operativo.

## Come usare questi file

1. Leggere AGENTS.md, questo indice, il file della milestone e le sezioni del PDF richiamate.
2. Affrontare una milestone alla volta, con modifiche piccole. Fare le domande necessarie quando diventano rilevanti, senza anticipare tutte le decisioni.
3. Aggiornare le checklist con attività realmente concluse. Registrare nuove decisioni architetturali in `docs/decisions/` con data, decisione e motivo.
4. A fine sessione aggiornare **Punto attuale**, tabella e registro qui sotto: cosa funziona, verifiche eseguite, eventuali blocchi e prossimo passo concreto.

### Regole comuni di completamento

- Parametri in `SystemSetting` o `HardwareProfile`, con default, validazione, storico ed effetto; configurazioni che cambiano i risultati versionate.
- Test automatici senza GPU o vLLM reali, con adattatori fake; verifiche pertinenti su idempotenza/ripresa, permessi, piani e RRF. Scenari con zero, una e più GPU configurate.
- Type hints, `ruff`, `mypy`, `pytest`; comandi effettivi documentati quando disponibili.
- Nessuna dipendenza aggiuntiva senza vantaggio misurabile e approvazione. Nessun componente escluso da AGENTS.md.

## Registro delle sessioni

| Data | Milestone | Fatto e verifiche | Ripresa |
|---|---|---|---|
| 2026-09-29 | Pianificazione | PDF letto; verificato repository iniziale; creata roadmap. Nessuna implementazione eseguita. | Iniziare M00. |
| 2026-09-29 | Revisione roadmap | Recepita l'indicazione del committente: sviluppo indipendente dall'hardware; M04 diventa integrazione funzionale, senza approvazione del proseguimento basata sui benchmark. RTX 4070 Ti 12 GB registrata come hardware iniziale. | Iniziare M00 dai requisiti funzionali. |

Per le prossime righe: aggiungere riferimenti a file, test o misure, domande rimaste aperte e primo passo della sessione successiva.
