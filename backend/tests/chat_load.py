"""Bounded concurrent demo generation probe, using disposable conversations."""
import argparse
import copy
import concurrent.futures
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client
from database import db

def run(count,concurrency):
    client=Client();roots=[]
    if not client.request("/health")["demo"]:raise SystemExit("Use DEMO_MODE=true for this probe.")
    try:
        client.register()
        for i in range(count):roots.append(client.request("/chats","POST",{"title":f"Disposable demo load {i}"})["id"])
        cookies=[copy.copy(c) for c in client.jar]
        def send(root):
            worker=Client()
            for cookie in cookies:worker.jar.set_cookie(copy.copy(cookie))
            start=time.monotonic()
            try:
                response=worker.request(f"/chats/{root}/send","POST",{"content":"Explain binary search in C++"})
                ok=len(response["messages"])==2
            except Exception:ok=False
            return ok,round((time.monotonic()-start)*1000,2)
        start=time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
            results=list(pool.map(send,roots))
        times=sorted(ms for _,ms in results)
        return {"requests":count,"concurrency":concurrency,"successful":sum(ok for ok,_ in results),
                "errors":sum(not ok for ok,_ in results),"p50_ms":round(statistics.median(times),2),
                "p95_ms":times[max(0,(95*len(times)+99)//100-1)],"elapsed_seconds":round(time.monotonic()-start,3)}
    finally:
        for root in roots:
            try:
                plan=client.request(f"/chats/{root}/delete-impact")
                client.request(f"/chats/{root}/delete-tree","POST",{"token":plan["token"]})
            except Exception:
                print("Fixture conversation retained: cleanup failed.",file=sys.stderr)
        client.cleanup(db)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--requests",type=int,default=8)
    parser.add_argument("--concurrency",type=int,default=4)
    args=parser.parse_args()
    if not 1<=args.requests<=10 or not 1<=args.concurrency<=5:parser.error("Use 1–10 requests and 1–5 workers.")
    result=run(args.requests,args.concurrency)
    print(json.dumps(result,indent=2))
    raise SystemExit(1 if result["errors"] else 0)
