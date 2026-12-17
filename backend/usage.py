"""Provider-reported usage, with optional user-configured estimated prices."""
import os
import json
from decimal import Decimal, InvalidOperation

def value(obj,key):
    return obj.get(key) if isinstance(obj,dict) else getattr(obj,key,None)

def token_count(obj,key):
    n=value(obj,key)
    return n if isinstance(n,int) and not isinstance(n,bool) and n>=0 else None

def extract_usage(response):
    # OpenAI-compatible final chunks may expose usage directly or under x_groq.
    raw=value(response,"usage")
    if raw is None:
        raw=value(value(response,"x_groq"),"usage")
    if raw is None:return None
    p,t=token_count(raw,"prompt_tokens"),token_count(raw,"completion_tokens")
    total=token_count(raw,"total_tokens")
    if total is None and p is not None and t is not None:total=p+t
    return (p,t,total)

def estimate(provider, model, counts, env=None):
    env=os.environ if env is None else env
    # Rates must explicitly match both provider and model, to avoid mispricing another model.
    if not counts or counts[0] is None or counts[1] is None:return None
    try:
        rates=json.loads(env.get("MODEL_PRICES_JSON") or "{}")
        pair=rates.get(f"{provider}:{model}") if isinstance(rates,dict) else None
        if pair is None:
            if env.get("PRICE_PROVIDER","")!=provider or env.get("PRICE_MODEL","")!=model:return None
            pair=[env["PRICE_INPUT_USD_PER_1M"],env["PRICE_OUTPUT_USD_PER_1M"]]
        if not isinstance(pair,list) or len(pair)!=2:return None
        a,b=(Decimal(str(v)) for v in pair)
        if not a.is_finite() or not b.is_finite() or min(a,b)<0:return None
        result=(a*counts[0]+b*counts[1])/Decimal(1000000)
        if result>=Decimal("1000000000000"):return None
        return result.quantize(Decimal(".0000000001"))
    except (KeyError,InvalidOperation,ValueError,OverflowError):return None

def record(c, chat_id, provider, model, operation, counts, *, latency_ms=None, attempt_count=None, requested_profile=None, input_bytes=None):
    if provider=="demo":return
    counts=counts or (None,None,None)
    c.execute("""INSERT INTO generation_usage
     (chat_id,provider,model,operation,prompt_tokens,completion_tokens,total_tokens,estimated_usd,latency_ms,attempt_count,requested_profile,input_bytes)
     VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
     (chat_id,provider,model,operation,*counts,estimate(provider,model,counts),latency_ms,attempt_count,requested_profile,input_bytes))

def report(c,chat_id=None,*,workspace_id):
    return c.execute("""SELECT provider,model,count(*) AS requests,
       count(total_tokens) AS measured_requests,count(estimated_usd) AS priced_requests,
       sum(prompt_tokens) AS prompt_tokens,sum(completion_tokens) AS completion_tokens,
       sum(total_tokens) AS total_tokens,sum(estimated_usd) AS estimated_usd,
       avg(latency_ms) AS avg_latency_ms,count(*) FILTER(WHERE attempt_count>1) AS fallback_requests,
       avg(input_bytes) AS avg_input_bytes,count(latency_ms) AS latency_samples
       FROM generation_usage g JOIN chats ch ON ch.id=g.chat_id
       WHERE ch.workspace_id=%s AND (%s::bigint IS NULL OR g.chat_id=%s::bigint)
       GROUP BY provider,model ORDER BY provider,model""",(workspace_id,chat_id,chat_id)).fetchall()
