CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS chats(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,title text NOT NULL,parent_id bigint REFERENCES chats(id),fork_id bigint,created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS messages(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,chat_id bigint NOT NULL REFERENCES chats(id),role text NOT NULL CHECK(role IN ('user','assistant')),content text NOT NULL);
CREATE TABLE IF NOT EXISTS artifacts(id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,branch_id bigint NOT NULL REFERENCES chats(id),parent_id bigint NOT NULL REFERENCES chats(id),problem text NOT NULL,cause text NOT NULL,fix text NOT NULL,evidence text NOT NULL,verification text NOT NULL,status text NOT NULL DEFAULT 'draft',stale boolean DEFAULT false,conflict boolean DEFAULT false,embedding vector(1536),created_at timestamptz DEFAULT now());
CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat_id,id);
CREATE INDEX IF NOT EXISTS artifacts_parent ON artifacts(parent_id,status);
-- v0.2: separate vector column preserves legacy 1536-dimensional embeddings.
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS local_embedding vector(384);

-- v0.3.1: additive, repeatable migration. Existing rows remain active.
ALTER TABLE chats ADD COLUMN IF NOT EXISTS archived_at timestamptz;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS revalidated_at timestamptz;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS revalidation_note text;
CREATE INDEX IF NOT EXISTS chats_parent_idx ON chats(parent_id);
CREATE INDEX IF NOT EXISTS artifacts_branch_idx ON artifacts(branch_id);

-- v0.4.0: additive knowledge provenance, revision history, usage accounting.
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS source_message_ids bigint[] NOT NULL DEFAULT '{}';
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS supersedes_id bigint REFERENCES artifacts(id) ON DELETE SET NULL;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS superseded_by bigint REFERENCES artifacts(id) ON DELETE SET NULL;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS revision integer NOT NULL DEFAULT 1;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS updated_at timestamptz NOT NULL DEFAULT now();
CREATE TABLE IF NOT EXISTS artifact_revisions(
 artifact_id bigint NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
 revision integer NOT NULL,
 snapshot jsonb NOT NULL,
 recorded_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(artifact_id,revision)
);
CREATE INDEX IF NOT EXISTS artifacts_supersedes_idx ON artifacts(supersedes_id);
-- Version only substantive changes, not embedding backfill or derived conflict flags.
CREATE OR REPLACE FUNCTION artifact_revision_before() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(NEW) - ARRAY['embedding','local_embedding','conflict','revision','updated_at'])
    IS DISTINCT FROM
    (to_jsonb(OLD) - ARRAY['embedding','local_embedding','conflict','revision','updated_at']) THEN
    NEW.revision := OLD.revision + 1;
    NEW.updated_at := now();
 ELSE
    NEW.revision := OLD.revision;
    NEW.updated_at := OLD.updated_at;
 END IF;
 RETURN NEW;
END;
$$;
CREATE OR REPLACE FUNCTION artifact_revision_after() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP = 'INSERT' THEN
    INSERT INTO artifact_revisions(artifact_id,revision,snapshot)
    VALUES(NEW.id,NEW.revision,to_jsonb(NEW)-ARRAY['embedding','local_embedding','conflict']);
 ELSIF NEW.revision IS DISTINCT FROM OLD.revision THEN
    INSERT INTO artifact_revisions(artifact_id,revision,snapshot)
    VALUES(NEW.id,NEW.revision,to_jsonb(NEW)-ARRAY['embedding','local_embedding','conflict']);
 END IF;
 RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS artifact_revision_before_update ON artifacts;
CREATE TRIGGER artifact_revision_before_update BEFORE UPDATE ON artifacts
 FOR EACH ROW EXECUTE FUNCTION artifact_revision_before();
DROP TRIGGER IF EXISTS artifact_revision_after_write ON artifacts;
CREATE TRIGGER artifact_revision_after_write AFTER INSERT OR UPDATE ON artifacts
 FOR EACH ROW EXECUTE FUNCTION artifact_revision_after();
-- Existing records have a baseline, not invented pre-upgrade audit history.
INSERT INTO artifact_revisions(artifact_id,revision,snapshot)
 SELECT id,revision,to_jsonb(artifacts)-ARRAY['embedding','local_embedding','conflict'] FROM artifacts
 ON CONFLICT(artifact_id,revision) DO NOTHING;

CREATE TABLE IF NOT EXISTS generation_usage(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 chat_id bigint NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
 provider text NOT NULL, model text NOT NULL, operation text NOT NULL,
 prompt_tokens bigint, completion_tokens bigint, total_tokens bigint,
 estimated_usd numeric(22,10), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS generation_usage_chat_idx ON generation_usage(chat_id);

-- v0.5: existing chats remain quarantined (NULL workspace) until an operator claims them.
CREATE TABLE IF NOT EXISTS users(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 email text NOT NULL UNIQUE, password_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS workspaces(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 owner_id bigint NOT NULL UNIQUE REFERENCES users(id),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS auth_sessions(
 id uuid PRIMARY KEY, user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 expires_at timestamptz NOT NULL, revoked_at timestamptz
);
CREATE INDEX IF NOT EXISTS auth_sessions_user_idx ON auth_sessions(user_id,expires_at);
ALTER TABLE chats ADD COLUMN IF NOT EXISTS workspace_id bigint REFERENCES workspaces(id);
CREATE INDEX IF NOT EXISTS chats_workspace_idx ON chats(workspace_id,id);

-- Chat ownership cannot change after assignment. Parent and child must share ownership.
CREATE OR REPLACE FUNCTION guard_chat_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE w bigint;
BEGIN
 IF TG_OP='UPDATE' THEN
    IF OLD.workspace_id IS NOT NULL AND NEW.workspace_id IS DISTINCT FROM OLD.workspace_id THEN
       RAISE EXCEPTION 'Chat workspace is immutable';
    END IF;
 END IF;
 IF NEW.parent_id IS NOT NULL THEN
    SELECT workspace_id INTO w FROM chats WHERE id=NEW.parent_id;
    IF w IS DISTINCT FROM NEW.workspace_id THEN RAISE EXCEPTION 'Cross-workspace parent'; END IF;
 END IF;
 IF EXISTS(SELECT 1 FROM chats WHERE parent_id=NEW.id AND workspace_id IS DISTINCT FROM NEW.workspace_id) THEN
    RAISE EXCEPTION 'Cross-workspace child';
 END IF;
 RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS chat_owner_guard ON chats;
-- Deferred so the local claim transaction can assign an entire legacy tree atomically.
CREATE CONSTRAINT TRIGGER chat_owner_guard AFTER INSERT OR UPDATE ON chats
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION guard_chat_owner();

CREATE OR REPLACE FUNCTION guard_artifact_owner() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE bw bigint; pw bigint; direct_parent bigint; linked_parent bigint; linked_branch bigint;
BEGIN
 SELECT workspace_id,parent_id INTO bw,direct_parent FROM chats WHERE id=NEW.branch_id;
 SELECT workspace_id INTO pw FROM chats WHERE id=NEW.parent_id;
 IF bw IS DISTINCT FROM pw OR direct_parent IS DISTINCT FROM NEW.parent_id THEN
    RAISE EXCEPTION 'Artifact branch and parent must belong to the same tree';
 END IF;
 IF NEW.supersedes_id IS NOT NULL THEN
    SELECT parent_id,branch_id INTO linked_parent,linked_branch FROM artifacts WHERE id=NEW.supersedes_id;
    IF FOUND AND (linked_parent IS DISTINCT FROM NEW.parent_id OR linked_branch IS DISTINCT FROM NEW.branch_id) THEN
       RAISE EXCEPTION 'Invalid artifact replacement scope';
    END IF;
 END IF;
 IF NEW.superseded_by IS NOT NULL THEN
    SELECT parent_id,branch_id INTO linked_parent,linked_branch FROM artifacts WHERE id=NEW.superseded_by;
    IF FOUND AND (linked_parent IS DISTINCT FROM NEW.parent_id OR linked_branch IS DISTINCT FROM NEW.branch_id) THEN
       RAISE EXCEPTION 'Invalid artifact replacement scope';
    END IF;
 END IF;
 RETURN NEW;
END;
$$;
DROP TRIGGER IF EXISTS artifact_owner_guard ON artifacts;
CREATE TRIGGER artifact_owner_guard BEFORE INSERT OR UPDATE OF branch_id,parent_id,supersedes_id,superseded_by ON artifacts
 FOR EACH ROW EXECUTE FUNCTION guard_artifact_owner();

-- v0.6 durable workspace quota and generation queue. No existing conversations are changed.
CREATE TABLE IF NOT EXISTS generation_quota(
 workspace_id bigint NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 day date NOT NULL,
 requests bigint NOT NULL DEFAULT 0,
 minute_start timestamptz,
 minute_requests bigint NOT NULL DEFAULT 0,
 reported_tokens bigint NOT NULL DEFAULT 0,
 unknown_usage bigint NOT NULL DEFAULT 0,
 PRIMARY KEY(workspace_id,day)
);
CREATE TABLE IF NOT EXISTS generation_jobs(
 id uuid PRIMARY KEY,
 chat_id bigint NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
 request_id uuid NOT NULL,
 question text NOT NULL,
 status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','succeeded','failed','cancelled')),
 created_at timestamptz NOT NULL DEFAULT now(),
 started_at timestamptz,
 finished_at timestamptz,
 lease_until timestamptz,
 claim_token uuid,
 error text,
 source_ids bigint[] NOT NULL DEFAULT '{}',
 assistant_message_id bigint
);
CREATE UNIQUE INDEX IF NOT EXISTS generation_jobs_request ON generation_jobs(chat_id,request_id);
CREATE UNIQUE INDEX IF NOT EXISTS generation_jobs_one_active ON generation_jobs(chat_id) WHERE status IN ('queued','running');
CREATE INDEX IF NOT EXISTS generation_jobs_queue ON generation_jobs(created_at,id) WHERE status='queued';
CREATE INDEX IF NOT EXISTS generation_jobs_lease ON generation_jobs(lease_until) WHERE status='running';
CREATE INDEX IF NOT EXISTS generation_jobs_chat ON generation_jobs(chat_id,created_at DESC);
CREATE INDEX IF NOT EXISTS artifacts_active_parent_idx ON artifacts(parent_id,id DESC) WHERE status='merged' AND NOT stale;

-- v0.7: existing workspaces remain personal. Owners may create additional teams.
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'personal' CHECK(kind IN ('personal','team'));
ALTER TABLE workspaces ADD COLUMN IF NOT EXISTS name text NOT NULL DEFAULT 'Personal workspace';
ALTER TABLE workspaces DROP CONSTRAINT IF EXISTS workspaces_owner_id_key;
CREATE UNIQUE INDEX IF NOT EXISTS workspaces_one_personal_idx ON workspaces(owner_id) WHERE kind='personal';
CREATE INDEX IF NOT EXISTS workspaces_owner_idx ON workspaces(owner_id);
CREATE TABLE IF NOT EXISTS workspace_members(
 workspace_id bigint NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 user_id bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 role text NOT NULL CHECK(role IN ('admin','editor','reviewer','viewer')),
 joined_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(workspace_id,user_id)
);
CREATE INDEX IF NOT EXISTS workspace_members_user_idx ON workspace_members(user_id,workspace_id);
CREATE TABLE IF NOT EXISTS workspace_invites(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 workspace_id bigint NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 email text NOT NULL,
 role text NOT NULL CHECK(role IN ('admin','editor','reviewer','viewer')),
 token_hash text NOT NULL UNIQUE,
 created_by bigint REFERENCES users(id) ON DELETE SET NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 expires_at timestamptz NOT NULL,
 revoked_at timestamptz,
 accepted_at timestamptz,
 accepted_by bigint REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS workspace_invites_workspace_idx ON workspace_invites(workspace_id,email);
CREATE TABLE IF NOT EXISTS workspace_audit(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 workspace_id bigint NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
 actor_id bigint REFERENCES users(id) ON DELETE SET NULL,
 action text NOT NULL,
 target_type text NOT NULL,
 target_id text NOT NULL,
 detail jsonb NOT NULL DEFAULT '{}',
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS workspace_audit_order_idx ON workspace_audit(workspace_id,id DESC);
ALTER TABLE chats ADD COLUMN IF NOT EXISTS created_by bigint REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE messages ADD COLUMN IF NOT EXISTS author_id bigint REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS created_by bigint REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS reviewed_by bigint REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS requested_by bigint REFERENCES users(id) ON DELETE SET NULL;
-- Only known legacy personal job owners are backfilled. Historical authors are not guessed.
UPDATE generation_jobs j SET requested_by=w.owner_id FROM chats ch JOIN workspaces w ON w.id=ch.workspace_id
 WHERE j.chat_id=ch.id AND j.requested_by IS NULL AND w.kind='personal';

-- v0.8: additive model routing settings and observed success metrics.
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS model_profile text NOT NULL DEFAULT 'default' CHECK(model_profile IN ('default','groq','openai'));
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS allow_fallback boolean NOT NULL DEFAULT false;
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS actual_provider text;
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS actual_model text;
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS attempt_count integer;
ALTER TABLE generation_usage ADD COLUMN IF NOT EXISTS latency_ms integer;
ALTER TABLE generation_usage ADD COLUMN IF NOT EXISTS attempt_count integer;
ALTER TABLE generation_usage ADD COLUMN IF NOT EXISTS requested_profile text;
ALTER TABLE generation_usage ADD COLUMN IF NOT EXISTS input_bytes integer;

-- v0.9: request correlation
ALTER TABLE generation_jobs ADD COLUMN IF NOT EXISTS trace_id text;

-- v1.0 release candidate authentication rate limits
-- Shared authentication admission counters. HMAC identifiers, never raw email/IP.
CREATE TABLE IF NOT EXISTS auth_rate_limits(
 bucket_key text PRIMARY KEY,
 attempts integer NOT NULL CHECK(attempts>0),
 expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_rate_limits_expiry_idx ON auth_rate_limits(expires_at);
