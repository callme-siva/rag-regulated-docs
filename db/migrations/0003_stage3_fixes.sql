-- Migration 0003: job retry time and applies_from

ALTER TABLE document_versions ADD COLUMN IF NOT EXISTS applies_from date;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS next_attempt_at timestamptz;
CREATE INDEX IF NOT EXISTS jobs_status_next_attempt ON jobs (status, next_attempt_at);
