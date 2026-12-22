-- Migration 0002: ingestion enhancements

ALTER TABLE documents ADD COLUMN IF NOT EXISTS content_label text;

ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS publication_date date;
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS supersedes text;
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS status text NOT NULL DEFAULT 'READY'
    CHECK (status IN ('QUEUED', 'RUNNING', 'READY', 'FAILED_TRANSIENT', 'FAILED_PERMANENT'));
ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS failure_reason text;

ALTER TABLE chunks ADD COLUMN IF NOT EXISTS page int;
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS embedding_model text;

CREATE TABLE IF NOT EXISTS audit_log (
    log_id      bigserial PRIMARY KEY,
    event_type  text NOT NULL,
    doc_id      text,
    version_id  bigint,
    details     jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS audit_log_doc_id ON audit_log (doc_id);
CREATE INDEX IF NOT EXISTS audit_log_created_at ON audit_log (created_at);
