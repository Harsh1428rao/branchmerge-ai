"""Best-effort Redis embedding cache. Never cache retrieved artifacts or authorization."""
import hashlib
import hmac
import json
import math
import os
from functools import lru_cache
from observability import METRICS

@lru_cache(maxsize=1)
def redis_client():
    url=os.getenv("REDIS_URL")
    if not url:return None
    try:
        import redis
        return redis.Redis.from_url(url, decode_responses=True,
                                    socket_connect_timeout=.3,socket_timeout=.3, retry_on_timeout=False)
    except Exception:return None

def cache_key(scope, model, text):
    # Scope and HMAC prevent sharing across workspaces and plaintext query keys.
    secret=os.getenv("JWT_SECRET","")
    if not scope or len(secret.encode())<32:return None
    content=json.dumps([str(scope),model,text],ensure_ascii=False).encode()
    digest=hmac.new(secret.encode(),content,hashlib.sha256).hexdigest()
    return "branchmerge:v06:embedding:"+digest

def valid_vector(raw):
    try:
        v=json.loads(raw)
        return isinstance(v,list) and len(v)==384 and all(type(x) in (int,float) and math.isfinite(x) for x in v)
    except (TypeError,ValueError,OverflowError):return False

def cached_embedding(scope,model,text,compute):
    key=cache_key(scope,model,text)
    cache=redis_client() if key else None
    if cache is not None:
        try:
            hit=cache.get(key)
            if hit and valid_vector(hit):
                METRICS.add("cache_operations_total",("hit",))
                return hit
            METRICS.add("cache_operations_total",("miss",))
        except Exception:METRICS.add("cache_operations_total",("error",))
    else:METRICS.add("cache_operations_total",("bypass",))
    value=compute(text)
    if cache is not None and value and valid_vector(value):
        try:cache.setex(key,max(1,min(3600,int(os.getenv("EMBED_CACHE_TTL","900")))),value)
        except Exception:METRICS.add("cache_operations_total",("write_error",))
    return value
