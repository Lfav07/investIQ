# InvestIQ

[![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)](https://vite.dev/)
[![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white)](https://www.langchain.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langgraph&logoColor=white)](https://www.langchain.com/langgraph)
[![Ollama](https://img.shields.io/badge/Ollama-202020?style=for-the-badge&logo=ollama&logoColor=white)](https://ollama.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

![Home](images/image2.png)

**Entenda investimentos com um assistente educacional em português do Brasil.**

Pelo chat, tire dúvidas sobre **conceitos e riscos**, consulte **indicadores e
cotações** e simule **cenários de renda fixa**.

> [!NOTE]
> O InvestIQ tem finalidade educacional. Recomendações personalizadas,
> montagem de carteira, execução de ordens e previsões de preços ficam fora
> do escopo.

| O que você pode fazer | De onde vêm os dados |
| --- | --- |
| Perguntar “O que é diversificação de investimentos?” | Documentos locais em Markdown e PDF, com referências à página ou seção quando disponível. |
| Consultar Selic, CDI e IPCA | Séries do SGS do Banco Central. Os resultados incluem a data de referência e o horário da coleta. |
| Simular um CDB ou comparar alternativas de CDB e LCI | Simulações sem aportes usam o calculador da [FalaZuki](https://www.falazuki.com/), que deixa de fora o IOF de resgates antes de 30 dias. A simulação com aportes mensais e as comparações usam cálculo local com CDI constante. |
| Consultar cotações da B3, dos EUA, da China continental e da Europa | BRAPI, Twelve Data e Alpha Vantage, respectivamente. Alpha Vantage fornece fechamentos diários para os mercados cobertos. |

Na simulação com aportes mensais, cada aporte é tratado como uma aplicação
separada, no fim de cada mês, inclusive no último; o resgate ocorre ao final.
O cálculo pressupõe CDI diário constante e 21 dias úteis por mês, e estima IR
e IOF para cada aplicação. As condições reais podem variar.

![Chat](images/image.png)

## Executar o projeto

Use **Docker Compose** para subir a interface, a API e o banco juntos. Use a
**execução local** para desenvolver a interface e o backend, com o banco em
Compose ou instalado no computador. Em ambos os modos, o Ollama roda no
computador.

### Preparar o Ollama

Instale o Ollama e inicie o aplicativo ou execute `ollama serve` em um terminal
se o servidor ainda estiver parado. Em outro terminal, baixe os modelos padrão.

```sh
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
ollama list
```

Para rodar a API em Compose, o Ollama precisa aceitar conexões dos contêineres.
O endereço padrão usado pelo backend em Compose é
`http://host.docker.internal:11434`. Se o Ollama estiver escutando apenas no
loopback, configure `OLLAMA_HOST=0.0.0.0:11434` no ambiente do servidor antes de
iniciá-lo ou reiniciá-lo. No PowerShell, para iniciar manualmente depois de
encerrar a instância que estiver usando a porta:

```powershell
$env:OLLAMA_HOST = "0.0.0.0:11434"
ollama serve
```

Em Bash ou Zsh, o equivalente é `OLLAMA_HOST=0.0.0.0:11434 ollama serve`.

### Opção 1 · Docker Compose

Com Docker e Compose disponíveis e o Ollama em execução, rode na raiz do projeto:

```sh
docker compose up -d --build
docker compose exec backend python scripts/ingest.py
docker compose ps
```

Abra a [interface](http://127.0.0.1:3000) ou o
[Swagger da API](http://127.0.0.1:8000/docs). O Compose aguarda o PostgreSQL
ficar pronto antes de iniciar o backend. O banco usa o volume `postgres_data`.
A migração é aplicada na primeira inicialização do volume, e o segundo comando
indexa os documentos para habilitar a busca do assistente.

Para acompanhar a inicialização ou os erros, use
`docker compose logs -f backend`. Para parar os serviços, use
`docker compose stop`.

### Opção 2 · Frontend e backend locais

Instale Python 3.13, `uv` e Node.js 22 atualizado, com npm. Mantenha o Ollama
em execução e escolha uma das duas formas de preparar o banco.

**PostgreSQL via Compose.** Na raiz do projeto, suba apenas o banco e confira
se ele está pronto.

```sh
docker compose up -d postgres
docker compose exec postgres pg_isready -U postgres -d langgraph
```

O backend local usa a porta `5433` publicada pelo Compose. O banco é
inicializado com a migração quando o volume é criado.

**PostgreSQL instalado no computador.** Com PostgreSQL 17 em execução,
`pgvector` instalado no servidor e os clientes `createdb` e `psql`
disponíveis, crie um banco vazio e aplique a migração uma vez a partir
da raiz. O exemplo usa a porta `5432` e o usuário `postgres`. Use uma conta
com permissão para criar o banco e a extensão.

```sh
createdb -h localhost -p 5432 -U postgres langgraph
psql -h localhost -p 5432 -U postgres -d langgraph -v ON_ERROR_STOP=1 -f backend/scripts/migration.sql
```

Defina `DB_URI` no terminal que vai executar a ingestão e iniciar a API.
No PowerShell, por exemplo, use
`$env:DB_URI = "postgresql://postgres:SUA_SENHA@localhost:5432/langgraph"`,
substituindo a senha pela do seu banco. Em Bash ou Zsh, use
`export DB_URI="postgresql://postgres:SUA_SENHA@localhost:5432/langgraph"`.

**Backend.** A partir da raiz, instale as dependências e indexe o corpus.
No Windows, inicie o Uvicorn com o loop compatível com o driver assíncrono
do PostgreSQL.

```powershell
cd backend
uv sync --locked
uv run --locked python scripts/ingest.py
uv run --locked uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

No Linux e macOS, use `uv run --locked uvicorn investiq.api.main:app`
para iniciar a API.

**Frontend.** Em outro terminal, a partir da raiz:

```sh
cd frontend/investIQ
npm ci
npm run dev
```

Abra a [interface de desenvolvimento](http://localhost:5173). O Vite
encaminha `/chat` à API na porta `8000`. Se o Vite escolher outra porta,
abra a URL exibida no terminal.

### Endereços dos serviços

| Serviço | Frontend e backend locais | Aplicação via Compose |
| --- | --- | --- |
| Interface | `http://localhost:5173` | `http://127.0.0.1:3000` (Nginx na porta interna `80`) |
| API | `http://127.0.0.1:8000` | `http://127.0.0.1:8000` (na rede do Compose, `http://backend:8000`) |
| Swagger | `http://127.0.0.1:8000/docs` | `http://127.0.0.1:8000/docs` |
| PostgreSQL | `localhost:5433` via Compose ou `localhost:5432` no exemplo de instalação nativa | `localhost:5433` no computador e `postgres:5432` na rede do Compose |
| Ollama | `http://localhost:11434` | `http://host.docker.internal:11434` visto pelo backend |

### Configuração

Para a execução local, a API e a busca carregam `backend/.env`. A ingestão
local carrega o `.env` da raiz. Se alterar o banco, a URL do Ollama ou o
modelo de embeddings, exporte os valores no terminal para que API e ingestão
usem a mesma configuração. Variáveis do processo têm precedência sobre esses
arquivos. O Compose lê suas variáveis do ambiente ou do `.env` da raiz.

| Variável | Uso e padrão |
| --- | --- |
| `DB_URI` | Banco local da API e da ingestão. Padrão `postgresql://postgres:postgres@localhost:5433/langgraph`. |
| `COMPOSE_DB_URI` | URI usada pelo backend em Compose. Padrão `postgresql://postgres:postgres@postgres:5432/langgraph`. |
| `OLLAMA_BASE_URL` | URL do Ollama para a execução local. Padrão `http://localhost:11434`. |
| `COMPOSE_OLLAMA_BASE_URL` | URL do Ollama acessível ao contêiner. Padrão `http://host.docker.internal:11434`. |
| `OLLAMA_MODEL` | Modelo do chat. Padrão `qwen3.5:4b`. |
| `EMBEDDING_MODEL` | Modelo da ingestão e da busca. Padrão `nomic-embed-text`. O esquema espera vetores de 768 dimensões. |
| `BRAPI_TOKEN` | Chave para cotações da B3. Alguns símbolos podem ser consultados sem chave, conforme a cobertura do provedor. |
| `TWELVE_DATA_API_KEY` | Chave para cotações nos EUA. |
| `ALPHA_VANTAGE_API_KEY` | Chave para fechamentos na China continental e na Europa. |

As chaves de cotações são necessárias conforme o mercado consultado.
Mantenha as credenciais fora do Git. Os ajustes de contexto e geração do
Ollama estão no [README do backend](backend/README.md).

## Arquitetura e stack

```text
Interface React no navegador
  └─ Vite (local) ou Nginx (Compose) encaminha /chat à FastAPI
       └─ Agente LangChain / LangGraph
            ├─ Ollama (chat e embeddings)
            ├─ PostgreSQL + pgvector
            └─ APIs de indicadores, cotações e simulações

Markdown e PDF → script de ingestão → Ollama (embeddings) → PostgreSQL + pgvector
```

| Camada | Responsabilidade |
| --- | --- |
| [Frontend](frontend/investIQ/) | SPA em React e TypeScript. Vite serve o ambiente de desenvolvimento, e Nginx serve o build no Compose e encaminha `/chat`. TanStack Query gerencia o envio, e Zustand guarda o histórico visível no navegador. |
| [API](backend/src/investiq/api/) | FastAPI, Pydantic e Uvicorn em Python 3.13. Valida as mensagens, inicia o agente e oferece respostas em NDJSON ou JSON. |
| [Agente e ferramentas](backend/src/investiq/) | LangChain e LangGraph coordenam o modelo Ollama, a busca em documentos e as ferramentas financeiras. O agente retoma o contexto da conversa pelo `chat_id`. |
| [Dados](data/documents/) | PostgreSQL 17 guarda os checkpoints do LangGraph. A [ingestão](backend/scripts/ingest.py) divide o corpus em trechos e armazena os embeddings no pgvector. A busca recupera até seis trechos por similaridade, com metadados da fonte. |
| [GitHub Actions](.github/workflows/backend-ci.yml) | Em pushes, pull requests ou execução manual, o Backend CI sobe PostgreSQL com pgvector, instala as dependências travadas pelo `uv`, executa os testes e verifica `GET /`. Os comandos de frontend e os testes com Ollama podem ser executados localmente. |

Rode a ingestão novamente ao atualizar os documentos ou o modelo de embeddings.
O script reaproveita documentos inalterados e substitui os trechos dos que
mudaram. Se um arquivo indexado for removido do corpus, seus trechos precisam
ser removidos do banco separadamente. Veja os critérios de seleção na
[avaliação do corpus](data/documents/AVALIACAO-BASE.md). PDFs são selecionados
por página no [manifesto de revisão](backend/scripts/pdf_page_reviews.json),
com evidências em relatórios de revisão; os demais permanecem fora da ingestão.
Para indexar apenas uma fonte aprovada, execute em `backend/`:

```sh
uv run --locked python scripts/ingest.py --source CAMINHO_RELATIVO_A_DATA_DOCUMENTS
```

Consulte o [índice das fontes](docs/README.md) para conhecer suas limitações.

## Avaliação do agente

O InvestIQ possui um conjunto versionado de **15 perguntas** para acompanhar a
qualidade do agente em conceitos de investimentos, fontes, indicadores,
simulações, cotações e pedidos fora do escopo. Cada caso define ferramentas,
fatos esperados e critérios de aprovação. As execuções usam a API
`/direct-chat` e registram respostas e evidências para comparação.

A avaliação orientou melhorias na apresentação de fontes, na fidelidade dos
resultados financeiros e no tratamento de pedidos personalizados. A execução
mais recente, com `qwen3.5:4b`, aprovou **15 de 15 casos**; os cálculos de
CDB e LCI também foram conferidos em testes controlados com referência
independente. Na Q13, o critério foi atualizado para aceitar a cotação
identificada como `last_quote_at`, sem classificá-la como fechamento diário.

- [Perguntas](evals/questions.md) e [critérios de avaliação](evals/expected-answer.md).
- [Avaliação inicial](evals/runs/2026-11-27-result.md), [execução intermediária](evals/runs/2026-11-27-continuacao.md) e [resultado mais recente](evals/runs/2026-11-27-twelve-1718.md).
- [Teste numérico controlado](backend/tests/test_eval_controlled.py) e [dados das execuções](evals/runs/).

## API e testes

### Testar com a aplicação em execução

Abra o [Swagger](http://127.0.0.1:8000/docs) ou use o Postman com a URL base
`http://127.0.0.1:8000`.

| Método e rota | Resposta |
| --- | --- |
| `GET /` | HTTP 200 com `{"message":"Hello World"}`. Verifica se a API está acessível. |
| `POST /direct-chat` | JSON com `message` e `chat_id` após a geração. Falhas de geração retornam HTTP 502. |
| `POST /chat` | `application/x-ndjson`, um objeto JSON por linha. `start` e `done` carregam o `chat_id`. Entre eles, um `delta` traz a resposta final no campo `message`. Em caso de falha durante a geração, o stream termina com `error` e uma `message`. |

1. Envie `{"message":"O que é diversificação de investimentos?"}` para
   `POST /direct-chat`.
2. Copie o `chat_id` retornado e inclua-o no próximo JSON, junto com uma
   pergunta como “Como isso afeta o risco?”. O mesmo UUID funciona nas duas
   rotas. Omitir o UUID inicia outra conversa.
3. Envie uma mensagem em branco ou um `chat_id` malformado e confirme o
   HTTP 422. O limite da mensagem é de 10.000 caracteres após remover os
   espaços das extremidades.
4. Na interface, envie a pergunta, confira a resposta e faça uma pergunta de
   acompanhamento. Recarregue a página e abra a conversa pelo histórico.

### Testes automatizados

No diretório `backend/`:

```sh
uv run --locked python -m unittest discover -s tests
```

No diretório `frontend/investIQ/`, após `npm ci`:

```sh
npm test
npm run lint
npm run build
```

Para inspecionar os trechos recuperados e a resposta do agente com o Ollama
e o banco indexado em execução, rode no diretório `backend/`:

```sh
uv run --locked python -m investiq.rag.retrieval "O que é diversificação de investimentos?"
uv run --locked python -m investiq.agent.agent "O que é diversificação de investimentos?"
```
