# InvestIQ

## Run the API on Windows

Use a Selector event loop for the async PostgreSQL checkpointer.

```powershell
uv run uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

## Corpus ingestion

Run `docker compose up -d postgres` to start PostgreSQL with pgvector. On a fresh volume, Compose automatically runs `scripts/migration.sql`; initialization scripts do not rerun on existing volumes. Set `DB_URI`, `OLLAMA_BASE_URL`, and `EMBEDDING_MODEL` as needed. The default embedding model is `nomic-embed-text` (768 dimensions); run `ollama pull nomic-embed-text` and use the same model when querying, prefixing Nomic queries with `search_query: `. Run `uv run python scripts/ingest.py`.

The script processes Markdown sections and PDF pages recursively, skipping the assessment and two Tesouro documents flagged for review. For the reviewed glossary, it skips the cover, contents and graphical back cover, and removes repeated headers. It rejects unreadable pages. Changed documents are replaced transactionally and unchanged documents are skipped. Deleted or newly excluded files are not removed automatically from the database. Review source dates and content before relying on indexed material.
