# InvestIQ backend

API e agente educacional do InvestIQ. Consulte o [README do projeto](../README.md) para instruções de execução.

Ollama: `OLLAMA_NUM_CTX` (padrão 8192) define a janela de contexto e `OLLAMA_NUM_PREDICT` (padrão 4096) limita os tokens gerados por chamada. Janelas maiores exigem mais memória. Se o modelo atingir o limite, a API informa erro em vez de apresentar uma resposta truncada como completa.
