# InvestIQ backend

API e agente educacional do InvestIQ. Consulte o [README do projeto](../README.md) para instruções de execução.

O backend carrega `backend/.env` na inicialização, independentemente do diretório de execução; variáveis já definidas no processo têm precedência. Reinicie o backend após alterar o arquivo. Para BBAS3, configure `BRAPI_TOKEN` com acesso ao ativo; os símbolos gratuitos dependem do plano da BRAPI.

Ollama: `OLLAMA_NUM_CTX` (padrão 8192) define a janela de contexto e `OLLAMA_NUM_PREDICT` (padrão 4096) limita os tokens gerados por chamada. Janelas maiores exigem mais memória. Se o modelo atingir o limite, a API informa erro em vez de apresentar uma resposta truncada como completa.

Para acesso direto em clientes como o Postman, envie `POST /direct-chat` com `{"message": "O que é CDI?"}`. A API aguarda a resposta completa e retorna um único JSON com `message` e `chat_id`; envie esse `chat_id` em perguntas seguintes para continuar a conversa. A mensagem pode conter Markdown. Entradas inválidas retornam HTTP 422 e falhas de geração retornam HTTP 502 com um campo `detail`. O endpoint `/chat` continua disponível em NDJSON.

Para simular aportes mensais em um CDB atrelado ao CDI, informe o valor inicial, o aporte mensal, o percentual do CDI e o prazo. A simulação considera aportes ao fim de cada mês, inclusive no último mês, e resgate integral ao final; cada aporte é tratado como aplicação separada para estimar IR e IOF. O CDI diário consultado é mantido constante e os dias úteis são aproximados. A estimativa não confirma condições de emissão, liquidez ou carência e não garante o resultado futuro.
