"""Atomic workspace admission limits; counts survive chat deletion."""
import os
from fastapi import HTTPException

DAY = "(now() AT TIME ZONE 'UTC')::date"
MINUTE = "date_trunc('minute',now())"

def limits():
    def setting(name, default):
        return max(1,int(os.getenv(name,str(default))))
    return {"requests_per_day":setting("GEN_REQUESTS_PER_DAY",200),
            "requests_per_minute":setting("GEN_REQUESTS_PER_MINUTE",20),
            "reported_tokens_per_day":setting("GEN_REPORTED_TOKENS_PER_DAY",500000),
            "active_jobs":setting("GEN_ACTIVE_JOBS",5)}

def rejection(row, lim):
    if row["requests"] >= lim["requests_per_day"]:
        return "Daily generation request limit reached. Try again tomorrow (UTC)."
    if row["minute_requests"] >= lim["requests_per_minute"]:
        return "Generation rate limit reached. Try again next minute."
    if row["reported_tokens"] >= lim["reported_tokens_per_day"]:
        return "Daily reported token budget reached. Try again tomorrow (UTC)."
    return None

def reserve(c, scope):
    """Must be called in the transaction that admits a request, before any model work."""
    c.execute(f"INSERT INTO generation_quota(workspace_id,day) VALUES(%s,{DAY}) ON CONFLICT DO NOTHING",(scope,))
    row=c.execute(f"""SELECT requests,reported_tokens,
        CASE WHEN minute_start={MINUTE} THEN minute_requests ELSE 0 END AS minute_requests
        FROM generation_quota WHERE workspace_id=%s AND day={DAY} FOR UPDATE""",(scope,)).fetchone()
    reason=rejection(row,limits())
    if reason:raise HTTPException(429,reason)
    c.execute(f"""UPDATE generation_quota SET requests=requests+1,
      minute_requests=CASE WHEN minute_start={MINUTE} THEN minute_requests+1 ELSE 1 END,
      minute_start={MINUTE} WHERE workspace_id=%s AND day={DAY}""",(scope,))

def account(c,scope,counts):
    """Completion accounting is based only on provider-reported totals."""
    total=counts[2] if counts else None
    c.execute(f"""INSERT INTO generation_quota(workspace_id,day,reported_tokens,unknown_usage)
      VALUES(%s,{DAY},%s,%s) ON CONFLICT(workspace_id,day) DO UPDATE SET
      reported_tokens=generation_quota.reported_tokens+EXCLUDED.reported_tokens,
      unknown_usage=generation_quota.unknown_usage+EXCLUDED.unknown_usage""",
      (scope,total or 0,int(total is None)))

def status(c,scope):
    row=c.execute(f"""SELECT requests,reported_tokens,unknown_usage,
      CASE WHEN minute_start={MINUTE} THEN minute_requests ELSE 0 END AS minute_requests
      FROM generation_quota WHERE workspace_id=%s AND day={DAY}""",(scope,)).fetchone()
    return {"limits":limits(),"today":row or {"requests":0,"reported_tokens":0,"unknown_usage":0,"minute_requests":0},
            "token_budget":"soft, provider-reported completed usage", "timezone":"UTC"}
