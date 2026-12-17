"""Run against local Compose in DEMO_MODE=true. No paid calls.
Requires API + worker, registration enabled and default generous quotas.
"""
import sys
import time
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client
from database import db

def fixture_running(chat_id, expired=False):
    jid=uuid.uuid4();request_id=uuid.uuid4()
    interval="-1 minute" if expired else "5 minutes"
    with db() as c:
        c.execute("""INSERT INTO generation_jobs(id,chat_id,request_id,question,status,started_at,lease_until,claim_token)
            VALUES(%s,%s,%s,'fixture without provider call','running',now(),now()+%s::interval,%s)""",
            (jid,chat_id,request_id,interval,uuid.uuid4()))
    return str(jid)

def cleanup(client,chat_id):
    if chat_id:
        try:
            plan=client.request(f'/chats/{chat_id}/delete-impact')
            client.request(f'/chats/{chat_id}/delete-tree','POST',{'token':plan['token']})
        except Exception as exc:print("Fixture tree cleanup:",exc)
    client.cleanup(db)

def run():
    a,b,anon=Client(),Client(),Client()
    root=other=None
    try:
        if not anon.request('/health')['demo']:raise RuntimeError('Set DEMO_MODE=true and recreate api AND worker first.')
        anon.request('/jobs',expected=401)
        anon.request('/performance',expected=401)
        a.register();b.register()
        root=a.request('/chats','POST',{'title':'Scaling smoke'})['id']
        other=b.request('/chats','POST',{'title':'Other workspace'})['id']
        payload={'content':'Explain binary search in C++','request_id':str(uuid.uuid4())}
        job=a.request(f'/chats/{root}/jobs','POST',payload,202)
        jid=job['id']
        assert job['status'] in ('queued','running','succeeded')
        replay=a.request(f'/chats/{root}/jobs','POST',payload,202)
        assert replay['id']==jid
        a.request(f'/chats/{root}/jobs','POST',{**payload,'content':'different'},409)
        b.request(f'/jobs/{jid}',expected=404)
        b.request(f'/jobs/{jid}/cancel','POST',expected=404)
        b.request(f'/chats/{root}/jobs','POST',payload,404)
        b.request(f'/jobs?chat_id={root}',expected=404)
        assert b.request('/jobs')==[]
        assert b.request('/performance')['quota']['today']['requests']==0
        for _ in range(60):
            result=a.request(f'/jobs/{jid}')
            if result['status'] not in ('queued','running'):break
            time.sleep(1)
        assert result['status']=='succeeded',result
        messages=a.request(f'/chats/{root}')['messages']
        assert len(messages)==2 and messages[0]['content']==payload['content']
        assert messages[1]['id']==result['assistant_message_id']
        assert a.request('/performance')['quota']['today']['requests']==1
        assert a.request(f'/jobs/{jid}/cancel','POST')['status']=='succeeded'
        # Simulate a claimed job without a provider call; cancellation must fence it.
        fixture=fixture_running(root)
        a.request(f'/chats/{root}/jobs','POST',{'content':'new','request_id':str(uuid.uuid4())},409)
        assert a.request(f'/jobs/{fixture}/cancel','POST')['status']=='cancelled'
        expired=fixture_running(root,expired=True)
        assert a.request(f'/jobs/{expired}')['status']=='failed'
        archive_job=fixture_running(root)
        a.request(f'/chats/{root}/archive','POST')
        assert a.request(f'/jobs/{archive_job}')['status']=='cancelled'
        a.request(f'/chats/{root}/restore','POST')
        assert len(a.request(f'/chats/{root}')['messages'])==2
        plan=a.request(f'/chats/{root}/delete-impact')
        a.request(f'/chats/{root}/delete-tree','POST',{'token':plan['token']})
        root=None
        a.request(f'/jobs/{jid}',expected=404)
        assert a.request('/performance')['quota']['today']['requests']==1
        # Exercise actual API admission, without paying for a request or exhausting real data.
        lim=b.request('/performance')['quota']['limits']
        w=b.user['workspace_id']
        with db() as c:
            c.execute("""INSERT INTO generation_quota(workspace_id,day,requests)
              VALUES(%s,(now() AT TIME ZONE 'UTC')::date,%s)
              ON CONFLICT(workspace_id,day) DO UPDATE SET requests=EXCLUDED.requests""",(w,lim['requests_per_day']))
        b.request(f'/chats/{other}/jobs','POST',{'content':'limit check','request_id':str(uuid.uuid4())},429)
        with db() as c:
            c.execute("""UPDATE generation_quota SET requests=0,reported_tokens=%s WHERE workspace_id=%s
              AND day=(now() AT TIME ZONE 'UTC')::date""",(lim['reported_tokens_per_day'],w))
        b.request(f'/chats/{other}/send','POST',{'content':'token limit check'},429)
        assert b.request('/jobs')==[]
        print('Scaling smoke passed: queue, replay, isolation, completion, cancellation, expiry, archive, deletion-safe quota and request/token limit rejection.')
    finally:
        if a.user:cleanup(a,root)
        if b.user:cleanup(b,other)

if __name__=='__main__':run()
