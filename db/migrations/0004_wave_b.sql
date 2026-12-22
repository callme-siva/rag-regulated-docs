-- Migration 0004: telecom and insurance. Defaults keep banking unchanged.

ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS kind text;
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS precedence int NOT NULL DEFAULT 0;
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS scope text[];          -- NULL = all areas
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS policy text;
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS incident text;         -- telecom bulletins
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS published timestamp;

-- Clause tags parsed from insurance documents: [clause|clausule ID, topic: X, effect: Y]
CREATE TABLE IF NOT EXISTS clauses (
    clause_id   text NOT NULL,
    version_id  bigint NOT NULL REFERENCES document_versions(version_id) ON DELETE CASCADE,
    chunk_id    text NOT NULL REFERENCES chunks(chunk_id) ON DELETE CASCADE,
    topic       text NOT NULL,
    effect      text NOT NULL CHECK (effect IN ('covered', 'excluded')),
    PRIMARY KEY (clause_id, version_id)
);
CREATE INDEX IF NOT EXISTS clauses_topic ON clauses (topic);
CREATE INDEX IF NOT EXISTS documents_sector ON documents (sector);
