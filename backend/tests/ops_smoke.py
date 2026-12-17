"""Real DB/API/worker/metrics acceptance test. Demo mode only."""
import sys
import time
import urllib.request
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client,BASE,ORIGIN
from database import db
from migrate import run,discover
from observability import SAFE_TRACE

def run_smoke():
    client=Client();root=None
    assert client.request("/health")["demo"],"Run against DEMO_MODE=true."
    assert client.request("/ready")["database"] is True
    assert run()==run()==len(discover())
    client.request("/metrics",expected=404)
    with urllib.request.urlopen(BASE+"/ready",timeout=10) as r:
        assert SAFE_TRACE.fullmatch(r.headers["X-Request-ID"])
    try:
        client.register()
        root=client.request("/chats","POST",{"title":"Ops smoke"})["id"]
        job=client.request(f"/chats/{root}/jobs","POST",{"content":"Demo operations check","request_id":str(uuid.uuid4())},202)
        assert SAFE_TRACE.fullmatch(job["trace_id"])
        for _ in range(45):
            saved=client.request(f"/jobs/{job['id']}")
            if saved["status"] not in ("queued","running"):break
            time.sleep(1)
        assert saved["status"]=="succeeded",saved["status"]
        assert saved["trace_id"]==job["trace_id"]
        for host,metric in (("127.0.0.1","branchmerge_http_requests_total"),("worker","branchmerge_worker_jobs_total")):
            with urllib.request.urlopen(f"http://{host}:9100/metrics",timeout=5) as r:
                body=r.read().decode()
                assert metric in body
                assert client.email not in body
                assert "Demo operations check" not in body
        print("Operational smoke passed: readiness, repeatable migration, request/job correlation and isolated metrics.")
    finally:
        if root:
            plan=client.request(f"/chats/{root}/delete-impact")
            client.request(f"/chats/{root}/delete-tree","POST",{"token":plan["token"]})
        client.cleanup(db)

if __name__=="__main__":run_smoke()
