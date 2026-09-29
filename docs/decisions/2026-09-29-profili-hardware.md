# Profili hardware persistenti

**Data:** 2026-09-29.

**Decisione:** rappresentare ogni GPU configurata come riga `HardwareGpu`
associata a un `HardwareProfile`. Un profilo può avere zero, una o più GPU;
un solo profilo è attivo per installazione. La strategia `phased` è il default
modificabile. I valori della postazione iniziale sono dati importabili da JSON,
non costanti operative.

**Motivo:** gli indici e la VRAM devono essere modificabili e verificabili nel
database. La relazione evita una struttura JSON con indici duplicati e permette
vincoli SQL di unicità e capacità positiva.

**Limite:** il valore iniziale di VRAM è dichiarato dal committente, non misurato
dal software. Attivazione di modelli e strategia `coresident` richiedono misure
reali del profilo nelle milestone successive.
