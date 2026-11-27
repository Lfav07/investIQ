# InvestIQ

Assistente educacional para investidores brasileiros, com API FastAPI, modelo
Ollama, histórico de conversas no PostgreSQL e busca vetorial em documentos locais.

## Executar localmente

Instale Python 3.13, `uv`, Docker Desktop e Ollama. Na raiz do projeto:

```powershell
docker compose up -d postgres
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
cd backend
uv sync --locked
uv run --locked python scripts/ingest.py
uv run --locked uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

No Linux ou macOS, inicie a API com `uv run --locked uvicorn investiq.api.main:app`.
As configurações opcionais em variáveis de ambiente ou `.env` são
`OLLAMA_BASE_URL` (padrão `http://localhost:11434`), `OLLAMA_MODEL`
(`qwen3.5:4b`), `EMBEDDING_MODEL` (`nomic-embed-text`) e `DB_URI`
(`postgresql://postgres:postgres@localhost:5433/langgraph`).

Em `http://127.0.0.1:8000/docs`, envie uma mensagem a `POST /chat`. A resposta
inclui um `chat_id` UUID; reutilize-o para continuar a conversa. `GET /` é um
endpoint simples de verificação. Mensagens vazias e UUIDs inválidos retornam 422.

## Executar com Docker Compose

Com Docker Desktop e Ollama em execução no computador, baixe os modelos
`ollama pull qwen3.5:4b` e `ollama pull nomic-embed-text`, e execute:

```powershell
docker compose up -d --build
docker compose exec backend python scripts/ingest.py
```

A interface fica em `http://127.0.0.1:3000` e a API em `http://127.0.0.1:8000/docs`; PostgreSQL continua disponível
na porta 5433 do computador e mantém os dados no volume `postgres_data`. O
backend aguarda o banco estar pronto. A migração do corpus é aplicada somente
na criação de um volume novo. A ingestão é uma etapa explícita e requer Ollama
acessível pelo contêiner.

Por padrão, o contêiner acessa Ollama em `http://host.docker.internal:11434`.
Configure Ollama para aceitar conexões vindas do Docker e, se necessário, defina
`COMPOSE_OLLAMA_BASE_URL` com um endereço acessível ao contêiner. Para um banco
externo, use `COMPOSE_DB_URI`; `DB_URI` e `OLLAMA_BASE_URL` continuam sendo usados
na execução local fora do Compose. As variáveis de modelos e chaves das ferramentas
descritas abaixo podem ser definidas no ambiente ou no `.env` local. A interface
encaminha as requisições de chat para o backend pela rede do Compose.

## Ferramentas financeiras

O agente registra ferramentas financeiras assíncronas para indicadores, simulação e cotações. As consultas ao SGS do Banco Central
usam JSON, filtram os últimos 90 dias até a data atual em Brasília e mantêm os
resultados em cache por uma hora por processo. Os retornos incluem `source`,
`fetched_at`, data de referência e unidade. Falhas retornam um campo `error`.

| Tool | Requisição externa | Resposta |
| --- | --- | --- |
| `get_selic_rate` | GET SGS 432 | Meta Selic em % ao ano |
| `get_cdi_rate` | GET SGS 12 | CDI em % ao dia útil |
| `get_ipca` | GET SGS 433 | Variação IPCA em % no mês |
| `simulate_cdb` | POST FalaZuki `/v1/calc/investment-return`: `principal`, `annual_rate`, `months`, `type=cdb` | Resultado, memória de cálculo, premissas e ressalvas do fornecedor |
| `simulate_cdb_cdi` | GET SGS 12 e POST FalaZuki | Consulta o CDI diário e calcula a taxa anual equivalente para o percentual contratado |
| `compare_cdb_lci` | GET SGS 12 | Compara resultados de CDB e LCI para pessoa física, com cálculo local e CDI constante |

Na simulação, `annual_rate` é a taxa efetiva anual hipotética do CDB em
porcentagem, não o percentual do CDI. Para CDB atrelado ao CDI, `simulate_cdb_cdi`
aplica o percentual à taxa diária e a capitaliza em 252 dias úteis, assumindo o CDI
constante. Dados com mais de sete dias são recusados.
No comparativo, a aplicação começa na data da consulta, o vencimento usa meses
de calendário e a capitalização aproxima 21 dias úteis por mês. Não verifica a
disponibilidade ou o prazo mínimo da LCI. As fontes e a data de verificação das
regras tributárias e de garantia são apresentadas na resposta.
O fornecedor não inclui IOF nos resgates antes de 30 dias. A simulação é uma
estimativa, não uma garantia. A API FalaZuki solicita atribuição a
[FalaZuki](https://www.falazuki.com/).

## Busca no corpus

O agente também utiliza `search_investment_documents` para recuperar até seis
trechos por distância cosseno no pgvector, filtrados pelo modelo de embedding
configurado. A ferramenta retorna o conteúdo, metadados e a referência ao arquivo
e à página ou seção disponível. O prompt orienta o agente a citar os trechos e
informar quando faltam evidências. Para inspecionar a busca e a resposta do agente,
com Ollama e o banco indexado em execução:

```powershell
uv run --locked python -m investiq.rag.retrieval "O que é diversificação de investimentos?"
uv run --locked python -m investiq.agent.agent "O que é diversificação de investimentos?"
```

Execute os testes com `uv run --locked python -m unittest discover -s tests -v`.


## Cotações de ações

As tools consultam BRAPI para B3 (`BRAPI_TOKEN`, opcional para os símbolos de
teste gratuitos), Twelve Data para EUA (`TWELVE_DATA_API_KEY`) e Alpha Vantage
para China continental e Europa (`ALPHA_VANTAGE_API_KEY`). Configure as chaves
no ambiente ou no `.env` local, sem versioná-las. A cobertura, os limites e a
defasagem dependem do plano; Alpha Vantage retorna fechamento diário. Hong Kong
e ADRs não estão cobertos pela tool chinesa. Confirme com os fornecedores e
bolsas os direitos de exibição antes de disponibilizar os dados em produção.
As ferramentas `get_stock_quote`, `get_us_stock_quote`, `get_china_stock` e
`get_european_stock_quote` pesquisam ativos e consultam cotações. Quando houver
ambiguidade, escolha entre os candidatos antes da consulta. Os resultados informam
a fonte e o horário de coleta, além da data ou horário de referência e possíveis
limitações; a defasagem da cotação dos EUA não é confirmada. A busca chinesa
exige o ticker completo com sufixo `SHH` ou `SHZ` para consultar o fechamento.

## Corpus ingestion

Run `docker compose up -d postgres` to start PostgreSQL with pgvector. On a fresh volume, Compose automatically runs `scripts/migration.sql`; initialization scripts do not rerun on existing volumes. Set `DB_URI`, `OLLAMA_BASE_URL`, and `EMBEDDING_MODEL` as needed. The default embedding model is `nomic-embed-text` (768 dimensions); run `ollama pull nomic-embed-text` and use the same model when querying. Retrieval automatically prefixes Nomic queries with `search_query: `. Run `uv run --locked python scripts/ingest.py`.

The script processes Markdown sections and PDF pages recursively, skipping the assessment and the Tesouro FAQ flagged for review. For the reviewed glossary, it skips the cover, contents and graphical back cover, and removes repeated headers. It rejects unreadable pages. Changed documents are replaced transactionally and unchanged documents are skipped. Deleted or newly excluded files are not removed automatically from the database. Review source dates and content before relying on indexed material.
