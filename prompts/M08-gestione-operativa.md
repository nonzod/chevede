# M08 — Gestione operativa e convivenza con la chat

**Obiettivo:** permettere la gestione quotidiana dall'admin.
**Dipende da:** M07.
**Riferimenti PDF:** Convivenza con la chat; Parametri da backend; Stato della pipeline (pp. 5–6, 16–19).

## Attività

**2026-10-08:** prima parte dei comandi operativi implementata insieme a M05:
sospensione, stop, ripresa e rilancio dei lotti; storico admin e permessi
superutente verificati. Suite complessiva 208 test passati. Restano tutte le
attività di convivenza chat/ingestione, stime e gestione completa indicate sotto.
Vedi [comandi admin](../docs/decisions/2026-10-08-comandi-admin-lotti.md).

- [ ] Completare modalità ingestione/servizio, finestra oraria, presenza utenti su PostgreSQL e ripresa dopo inattività.
- [ ] Sospendere solo tra unità, avviare il modello chat e riprendere dal punto raggiunto; supportare modello condiviso o separato secondo profilo.
- [ ] Dare priorità alla chat quando condivide vLLM; gestire `coresident` solo per combinazioni già misurate.
- [ ] Mostrare avanzamento, stima di fine, fase, sospensioni, errori e storico; aggiungere stop, rilancio delle unità fallite, confronto/pubblicazione run e correzioni tracciate.
- [ ] Completare export/import JSON di configurazioni, profili e registro e applicazione dei parametri nei tempi dichiarati, incluso il riavvio worker da admin.

## Domande da fare qui

Quali gruppi gestiscono archivi, correzioni e pubblicazione? Quale meccanismo autorizzato useremo per riavviare i worker dall'admin, mantenendo ristretto il proxy vLLM? Confermiamo orari e inattività alla luce delle misure?

## Completata quando

Sono verificati ingresso/uscita utenti, scambio modelli, finestra di servizio e ripresa senza perdita di lavoro. L'admin consente di ricostruire un errore e rilanciarlo; nuove correzioni restano tracciate e coerenti con gli indici.
