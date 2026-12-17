-- Existing jobs retain NULL; only new requests have a server-generated correlation ID.
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS trace_id text;
