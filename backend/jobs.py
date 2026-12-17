"""Durable background job state. PostgreSQL is authoritative; Redis is never a queue."""
import hashlib
import json
import uuid
from fastapi import HTTPException
from quotas import reserve, limits

ACTIVE=("queued","running")
LEASE_SECONDS=600
FIELDS="""j.id,j.chat_id,j.request_id,j.question,j.status,j.created_at,j.started_at,
          j.finished_at,j.error,j.source_ids,j.assistant_message_id,j.requested_by,
          j.model_profile,j.allow_fallback,j.actual_provider,j.actual_model,j.attempt_count,j.trace_id"""

def fingerprint(rows):
    return hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()

def memory_snapshot(c,chat_id,scope):
    return c.execute("""SELECT a.id,a.revision,a.status,a.stale,a.conflict
      FROM artifacts a JOIN chats b ON b.id=a.branch_id
      WHERE a.parent_id=%s AND b.workspace_id=%s AND a.status='merged' AND NOT a.stale
      ORDER BY a.id""",(chat_id,scope)).fetchall()

def expire(c,scope=None):
    if scope is None:
        where="";params=()
    else:
        where="AND EXISTS(SELECT 1 FROM chats ch WHERE ch.id=j.chat_id AND ch.workspace_id=%s)";params=(scope,)
    c.execute(f"""UPDATE generation_jobs j SET status='failed',finished_at=now(),lease_until=NULL,
      error='Worker lease expired. Submit a new request if needed.'
      WHERE status='running' AND lease_until<=now() {where}""",params)

def get(c,job_id,scope):
    row=c.execute(f"""SELECT {FIELDS} FROM generation_jobs j JOIN chats ch ON ch.id=j.chat_id
      WHERE j.id=%s AND ch.workspace_id=%s""",(job_id,scope)).fetchone()
    if not row:raise HTTPException(404,"Job not found.")
    return row

def list_jobs(c,scope,chat_id=None):
    return c.execute(f"""SELECT {FIELDS},ch.title FROM generation_jobs j JOIN chats ch ON ch.id=j.chat_id
      WHERE ch.workspace_id=%s AND (%s::bigint IS NULL OR j.chat_id=%s::bigint)
      ORDER BY j.created_at DESC,j.id DESC LIMIT 100""",(scope,chat_id,chat_id)).fetchall()

def assert_idle(c,chat_id):
    if c.execute("SELECT 1 FROM generation_jobs WHERE chat_id=%s AND status IN ('queued','running')",(chat_id,)).fetchone():
        raise HTTPException(409,"A background generation is active in this conversation. Wait or cancel it.")

def enqueue(c,chat_id,scope,question,request_id,requested_by=None,model_profile="default",allow_fallback=False,trace_id=None):
    """Caller holds lifecycle shared lock and owned chat row lock."""
    previous=c.execute(f"SELECT {FIELDS} FROM generation_jobs j WHERE j.chat_id=%s AND j.request_id=%s",(chat_id,request_id)).fetchone()
    if previous:
        if previous["question"]!=question or previous.get("model_profile","default")!=model_profile or previous.get("allow_fallback",False)!=allow_fallback or (requested_by is not None and previous.get("requested_by")!=requested_by):raise HTTPException(409,"Request ID was already used for different content.")
        return previous
    assert_idle(c,chat_id)
    # Serialize queue admissions across conversations in the same workspace.
    c.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE",(scope,))
    active=c.execute("""SELECT count(*) AS n FROM generation_jobs j JOIN chats ch ON ch.id=j.chat_id
      WHERE ch.workspace_id=%s AND j.status IN ('queued','running')""",(scope,)).fetchone()["n"]
    if active>=limits()["active_jobs"]:raise HTTPException(429,"Too many active background jobs in your workspace.")
    reserve(c,scope)
    jid=uuid.uuid4()
    c.execute("INSERT INTO generation_jobs(id,chat_id,request_id,question,requested_by,model_profile,allow_fallback,trace_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",(jid,chat_id,request_id,question,requested_by,model_profile,allow_fallback,trace_id))
    return get(c,jid,scope)

def cancel(c,job_id,scope):
    get(c,job_id,scope)
    c.execute("""UPDATE generation_jobs j SET status='cancelled',finished_at=now(),lease_until=NULL,error='Cancelled by user.'
      WHERE j.id=%s AND j.status IN ('queued','running')
      AND EXISTS(SELECT 1 FROM chats ch WHERE ch.id=j.chat_id AND ch.workspace_id=%s)""",(job_id,scope))
    return get(c,job_id,scope)

def claim(c):
    """Short atomic claim. Multiple workers use SKIP LOCKED and unique fencing tokens."""
    expire(c)
    token=uuid.uuid4()
    return c.execute("""WITH next_job AS (
      SELECT j.id FROM generation_jobs j JOIN chats ch ON ch.id=j.chat_id
      WHERE j.status='queued' AND ch.workspace_id IS NOT NULL
      ORDER BY j.created_at,j.id LIMIT 1 FOR UPDATE OF j SKIP LOCKED
    ) UPDATE generation_jobs j SET status='running',started_at=now(),
      lease_until=now()+(%s * interval '1 second'),claim_token=%s
      FROM next_job, chats ch WHERE j.id=next_job.id AND ch.id=j.chat_id
      RETURNING j.*,ch.workspace_id""",(LEASE_SECONDS,token)).fetchone()

def owns_claim(c,job,lock=False):
    return c.execute("""SELECT id FROM generation_jobs WHERE id=%s AND status='running'
      AND claim_token=%s AND lease_until>clock_timestamp()"""+(" FOR UPDATE" if lock else ""),
      (job["id"],job["claim_token"])).fetchone() is not None

def fail(c,job,message):
    c.execute("""UPDATE generation_jobs SET status='failed',finished_at=now(),lease_until=NULL,error=%s
      WHERE id=%s AND status='running' AND claim_token=%s""",(message[:500],job["id"],job["claim_token"]))

def succeed(c,job,message_id,sources,result=None):
    # Caller holds claim row lock; message inserts and state transition commit together.
    c.execute("""UPDATE generation_jobs SET status='succeeded',finished_at=now(),lease_until=NULL,
      assistant_message_id=%s,source_ids=%s,actual_provider=%s,actual_model=%s,attempt_count=%s WHERE id=%s AND status='running' AND claim_token=%s""",
      (message_id,sources,result.provider if result else None,result.model if result else None,result.attempts if result else None,job["id"],job["claim_token"]))

def metrics(c,scope):
    rows=c.execute("""SELECT j.status,count(*) AS n,
        avg(EXTRACT(EPOCH FROM (j.started_at-j.created_at))) AS avg_wait_seconds,
        avg(EXTRACT(EPOCH FROM (j.finished_at-j.started_at))) AS avg_run_seconds
      FROM generation_jobs j JOIN chats ch ON ch.id=j.chat_id WHERE ch.workspace_id=%s
      GROUP BY j.status""",(scope,)).fetchall()
    return rows
