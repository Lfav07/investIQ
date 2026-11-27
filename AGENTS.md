# InvestIQ agent guide



## Commits

The conventional commit format should be used in this project. with feat,refactor,chore,docs, etc.

<!-- postman-cli:installation:start -->

Postman CLI is installed on this device, and can be used for API Engineering work.

<!-- postman-cli:installation:end -->

## Product and scope

InvestIQ is an educational assistant for Brazilian investors. Keep user-facing chat in Brazilian Portuguese. Ground explanations in reliable sources, fetch current indicators through tools, and use deterministic code for financial calculations. Keep personalized recommendations, portfolio construction, trade execution, price forecasts, and guaranteed returns outside product scope. State when evidence is missing or stale, and make simulation assumptions explicit. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)

## Current implementation


| Path                                              | Responsibility                                                                                                                                                 |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/investiq/api/main.py`                        | FastAPI entry point. The lifespan opens the async PostgreSQL checkpointer, runs `setup()`, and stores one agent on `app.state`.                                |
| `src/investiq/api/schemas.py`                     | Pydantic request and response models for `POST /chat`.                                                                                                         |
| `src/investiq/agent/agent.py`                     | Configures Ollama and creates the LangChain agent with the LangGraph checkpointer.                                                                             |
| `src/investiq/tools/`                             | Async LangChain tools for corpus retrieval, public indicators, CDB simulations, and stock quotes. |
| `src/investiq/rag/retrieval.py`                    | Async pgvector search for corpus chunks and citation metadata. |
| `scripts/ingest.py`, `scripts/migration.sql`       | Index the local corpus and define the `rag.documents` and `rag.chunks` tables. |
| `data/documents/`                                 | Brazilian Portuguese Markdown and PDF source material. Read [the corpus assessment](data/documents/AVALIACAO-BASE.md) before selecting material for ingestion. |
| `pyproject.toml`, `uv.lock`, `docker-compose.yml` | Python package and dependency lock, plus the local PostgreSQL 17 service.                                                                                      |


`GET /` is a simple smoke endpoint. `POST /chat` accepts `message` and an optional UUID `chat_id` and returns `message` and `chat_id`. Omitting `chat_id` starts a new conversation. Reusing the returned ID continues the same LangGraph thread. Keep the async request flow, message validation, and thread identity intact when extending chat.

The agent calls Ollama and checkpoints conversations in PostgreSQL 17. It exposes tools for Selic, CDI, IPCA, CDB simulations, corpus search, and stock quotes for B3, the US, mainland China, and Europe. B3 uses BRAPI, the US uses Twelve Data, and mainland China and Europe use Alpha Vantage. The latter returns daily closes; quote tools report source, collection time, reference time or date, and provider limitations, and return candidates when the listing is ambiguous. CDB simulations currently delegate to the FalaZuki API using a hypothetical effective annual rate; the provider does not include IOF for redemptions before 30 days. The same PostgreSQL instance stores corpus embeddings with pgvector. Use the `src/investiq/` package layout for changes. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)

## Corpus ingestion

- `uv run --locked python scripts/ingest.py` indexes the Markdown and PDF files in `data/documents/`. It excludes `AVALIACAO-BASE.md` and `tesouro/duvidas.md`, skips the glossary PDF's front matter and back cover, and splits text into chunks of up to 1,200 characters within each heading or page.
- Ingestion uses a fingerprint of the source bytes, embedding model, and pipeline version to skip unchanged documents. Each replacement locks the document and updates its chunks in one transaction.
- `rag.chunks` stores chunk text, a `vector(768)` embedding, and JSON metadata with `source`, `chunk_id`, `embedding_model`, and a Markdown `section` or a PDF `page`. The Compose service applies the migration when it initializes a new database volume.
- Retrieval uses the same `EMBEDDING_MODEL` as ingestion. Ingestion adds `search_document: ` for the Nomic embedding model families, so their retrieval queries use `search_query: `. Use cosine distance in pgvector and keep the result limit fixed at six.

## Run locally

Use Python 3.13 and `uv` from the repository root. Start Docker Desktop and Ollama, then run the commands below. The Windows command selects the event loop required by the async PostgreSQL driver.

```powershell
uv sync --locked
docker compose up -d postgres
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
uv run --locked uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

On Linux or macOS, run `uv run --locked uvicorn investiq.api.main:app`. The API reads the following settings from the environment or an ignored `.env` file. Keep credentials local.


| Setting           | Local default                                             |
| ----------------- | --------------------------------------------------------- |
| `OLLAMA_BASE_URL` | `http://localhost:11434`                                  |
| `OLLAMA_MODEL`    | `qwen3.5:4b`                                              |
| `EMBEDDING_MODEL` | `nomic-embed-text`                                         |
| `DB_URI`          | `postgresql://postgres:postgres@localhost:5433/langgraph` |
| `BRAPI_TOKEN`     | Optional BRAPI token; anonymous access is limited by the provider |
| `TWELVE_DATA_API_KEY` | Required for US stock quotes |
| `ALPHA_VANTAGE_API_KEY` | Required for mainland China and European stock quotes |


## Implementing the planned MVP

- Preserve source, page or section, chunk identifier, collection date, and version where available. Verify the flagged Tesouro Direto FAQ and bank-product summaries against official sources before relying on them. [Corpus assessment](data/documents/AVALIACAO-BASE.md)
- Use official sources such as Banco Central, CVM, and Tesouro Direto. Cite the supporting passage for conceptual claims. Use dated tool results for current rates and prices, and verify effective dates for changing tax and product rules. Include `source` and `fetched_at` in typed financial tool outputs, preserve the indicator's reference date, and apply bounded cache lifetimes and tool timeouts. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)
- Keep calculations in deterministic code. For CDB simulations, report the rate assumption, gross return, applicable IR and IOF, and net result. Keep the agent flow to one LangGraph agent with bounded tool iterations. Hybrid search, reranking, frontend, and deployment belong to Phase 2 in the project plan. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)

## Verification

- Run `uv lock --check` after dependency changes. Run `docker compose config --services` after Compose changes.
- With Ollama and the indexed database running, use `uv run --locked python -m investiq.rag.retrieval "O que é diversificação de investimentos?"` to inspect ranked chunks and their metadata. Pass the same question to `uv run --locked python -m investiq.agent.agent` to inspect the tool result and the agent's answer.
- For chat changes, open `http://127.0.0.1:8000/docs`, submit a Portuguese message to `POST /chat`, and send a follow-up with the returned `chat_id`. Check that a blank message or malformed UUID yields HTTP 422. Use `GET /` for a basic smoke check once startup completes.
- Run `uv run --locked python -m unittest discover -s tests` for the financial and stock quote tools, including quote presentation and provider error handling. As RAG and tools land, verify citation accuracy, missing or stale sources, known calculation results and tax boundaries, combined retrieval and calculation, and the response to requests for personalized recommendations. The Notion MVP calls for a 20–30-question evaluation set with numeric checks. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)
