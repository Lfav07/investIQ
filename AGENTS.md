# InvestIQ agent guide

## Product and scope

InvestIQ is an educational assistant for Brazilian investors. Keep user-facing
chat in Brazilian Portuguese. Ground explanations in reliable sources, fetch
current indicators and quotes through tools, and use deterministic code for
financial calculations. Keep personalized recommendations, portfolio
construction, trade execution, price forecasts, and guaranteed returns outside
product scope. State when evidence is missing or stale and make simulation
assumptions explicit. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)

## Repository layout

| Path | Responsibility |
| --- | --- |
| `backend/src/investiq/api/` | FastAPI routes and Pydantic schemas. The app lifespan sets up the async PostgreSQL checkpointer and creates one agent on `app.state`. |
| `backend/src/investiq/agent/agent.py` | Configures Ollama, registers LangChain tools and presentation middleware, and creates the LangGraph agent. |
| `backend/src/investiq/tools/` | Async tools for corpus search, public indicators, CDB simulations including monthly contributions, CDB and LCI comparisons, and stock quotes. |
| `backend/src/investiq/rag/retrieval.py` | Async pgvector search and citation metadata. |
| `backend/scripts/` | `migration.sql` creates the RAG schema. `ingest.py` indexes the corpus. |
| `data/documents/` | Brazilian Portuguese Markdown and PDF sources. Read the [corpus assessment](data/documents/AVALIACAO-BASE.md) before selecting material for ingestion. |
| `frontend/investIQ/` | React and TypeScript app. `src/features/chat/` contains the NDJSON client, chat UI, Markdown renderer, and Zustand conversation state. Vite provides the local chat proxy and Nginx serves the Compose build. |
| `docker-compose.yml` | Runs frontend, backend, and PostgreSQL 17 with pgvector. Ollama runs on the host. |
| `.github/workflows/backend-ci.yml` | Runs on pushes, pull requests, and manual dispatch. Installs locked backend dependencies, runs unit tests, and starts the API against PostgreSQL to check `GET /`. |

Keep Python package changes under `backend/src/investiq/`. Install backend
dependencies with `uv sync --locked` from `backend/` and frontend dependencies
with `npm ci` from `frontend/investIQ/`.

## Chat contracts

- Both chat routes accept JSON with `message` and an optional UUID
  `chat_id`. Omitting the ID starts a new thread. Reusing the UUID continues
  the same LangGraph thread across either route. Blank messages, messages
  longer than 10,000 characters after trimming, and malformed UUIDs return
  HTTP 422.
- `POST /chat` is the browser route. It returns `application/x-ndjson` with
  `start`, one `delta` containing the final answer, and `done`. Generation
  failures emit `error` and end the stream. Preserve the async flow, event
  order, and chat identity. Keep intermediate model output and reasoning out
  of the visible answer.
- `POST /direct-chat` returns one JSON object with `message` and `chat_id`.
  Generation failures return HTTP 502 with `detail`.
- Vite and Nginx forward the browser's same-origin `/chat` requests to FastAPI.
  The browser stores the visible conversation history locally. PostgreSQL
  stores the agent's thread state.

The agent applies guards for personalized recommendations, simulation principal,
comparison equivalence, and missing quote evidence. Preserve these checks and
their tests when changing the agent or response handling.

## Financial tools

- Prefer official sources such as Banco Central, CVM, and Tesouro Direto.
  Cite supporting passages for conceptual claims. Preserve source, reference
  date or time, and `fetched_at` in typed tool outputs when applicable. Verify
  effective dates for changing tax and product rules. Use bounded cache
  lifetimes and request timeouts.
- Selic, CDI, and IPCA come from Banco Central's SGS. B3 quotes use BRAPI,
  US quotes use Twelve Data, and mainland China and European quotes use
  Alpha Vantage daily closes. Preserve provider limitations and return
  candidates when the listing is ambiguous.
- Single-deposit CDB simulations use a hypothetical effective annual rate
  and delegate to FalaZuki. The CDI-linked variant derives the annual rate from the dated
  daily CDI. FalaZuki leaves out IOF for redemptions before 30 days. Report
  the rate assumption, gross return, applicable IR and IOF, and net result.
  Identify any missing calculation. The registered `compare_investments`
  tool compares CDI-linked CDB and LCI alternatives locally with a constant
  CDI assumption. `simulate_cdb_contributions` also calculates locally: it
  uses a recent daily CDI held constant, assumes 21 business days per month,
  and estimates IR and IOF separately for each end-of-month contribution.
  The last contribution occurs at redemption and earns no return.
- Keep the flow to one LangGraph agent with bounded tool iterations. The
  MVP evaluation calls for 20–30 questions with numeric checks. Hybrid search,
  reranking, and deployment remain Phase 2 work in the project plan. [InvestIQ Core project in Notion](https://app.notion.com/p/41a4ca0b506180b8b252c16622410a7e)

## Corpus ingestion and retrieval

- Run `uv run --locked python scripts/ingest.py` from `backend/`. Ingestion
  excludes `AVALIACAO-BASE.md`, `tesouro/duvidas.md`, and
  `tesouro/titulos-bancarios.md`. Verify the flagged FAQ and bank-product
  summaries against official sources before relying on them. PDF pages are
  allowlisted in `backend/scripts/pdf_page_reviews.json`, with page evidence
  anchored in review reports under `docs/revisoes/`; unlisted PDFs and pages
  are excluded. The glossary also filters two misleading entries. Chunks stay
  within a heading or page and are limited to 1,200 characters. Use
  `--source` with a corpus-relative path to index one eligible source.
- Fingerprints include source bytes, the embedding model, and the pipeline
  version; PDF fingerprints also include the approved pages and review
  metadata. Skip unchanged documents and replace each changed document's
  chunks in one transaction under its document lock. Deleted or newly
  excluded files require separate cleanup if they were previously indexed.
- Preserve `source`, `chunk_id`, `embedding_model`, and `section` or `page`
  in chunk metadata, along with collection date and version where available.
  Use the same 768-dimensional embedding model for ingestion and retrieval.
  Nomic models use `search_document: ` for ingestion and `search_query: `
  for retrieval. Keep cosine distance and the six-result limit.

## Run and verify

Follow the [README](README.md) for setup, native PostgreSQL or Compose,
Ollama, ports, and API examples. Run Compose commands from the repository
root. The API and retrieval load `backend/.env`. Local ingestion and Compose
read the root `.env`. Export shared overrides in the shell to keep local
ingestion and retrieval on the same database and embedding model. Keep
credentials out of Git. Compose runs the corpus migration on a fresh database
volume, and indexing is a separate command.

- From `backend/`, run `uv run --locked python -m unittest discover -s tests`.
  After changing dependencies, run `uv lock --check`.
- From `frontend/investIQ/`, run `npm test`, `npm run lint`, and
  `npm run build`.
- After Compose changes, run `docker compose config --services` from the root.
- For chat changes, check `GET /`, send a Portuguese message and a follow-up
  with the returned UUID, and verify HTTP 422 for blank messages and malformed
  UUIDs. Use `/docs` or Postman for `/direct-chat`. Check the event sequence on
  `/chat` and the conversation history in the browser.
- With Ollama and the indexed database running, use
  `uv run --locked python -m investiq.rag.retrieval "O que é diversificação de investimentos?"`
  from `backend/` to inspect retrieved chunks and metadata. Run the same
  question with `uv run --locked python -m investiq.agent.agent` to inspect
  the tool result and answer.
- When changing retrieval or financial tools, check citation accuracy,
  missing or stale sources, known calculation results, tax boundaries,
  retrieval combined with calculation, and responses to requests for
  personalized recommendations.

## Commits

Use Conventional Commits, such as `feat`, `fix`, `refactor`, `docs`, and `chore`.

<!-- postman-cli:installation:start -->

Postman CLI is installed on this device, and can be used for API Engineering work.

<!-- postman-cli:installation:end -->
