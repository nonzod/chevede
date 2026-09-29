# Catalogo iniziale dei parametri

**Data:** 2026-09-29

**Decisione:** i default operativi del documento tecnico sono definizioni installabili e idempotenti di `SystemSetting`. L'installazione aggiunge solo chiavi mancanti e non modifica i valori scelti dall'operatore. Ogni chiave indica tipo, validazione, effetto e influenza sui risultati; VAD resta obbligatorio.

**Motivo:** le soglie e le capacità devono essere dati modificabili e tracciati, senza costanti sparse nei worker. Le revisioni esistenti restano intatte quando si aggiorna il catalogo.

**Limite:** il catalogo copre i parametri di base necessari alle prossime milestone. Le impostazioni che richiedono uno schema più specifico, come una finestra oraria, saranno aggiunte insieme al relativo consumatore.
