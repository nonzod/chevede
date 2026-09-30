# Client vLLM strutturato

**Data:** 2026-09-30.

**Decisione:** usare il client HTTP della libreria standard Python per
`/v1/chat/completions`, senza aggiungere un SDK. `response_format` contiene
il JSON schema Pydantic; il contenuto ricevuto viene nuovamente validato
in modalità strict. I JPEG sono trasmessi come data URL, senza URL remoti
o percorsi degli archivi. Il trasporto è sostituibile nei test.

**Configurazione:** modello e prompt vengono dai riferimenti immutabili
della run. Temperatura (`vllm_generation_temperature`, default 0.0) e limite
token (`vllm_generation_max_tokens`, default 1024) sono parametri versionati
con effetto dal prossimo lotto. Il timeout esistente viene riletto a ogni
richiesta. `vllm_api_base_url` è un parametro operativo, letto quando viene
costruito il client: costruirlo all'inizio di ciascuna unità per recepire
gli aggiornamenti. Gli snapshot precedenti privi dei parametri generativi
non sono adatti a una nuova inferenza; creare una nuova run.

**Errori:** output incompleto, JSON invalido, schema non rispettato, rifiuti
e tool call falliscono senza retry. Errori di rete, timeout e HTTP
408/429/500/502/503/504 sono classificati come transitori; sarà il
controllore a gestire tentativi e backoff. Il client non ritenta da solo.
Non segue redirect e non usa proxy HTTP d'ambiente.

**Stato:** primo componente M04 verificabile con fake. Avvio/stop del server
tramite proxy Docker, adattatori ASR/diarizzazione/embedding, ciclo GPU e
prove reali restano da implementare. Il client non certifica il contenuto
semantico delle descrizioni: occorrono prompt versionati appropriati e
valutazione sui casi. Non è ancora collegato a una pipeline GPU eseguibile.

Riferimenti: [output strutturati vLLM](https://docs.vllm.ai/en/latest/features/structured_outputs/)
e [input multimodali](https://docs.vllm.ai/en/latest/features/multimodal_inputs/).
