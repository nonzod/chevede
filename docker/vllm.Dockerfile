# La versione vLLM è distinta dal runtime Python/pyannote del worker GPU.
# Il modello e gli argomenti di avvio saranno generati dal registro in M02/M05.
FROM vllm/vllm-openai:v0.27.0

ENV HF_HUB_OFFLINE=1
