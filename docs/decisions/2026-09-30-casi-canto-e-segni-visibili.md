# Canto e segni visibili nei casi di valutazione

**Data:** 2026-09-30.

**Indicazioni del committente:**

- Caso 3: riconoscere il canto nell'audio; una trascrizione di parole cantate
  non soddisfa da sola il requisito. Il caso esclude musica senza cantante
  e canzoni riprodotte da radio o televisione.
- Caso 5: cercare una persona che dorme e appare agitata, descrivendo i segni
  visibili senza attribuire sogni o incubi. Tolleranza: ±2 minuti da 58:58.

**Conseguenze:** il caso 5 resta nel perimetro visivo. Il caso 3 è registrato
come requisito aggiuntivo da progettare: ASR con VAD e diarizzazione non
classificano il canto né distinguono la sua sorgente. Non dichiarare il caso
superato sulla base del testo trascritto o di un fotogramma. L'eventuale
estensione dell'architettura e le sue dipendenze richiedono una proposta
specifica e approvazione prima dell'implementazione. Lo sviluppo dei runtime
già previsti può proseguire indipendentemente.
