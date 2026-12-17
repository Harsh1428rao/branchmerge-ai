"""Conversation lifecycle operations for the PostgreSQL workspace."""
import hashlib
import json
from fastapi import HTTPException
from knowledge import conflict_pairs

# Shared gate for ordinary writes; exclusive gate for archive/restore/delete.
# Always acquire this before locking individual chat or artifact rows.
WORKSPACE_LOCK = 830031

def lifecycle_lock(c, exclusive=False):
    function = "pg_advisory_xact_lock" if exclusive else "pg_advisory_xact_lock_shared"
    c.execute(f"SELECT {function}(%s)", (WORKSPACE_LOCK,))

def require_active(row):
    if row.get("archived_at") is not None:
        raise HTTPException(409, "This conversation is archived. Restore it before making changes.")
    return row

def subtree(c, root_id):
    rows = c.execute("""
        WITH RECURSIVE descendants AS (
            SELECT id, parent_id, title, archived_at, workspace_id, 0 AS depth
            FROM chats WHERE id = %s
            UNION ALL
            SELECT ch.id, ch.parent_id, ch.title, ch.archived_at, ch.workspace_id, d.depth + 1
            FROM chats ch JOIN descendants d ON ch.parent_id = d.id AND ch.workspace_id IS NOT DISTINCT FROM d.workspace_id
        )
        SELECT * FROM descendants ORDER BY depth, id
    """, (root_id,)).fetchall()
    if not rows:
        raise HTTPException(404, "Conversation not found")
    return rows

def impact(c, root_id):
    rows = subtree(c, root_id)
    ids = [r["id"] for r in rows]
    message_count = c.execute(
        "SELECT count(*) AS n FROM messages WHERE chat_id = ANY(%s)", (ids,)
    ).fetchone()["n"]
    artifacts = c.execute("""
        SELECT id, parent_id, branch_id, status, stale, verification, revalidated_at, revision FROM artifacts
        WHERE parent_id = ANY(%s) OR branch_id = ANY(%s) ORDER BY id
    """, (ids, ids)).fetchall()
    # A preview token detects added/removed messages, branches and artifacts and
    # changes to titles, archive state, artifact approval/stale state.
    active_jobs = c.execute("SELECT id,status FROM generation_jobs WHERE chat_id=ANY(%s) AND status IN ('queued','running') ORDER BY id",(ids,)).fetchall()
    payload = {"chats": rows, "message_count": message_count, "artifacts": artifacts,"active_jobs":active_jobs}
    token = hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "root_id": root_id, "title": rows[0]["title"], "conversation_count": len(rows),
        "descendant_count": len(rows)-1, "message_count": message_count,
        "artifact_count": len(artifacts), "active_job_count":len(active_jobs),
        "merged_count": sum(a["status"] == "merged" for a in artifacts),
        "external_artifact_count": sum(a["parent_id"] not in ids for a in artifacts),
        "conversations": rows, "token": token,
    }

def validate_preview(plan, token):
    if plan["token"] != token:
        raise HTTPException(409, "The conversation changed since your preview. Close this dialog and review the latest deletion impact.")

def set_archived(c, root_id, archived):
    rows = subtree(c, root_id)
    if not archived and rows[0]["parent_id"] is not None:
        parent = c.execute("SELECT archived_at FROM chats WHERE id=%s", (rows[0]["parent_id"],)).fetchone()
        if parent and parent["archived_at"] is not None:
            raise HTTPException(409, "Restore the archived parent first.")
    ids = [r["id"] for r in rows]
    if archived:
        c.execute("UPDATE generation_jobs SET status='cancelled',finished_at=now(),lease_until=NULL,error='Conversation archived.' WHERE chat_id=ANY(%s) AND status IN ('queued','running')",(ids,))
        c.execute("UPDATE chats SET archived_at=COALESCE(archived_at, now()) WHERE id=ANY(%s)", (ids,))
    else:
        c.execute("UPDATE chats SET archived_at=NULL WHERE id=ANY(%s)", (ids,))
    return {"root_id": root_id, "archived": archived, "conversation_count": len(ids)}

def delete_subtree(c, plan):
    ids = [r["id"] for r in plan["conversations"]]
    external = c.execute("""
        SELECT DISTINCT parent_id FROM artifacts WHERE branch_id=ANY(%s) AND NOT(parent_id=ANY(%s))
    """, (ids, ids)).fetchall()
    c.execute("DELETE FROM artifacts WHERE parent_id=ANY(%s) OR branch_id=ANY(%s)", (ids, ids))
    c.execute("DELETE FROM messages WHERE chat_id=ANY(%s)", (ids,))
    # A single DELETE removes descendants and ancestors together; FK checks at statement end.
    c.execute("DELETE FROM chats WHERE id=ANY(%s)", (ids,))
    return [r["parent_id"] for r in external]

def conflict_ids(rows, words):
    return sorted({x for pair in conflict_pairs(rows,words) for x in (pair["first_id"],pair["second_id"])})

def refresh_conflicts(c, parent_id, words):
    rows = c.execute("SELECT id, problem, fix FROM artifacts WHERE parent_id=%s AND status='merged' AND NOT stale", (parent_id,)).fetchall()
    c.execute("UPDATE artifacts SET conflict=false WHERE parent_id=%s", (parent_id,))
    ids = conflict_ids(rows, words)
    if ids:
        c.execute("UPDATE artifacts SET conflict=true WHERE id=ANY(%s)", (ids,))
