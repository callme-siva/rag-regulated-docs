-- foundation schema (blueprint v1.1 data model).
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TYPE authority AS ENUM ('OFFICIAL', 'SYNTHETIC', 'MAPPING');  -- ADR-0010 order

CREATE TABLE documents (
    doc_id      text PRIMARY KEY,                 -- e.g. OFF-DORA, SYN-POL-OUT
    sector      text NOT NULL,
    title       text NOT NULL,
    authority   authority NOT NULL,
    language    text NOT NULL CHECK (language IN ('en', 'nl')),
    source_url  text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE document_versions (
    version_id      bigserial PRIMARY KEY,
    doc_id          text NOT NULL REFERENCES documents(doc_id),
    version_label   text NOT NULL,
    effective_from  date NOT NULL,
    effective_to    date,                         -- NULL = still in force
    content_sha256  text NOT NULL,
    allowed_roles   text[] NOT NULL DEFAULT '{}', -- empty = public within the app
    UNIQUE (doc_id, version_label),
    CHECK (effective_to IS NULL OR effective_to > effective_from)
);

CREATE TABLE chunks (
    chunk_id      text PRIMARY KEY,
    version_id    bigint NOT NULL REFERENCES document_versions(version_id) ON DELETE CASCADE,
    ordinal       int NOT NULL,
    heading_path  text[] NOT NULL DEFAULT '{}',   -- e.g. {Article 28, paragraph 8}
    content       text NOT NULL,
    embedding     vector(1024),
    tsv_en        tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    tsv_nl        tsvector GENERATED ALWAYS AS (to_tsvector('dutch', content)) STORED
);
CREATE INDEX chunks_embedding_hnsw ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunks_tsv_en ON chunks USING gin (tsv_en);
CREATE INDEX chunks_tsv_nl ON chunks USING gin (tsv_nl);
CREATE INDEX versions_effective ON document_versions (doc_id, effective_from, effective_to);

-- Ingestion queue (ADR-0005): workers claim with FOR UPDATE SKIP LOCKED.
CREATE TABLE jobs (
    job_id      bigserial PRIMARY KEY,
    kind        text NOT NULL,
    payload     jsonb NOT NULL,
    status      text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'done', 'failed')),
    attempts    int NOT NULL DEFAULT 0,
    last_error  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX jobs_queued ON jobs (created_at) WHERE status = 'queued';
