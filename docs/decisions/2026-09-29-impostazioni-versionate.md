# Impostazioni tipizzate e revisioni

**Data:** 2026-09-29.

**Decisione:** `SystemSetting` conserva definizione e valore corrente; ogni
salvataggio che cambia il valore crea una riga `SystemSettingRevision` nella
stessa transazione. La definizione (tipo, default, validazione, effetto e
influenza sui risultati) resta immutabile dopo la creazione. L'admin registra
l'utente autore della modifica.

**Motivo:** le query operative leggono un valore corrente senza ricostruire lo
storico, mentre le revisioni permettono di verificare chi ha cambiato cosa e
quando. Il valore e il default sono validati con Pydantic prima del salvataggio.

**Passo successivo:** salvare snapshot e hash della configurazione usata dalle
run. La versione della singola impostazione non sostituisce l'hash globale.
