"""Single-job-per-process worker; scale replicas with PostgreSQL SKIP LOCKED."""
import logging
import signal
import time
from fastapi import HTTPException
from database import db,start_pool,stop_pool
from lifecycle import lifecycle_lock,require_active
import jobs
from quotas import account
from permissions import guard
from usage import record
from observability import METRICS, TRACE, new_trace, event, configure_logging, start_metrics, stop_metrics

log=logging.getLogger("branchmerge.worker")
stopping=False

def lock_chat(c,job):
    from main import chat
    scope=job["workspace_id"]
    guard(c,scope,job["requested_by"],"write")
    require_active(chat(c,job["chat_id"],scope))
    c.execute("SELECT id FROM chats WHERE id=%s AND workspace_id=%s FOR UPDATE",(job["chat_id"],scope))
    require_active(chat(c,job["chat_id"],scope))

def prepare(job):
    from main import history,retrieve
    from memory import retrieval_query
    from conversation import prompt_messages
    i,scope,q=job["chat_id"],job["workspace_id"],job["question"]
    with db() as c:
        lifecycle_lock(c)
        lock_chat(c,job)
        if not jobs.owns_claim(c,job):return None
        h=history(c,i,scope)
        messages,artifacts=prompt_messages(h,retrieve(c,i,retrieval_query(q,h),scope),q)
        return messages,artifacts,jobs.fingerprint(h),jobs.fingerprint(jobs.memory_snapshot(c,i,scope))

def persist(job,answer,sources,history_digest,memory_digest,counts,model_name,demo,result=None,input_bytes=None):
    from main import history,PROVIDER
    i,scope=job["chat_id"],job["workspace_id"]
    with db() as c:
        lifecycle_lock(c)
        lock_chat(c,job)
        if not jobs.owns_claim(c,job,lock=True):return False
        # Reject stale context rather than append an answer based on an old conversation
        # or withdrawn/replaced branch knowledge. Parent row lock guards memory updates.
        if (jobs.fingerprint(history(c,i,scope))!=history_digest or
            jobs.fingerprint(jobs.memory_snapshot(c,i,scope))!=memory_digest):
            jobs.fail(c,job,"Conversation or merged knowledge changed during generation. Submit again.")
            return False
        c.execute("INSERT INTO messages(chat_id,role,content,author_id) VALUES(%s,'user',%s,%s)",(i,job["question"],job["requested_by"]))
        mid=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'assistant',%s) RETURNING id",(i,answer)).fetchone()["id"]
        if not demo:
            from main import record_result
            record_result(c,i,"background",result,input_bytes=input_bytes)
        jobs.succeed(c,job,mid,sources,result)
    return True

def process(job):
    from main import DEMO,complete_model
    from conversation import input_size
    token=TRACE.set(new_trace(job.get("trace_id")))
    began=time.monotonic();outcome="discarded"
    try:
        prepared=prepare(job)
        if prepared is None:return
        messages,artifacts,hd,md=prepared
        counts=None;model_name="demo";result=None
        # No open transaction or held chat lock during the provider call.
        if DEMO:
            answer="DEMO: "+(" | ".join(f"[Artifact #{a['id']}] {a['fix']}" for a in artifacts) or "Simulated background response.")
        else:
            result=complete_model(messages,model_profile=job.get("model_profile","default"),allow_fallback=job.get("allow_fallback",False))
            answer,counts,model_name=result.content,result.counts,result.model
            # Account observed provider usage even when an answer is discarded due to cancellation.
            with db() as c:account(c,job["workspace_id"],counts)
        if persist(job,answer,[a["id"] for a in artifacts],hd,md,counts,model_name,DEMO,result,input_size(messages)):
            outcome="success"
    except HTTPException as exc:
        outcome="error"
        # Only sanitized application/provider messages; no prompt data or API keys.
        with db() as c:jobs.fail(c,job,str(exc.detail))
    except Exception as exc:
        outcome="error"
        event("worker_job_error",logging.ERROR,error_type=type(exc).__name__)
        with db() as c:jobs.fail(c,job,"Background generation failed. Check worker and provider status.")
    finally:
        elapsed=time.monotonic()-began
        METRICS.add("worker_jobs_total",(outcome,))
        METRICS.observe("worker_job_duration_seconds",(outcome,),elapsed)
        event("worker_job_finished",outcome=outcome,duration_ms=round(elapsed*1000,2))
        TRACE.reset(token)

def refresh_queue(c):
    row=c.execute("""SELECT count(*) FILTER(WHERE status='queued') AS queued,
        count(*) FILTER(WHERE status='running') AS running,
        COALESCE(EXTRACT(EPOCH FROM (now()-min(created_at) FILTER(WHERE status='queued'))),0) AS oldest
      FROM generation_jobs WHERE status IN ('queued','running')""").fetchone()
    for status in ("queued","running"):METRICS.set("queue_jobs",(status,),row[status])
    METRICS.set("queue_oldest_queued_seconds",value=max(0,float(row["oldest"])))
    METRICS.set("queue_snapshot_timestamp_seconds",value=time.time())

def stop(*_):
    global stopping
    stopping=True

def run():
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    start_pool()
    metrics_server=None;last_snapshot=0
    try:
        metrics_server=start_metrics()
        METRICS.set("worker_heartbeat_timestamp_seconds",value=time.time())
        event("worker_started")
        while not stopping:
            try:
                with db() as c:
                    job=jobs.claim(c)
                    if time.monotonic()-last_snapshot>=10:
                        refresh_queue(c)
                        last_snapshot=time.monotonic()
                METRICS.set("worker_heartbeat_timestamp_seconds",value=time.time())
                if job:process(job)
                else:time.sleep(1)
            except Exception as exc:
                event("worker_loop_error",logging.ERROR,error_type=type(exc).__name__)
                time.sleep(2)
    finally:
        stop_metrics(metrics_server)
        stop_pool()

if __name__=="__main__":
    configure_logging()
    run()
