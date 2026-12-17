"""Bounded demo-only readiness/health probe, not a capacity benchmark."""
import argparse
import concurrent.futures
import json
import statistics
import time
import urllib.request

BASE="http://127.0.0.1:8000"

def fetch(path):
    start=time.monotonic()
    try:
        with urllib.request.urlopen(BASE+path,timeout=15) as response:
            response.read()
            ok=response.status==200
    except Exception:ok=False
    return ok,round((time.monotonic()-start)*1000,2)

def run(count,concurrency,path):
    with urllib.request.urlopen(BASE+"/health",timeout=10) as r:
        if not json.load(r)["demo"]:raise SystemExit("Load probe is restricted to DEMO_MODE=true.")
    start=time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
        results=list(pool.map(fetch,[path]*count))
    durations=sorted(ms for ok,ms in results)
    return {"requests":count,"concurrency":concurrency,"path":path,
            "successful":sum(ok for ok,_ in results),"errors":sum(not ok for ok,_ in results),
            "p50_ms":round(statistics.median(durations),2),"p95_ms":durations[max(0,(95*len(durations)+99)//100-1)],
            "elapsed_seconds":round(time.monotonic()-start,3)}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--requests",type=int,default=50)
    p.add_argument("--concurrency",type=int,default=5)
    p.add_argument("--path",choices=("/health","/ready"),default="/ready")
    args=p.parse_args()
    if not 1<=args.requests<=500 or not 1<=args.concurrency<=20:p.error("Use 1–500 requests and 1–20 workers.")
    report=run(args.requests,args.concurrency,args.path)
    print(json.dumps(report,indent=2))
    raise SystemExit(1 if report["errors"] else 0)
