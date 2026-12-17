"""Atomic shared fixed-window auth admission. PostgreSQL is authoritative."""
import hashlib
import hmac
import json

WINDOW_SECONDS=300
IP_LIMIT=40
IDENTITY_LIMIT=10

def bucket(secret,kind,ip,identity=None):
    payload=json.dumps([kind,ip,identity],separators=(",",":"),ensure_ascii=False)
    return hmac.new(secret.encode(),payload.encode(),hashlib.sha256).hexdigest()

def charge(c,key,limit):
    row=c.execute("""INSERT INTO auth_rate_limits(bucket_key,attempts,expires_at)
       VALUES(%s,1,now()+(%s * interval '1 second'))
       ON CONFLICT(bucket_key) DO UPDATE SET
        attempts=CASE WHEN auth_rate_limits.expires_at<=now() THEN 1
                      ELSE LEAST(auth_rate_limits.attempts+1,%s) END,
        expires_at=CASE WHEN auth_rate_limits.expires_at<=now()
                        THEN now()+(%s * interval '1 second') ELSE auth_rate_limits.expires_at END
       RETURNING attempts""",(key,WINDOW_SECONDS,limit+1,WINDOW_SECONDS)).fetchone()
    return row["attempts"]<=limit

def admit(c,secret,kind,ip,identity):
    # Charge IP first so one source cannot create unbounded email buckets.
    allowed=charge(c,bucket(secret,kind,ip),IP_LIMIT)
    if allowed:allowed=charge(c,bucket(secret,kind,ip,identity),IDENTITY_LIMIT)
    # Bounded cleanup. Skip active row locks from other transactions.
    c.execute("""DELETE FROM auth_rate_limits WHERE bucket_key IN
      (SELECT bucket_key FROM auth_rate_limits WHERE expires_at<=now()
      ORDER BY expires_at LIMIT 100 FOR UPDATE SKIP LOCKED)""")
    return allowed
