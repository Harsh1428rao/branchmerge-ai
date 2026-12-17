# BranchMerge AI v1.0.0-rc.1

A local AI workspace for branching conversations, resolving side questions, reviewing summaries, merging knowledge, and retrieving it selectively in future parent-chat turns.

Stack: React/Vite, FastAPI, Groq or OpenAI (OpenAI-compatible SDK), local Sentence Transformers, PostgreSQL with pgvector, Docker Compose.

## Run a fresh install

```bash
cp .env.example .env
# Generate JWT_SECRET and set it in .env before starting:
python3 -c 'import secrets; print(secrets.token_hex(32))'
docker compose up -d --build
```

Demo mode uses simulated chat and summary drafts. For Groq, set DEMO_MODE=false, AI_PROVIDER=groq, GROQ_API_KEY to your own key, CHAT_MODEL to your available chat model (the existing default is openai/gpt-oss-20b), LOCAL_EMBEDDINGS=true. Keep keys out of source control. Recreate both API and worker after env changes.

Frontend: http://localhost:5173 • Interactive API docs: http://localhost:8000/docs.

Existing v0.5/v0.6 users: follow UPGRADE.md to preserve the existing database, then sign in with your existing account. For pre-v0.5 unowned data, see the archived authentication guide. Never copy .env.example over an existing .env. Initial build downloads CPU PyTorch and the MiniLM model.

## Architecture

Immutable fork points inherit messages through the selected message. Approved artifacts store a structured summary and provenance. Local 384-dimensional embeddings plus lexical ranking retrieve scoped, merged, non-stale knowledge. Streaming uses SSE. The lifecycle provides archive/restore, preview-confirmed subtree deletion and stale-artifact revalidation. v0.4.0 adds revision history, exact source-message references, safe knowledge supersession, follow-up retrieval and usage estimates.

v0.5.0 added local JWT cookie authentication, revocable sessions, password hashing, single-owner workspaces and scoped API access. It is still a local MVP, not production-secure authentication. No independent verification or complete historical redaction. Cancellation may not stop an upstream call immediately. Retrieval and conflict thresholds are heuristic and require evaluation.

See UPGRADE.md for migration, test procedures, new endpoints and limitations.

## v0.6.0 — Scaling

PostgreSQL background jobs, a separate worker, scoped Redis embedding cache, bounded connection pools, idempotency, workspace generation admission quotas and a jobs/performance dashboard. Live streaming remains available. Follow UPGRADE.md for the new settings and manual/automated tests. The token budget is soft; production deployment still requires independent security and load testing.

## v0.7.0 — Team collaboration

Personal workspaces remain private; create shared teams, join with single-use email-targeted codes, manage five fixed roles, review saved artifact revisions, and inspect workspace activity. All scoped routes validate membership and mutations enforce roles server-side. See UPGRADE.md before upgrading. No email verification, per-chat ACL or real-time co-editing yet.

## v0.8.0 — AI intelligence and evaluation

Server-configured Groq/OpenAI model profiles; explicit opt-in transient fallback (never after visible streaming text); serialized input-byte budget; bounded extractive older-history compression; summary transcript budgeting; per-model success latency, tokens, price estimates; and reproducible local synthetic retrieval diagnostics. Read UPGRADE.md for setup, manual tests, limitations and privacy considerations. No external LLM calls are required for the built-in evaluation.

## v0.9.0 — Observability and release readiness

Versioned transactional PostgreSQL migrations, separate internal Prometheus endpoints, a provisioned 14-panel Grafana dashboard and alert rules, structured privacy-preserving request logs, background trace correlation, readiness checks, bounded demo integration/load probes and GitHub Actions CI. A separate Caddy HTTPS/static deployment template is provided; it is not production-certified. See UPGRADE.md for local upgrade, optional monitoring, production assumptions and test commands.

## Phase 10 — v1.0 release candidate
Shared PostgreSQL auth attempts, password rotation with session revocation, GitHub Actions reusable CI and tag-triggered GHCR release, digest manifest, optional manually dispatched SSH deployment and pre-deployment database snapshot. See UPGRADE.md and CICD.md. No deployment target has been configured; use the local Compose stack for development. Public release hardening and recovery tests are still required.
