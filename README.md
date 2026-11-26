# InvestIQ

## Run the API on Windows

Use a Selector event loop for the async PostgreSQL checkpointer.

```powershell
uv run uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

## Ferramentas financeiras

O agente registra quatro tools assíncronas. As consultas ao SGS do Banco Central
usam JSON, filtram os últimos 90 dias até a data atual em Brasília e mantêm os
resultados em cache por uma hora por processo. Os retornos incluem `source`,
`fetched_at`, data de referência e unidade. Falhas retornam um campo `error`.

| Tool | Requisição externa | Resposta |
| --- | --- | --- |
| `get_selic_rate` | GET SGS 432 | Meta Selic em % ao ano |
| `get_cdi_rate` | GET SGS 12 | CDI em % ao dia útil |
| `get_ipca` | GET SGS 433 | Variação IPCA em % no mês |
| `simulate_cdb` | POST FalaZuki `/v1/calc/investment-return`: `principal`, `annual_rate`, `months`, `type=cdb` | Resultado, memória de cálculo, premissas e ressalvas do fornecedor |

Na simulação, `annual_rate` é a taxa efetiva anual hipotética do CDB em
porcentagem, não o percentual do CDI; a tool não converte CDI em taxa do CDB.
O fornecedor não inclui IOF nos resgates antes de 30 dias. A simulação é uma
estimativa, não uma garantia. A API FalaZuki solicita atribuição a
[FalaZuki](https://www.falazuki.com/). A busca RAG será integrada separadamente.

Execute os testes com `uv run python -m unittest discover -s tests -v`.

## Cotações de ações

As tools consultam BRAPI para B3 (`BRAPI_TOKEN`, opcional para os símbolos de
teste gratuitos), Twelve Data para EUA (`TWELVE_DATA_API_KEY`) e Alpha Vantage
para China continental e Europa (`ALPHA_VANTAGE_API_KEY`). Configure as chaves
no ambiente ou no `.env` local, sem versioná-las. A cobertura, os limites e a
defasagem dependem do plano; Alpha Vantage retorna fechamento diário. Hong Kong
e ADRs não estão cobertos pela tool chinesa. Confirme com os fornecedores e
bolsas os direitos de exibição antes de disponibilizar os dados em produção.
Quando houver mais de um papel ou mercado possível, escolha o símbolo adequado.

## Corpus ingestion

Run `docker compose up -d postgres` to start PostgreSQL with pgvector. On a fresh volume, Compose automatically runs `scripts/migration.sql`; initialization scripts do not rerun on existing volumes. Set `DB_URI`, `OLLAMA_BASE_URL`, and `EMBEDDING_MODEL` as needed. The default embedding model is `nomic-embed-text` (768 dimensions); run `ollama pull nomic-embed-text` and use the same model when querying, prefixing Nomic queries with `search_query: `. Run `uv run python scripts/ingest.py`.

The script processes Markdown sections and PDF pages recursively, skipping the assessment and the Tesouro FAQ flagged for review. For the reviewed glossary, it skips the cover, contents and graphical back cover, and removes repeated headers. It rejects unreadable pages. Changed documents are replaced transactionally and unchanged documents are skipped. Deleted or newly excluded files are not removed automatically from the database. Review source dates and content before relying on indexed material.
