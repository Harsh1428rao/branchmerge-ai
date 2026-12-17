"""Low-cardinality metrics and privacy-preserving JSON logs. Standard library only."""
import contextvars
import json
import logging
import math
import os
import re
import threading
import time
import uuid
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime,timezone

TRACE=contextvars.ContextVar("branchmerge_trace",default=None)
SAFE_TRACE=re.compile(r"[a-f0-9]{32}")
BUCKETS=(.01,.05,.1,.25,.5,1,2.5,5,10,30,60,120,300)
METHODS={"GET","POST","PUT","PATCH","DELETE","OPTIONS","HEAD"}
OUTCOMES={"success","error","cancelled","discarded","rate_limit","access_denied","transient","invalid","unknown"}
# Closed labels: route templates are supplied by the framework, never request paths.
SPECS={
    "http_requests_total":("counter",("method","route","status"),"Completed HTTP requests."),
    "http_request_duration_seconds":("histogram",("method","route"),"HTTP response duration including streaming."),
    "http_inflight":("gauge",(),"HTTP requests currently executing."),
    "provider_attempts_total":("counter",("provider","mode","outcome"),"Observed upstream attempts, including failures."),
    "provider_attempt_duration_seconds":("histogram",("provider","mode"),"Duration of upstream attempt, including streaming."),
    "provider_fallbacks_total":("counter",("provider",),"Fallback attempts started."),
    "stream_outcomes_total":("counter",("operation","outcome"),"Application-level streaming completion or failure."),
    "worker_jobs_total":("counter",("outcome",),"Worker processing outcomes, not a durable job ledger."),
    "worker_job_duration_seconds":("histogram",("outcome",),"Worker processing duration."),
    "worker_heartbeat_timestamp_seconds":("gauge",(),"Unix time of last worker loop activity."),
    "queue_jobs":("gauge",("status",),"Global active job snapshot; do not sum across workers."),
    "queue_snapshot_timestamp_seconds":("gauge",(),"Unix time of last successful global queue snapshot."),
    "queue_oldest_queued_seconds":("gauge",(),"Age of oldest queued job at snapshot."),
    "dependency_ready":("gauge",("dependency",),"Most recent readiness check (1 healthy, 0 unhealthy)."),
    "cache_operations_total":("counter",("outcome",),"Embedding cache hit, miss, bypass or error."),
}
def trace_id():
    return TRACE.get()

def new_trace(value=None):
    return value if isinstance(value,str) and SAFE_TRACE.fullmatch(value) else uuid.uuid4().hex

class Registry:
    def __init__(self):
        self.lock=threading.Lock()
        self.data=defaultdict(dict)

    def add(self,name,labels=(),value=1):
        self._validate(name,labels,value,("counter","gauge"))
        kind=SPECS[name][0]
        if kind=="counter" and value<0:raise ValueError("Counter cannot decrease.")
        with self.lock:self.data[name][labels]=self.data[name].get(labels,0)+value

    def set(self,name,labels=(),value=0):
        self._validate(name,labels,value,("gauge",))
        with self.lock:self.data[name][labels]=value

    def observe(self,name,labels=(),value=0):
        self._validate(name,labels,value,("histogram",))
        if value<0:raise ValueError("Negative duration.")
        with self.lock:
            counts,total,n=self.data[name].get(labels,([0]*len(BUCKETS),0,0))
            for i,bound in enumerate(BUCKETS):
                if value<=bound:counts[i]+=1
            self.data[name][labels]=(counts,total+value,n+1)

    def _validate(self,name,labels,value,kinds):
        kind,keys,_=SPECS[name]
        if kind not in kinds or len(labels)!=len(keys) or not math.isfinite(value):
            raise ValueError("Invalid metric sample.")
        if any(not isinstance(label,str) or len(label)>200 for label in labels):
            raise ValueError("Invalid metric label.")

    def render(self):
        def label_text(keys,values):
            def escape(v):return v.replace("\\","\\\\").replace("\n","\\n").replace('"','\\"')
            return "{"+",".join(f'{k}="{escape(v)}"' for k,v in zip(keys,values))+"}" if keys else ""
        lines=[]
        with self.lock:
            for name,(kind,keys,help_text) in SPECS.items():
                full="branchmerge_"+name
                lines.extend([f"# HELP {full} {help_text}",f"# TYPE {full} {kind}"])
                for labels,value in sorted(self.data[name].items()):
                    suffix=label_text(keys,labels)
                    if kind=="histogram":
                        counts,total,n=value
                        for bound,count in zip(BUCKETS,counts):
                            lines.append(f"{full}_bucket{label_text((*keys,'le'),(*labels,str(bound)))} {count}")
                        lines.append(f"{full}_bucket{label_text((*keys,'le'),(*labels,'+Inf'))} {n}")
                        lines.extend([f"{full}_sum{suffix} {total}",f"{full}_count{suffix} {n}"])
                    else:lines.append(f"{full}{suffix} {value}")
        return "\n".join(lines)+"\n"

METRICS=Registry()
METRICS.set("http_inflight",value=0)

class SafeJSONFormatter(logging.Formatter):
    """Do not serialize arbitrary exception text or third-party log messages."""
    def format(self,record):
        result={"timestamp":datetime.fromtimestamp(record.created,timezone.utc).isoformat(),
                "level":record.levelname,"event":getattr(record,"bm_event","runtime_log")}
        for key in ("request_id","method","route","status","duration_ms","provider","mode","outcome","error_type"):
            value=getattr(record,"bm_"+key,None)
            if value is not None:result[key]=value
        if record.exc_info and "error_type" not in result:result["error_type"]=record.exc_info[0].__name__
        return json.dumps(result,separators=(",",":"),ensure_ascii=True)

LOGGER=logging.getLogger("branchmerge")

def event(name,level=logging.INFO,**fields):
    # Only internal fixed event names and sanitized fields are passed by callers.
    value=trace_id()
    if value:fields.setdefault("request_id",value)
    LOGGER.log(level,name,extra={"bm_event":name,**{"bm_"+k:v for k,v in fields.items()}})

def configure_logging():
    handler=logging.StreamHandler()
    handler.setFormatter(SafeJSONFormatter())
    logging.basicConfig(level=logging.INFO,handlers=[handler],force=True)
    for name in ("uvicorn","uvicorn.error","uvicorn.access"):
        logger=logging.getLogger(name);logger.handlers.clear();logger.propagate=True
    logging.getLogger("uvicorn.access").disabled=True
    # Avoid HTTP-client and model-download logs containing URLs or payloads.
    for name in ("httpx","httpcore","openai","huggingface_hub","sentence_transformers"):
        logging.getLogger(name).setLevel(logging.WARNING)

def status_class(status):
    return str(status//100)+"xx" if isinstance(status,int) and 100<=status<=599 else "unknown"

def route_template(scope):
    route=scope.get("route")
    path=getattr(route,"path",None)
    return path if isinstance(path,str) and path.startswith("/") and len(path)<=200 else "unmatched"

class RequestTelemetry:
    """Pure ASGI middleware, covering response body streaming and disconnects."""
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            await self.app(scope,receive,send);return
        request_id=new_trace()
        scope.setdefault("state",{})["request_id"]=request_id
        token=TRACE.set(request_id)
        start=time.monotonic();status=500
        method=scope.get("method")
        method=method if method in METHODS else "OTHER"
        METRICS.add("http_inflight")
        async def wrapped(message):
            nonlocal status
            if message["type"]=="http.response.start":
                status=message["status"]
                headers=[(k,v) for k,v in message.get("headers",[]) if k.lower()!=b"x-request-id"]
                headers.append((b"x-request-id",request_id.encode()))
                message={**message,"headers":headers}
            await send(message)
        try:await self.app(scope,receive,wrapped)
        except BaseException as exc:
            event("request_interrupted",logging.WARNING,error_type=type(exc).__name__)
            raise
        finally:
            elapsed=time.monotonic()-start
            route=route_template(scope)
            METRICS.add("http_requests_total",(method,route,status_class(status)))
            METRICS.observe("http_request_duration_seconds",(method,route),elapsed)
            METRICS.add("http_inflight",value=-1)
            event("http_request",method=method,route=route,status=status,duration_ms=round(elapsed*1000,2))
            TRACE.reset(token)

def start_metrics():
    port=int(os.getenv("METRICS_PORT","0"))
    if port==0:return None
    if not 1024<=port<=65535:raise RuntimeError("Invalid METRICS_PORT.")
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path!="/metrics":
                self.send_error(404);return
            body=METRICS.render().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type","text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError):pass
        def log_message(self,*args):pass
    class Server(ThreadingHTTPServer):
        daemon_threads=True
        def handle_error(self,request,client_address):
            event("metrics_connection_error",logging.WARNING)
    # Compose exposes this only within its network; host runs default to disabled.
    server=Server(("0.0.0.0",port),Handler)
    threading.Thread(target=server.serve_forever,name="metrics",daemon=True).start()
    return server

def stop_metrics(server):
    if server:
        server.shutdown();server.server_close()

def provider_outcome(exc):
    if getattr(exc,"status_code",None)==429:return "rate_limit"
    if getattr(exc,"retryable",False):return "transient"
    return getattr(exc,"category","invalid") if getattr(exc,"category","invalid") in OUTCOMES else "unknown"

def observe_provider(provider,mode,outcome,elapsed):
    METRICS.add("provider_attempts_total",(provider,mode,outcome))
    METRICS.observe("provider_attempt_duration_seconds",(provider,mode),elapsed)
    event("provider_attempt",provider=provider,mode=mode,outcome=outcome,duration_ms=round(elapsed*1000,2))
