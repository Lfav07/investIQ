BEGIN;

CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
CREATE SCHEMA rag;

CREATE TABLE rag.documents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL UNIQUE,
    fingerprint text NOT NULL
);

CREATE TABLE rag.chunks (
    document_id bigint NOT NULL REFERENCES rag.documents(id) ON DELETE CASCADE,
    position integer NOT NULL CHECK (position >= 0),
    content text NOT NULL,
    metadata jsonb NOT NULL,
    embedding public.vector(768) NOT NULL,
    PRIMARY KEY (document_id, position)
);

COMMIT;
