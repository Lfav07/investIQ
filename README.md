# InvestIQ

## Run the API on Windows

Use a Selector event loop for the async PostgreSQL checkpointer.

```powershell
uv run uvicorn investiq.api.main:app --loop asyncio:SelectorEventLoop
```

## Corpus ingestion

Apply `scripts/migration.sql` once to PostgreSQL with the pgvector extension installed (the default Compose image does not include it). Set `DB_URI`, `OLLAMA_BASE_URL`, and `EMBEDDING_MODEL` as needed. Pull an Ollama embedding model producing exactly 1536 dimensions, and use that same model for querying. Run `uv run python scripts/ingest.py`.

The script processes Markdown sections and PDF pages recursively, skipping the assessment and the two Tesouro documents flagged for review. It rejects unreadable PDF pages; the bundled glossary currently extracts with invalid characters and needs a clean source. It replaces changed documents transactionally and skips unchanged documents. Deleted or newly excluded files are not removed automatically from the database. Review extraction, navigation, footers and source dates before relying on indexed content.
