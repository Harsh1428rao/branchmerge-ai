"""Two-account isolation against running Docker API & PostgreSQL. No model calls."""
import copy
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client
from auth import db, COOKIE
from usage import record

def clean_tree(client,root):
    if root is None:return
    try:
        # Logout/re-login is optional in the test; ensure fixture session for cleanup.
        client.login()
        p=client.request(f'/chats/{root}/delete-impact')
        client.request(f'/chats/{root}/delete-tree','POST',{'token':p['token']})
    except Exception as e: print('Fixture cleanup failed:',root,e)

def run():
    a,b,anon=Client(),Client(),Client()
    root=other=None
    try:
        anon.request('/chats',expected=401)
        anon.request('/usage',expected=401)
        anon.request('/auth/me',expected=401)
        u,v=a.register(),b.register()
        assert u['workspace_id']!=v['workspace_id']
        assert a.request('/auth/me')==u
        cookie=next(c for c in a.jar if c.name==COOKIE)
        assert cookie.has_nonstandard_attr('HttpOnly') and cookie.has_nonstandard_attr('SameSite')
        a.request('/auth/login','POST',{'email':a.email,'password':'invalid'},401)
        a.request('/chats','POST',{'title':'bad-origin'},403,origin='https://untrusted.example')
        a.request('/chats','POST',{'title':'no-origin'},403,origin=None)
        title='private-'+uuid.uuid4().hex
        root=a.request('/chats','POST',{'title':title})['id']
        other=b.request('/chats','POST',{'title':'other'})['id']
        with db() as c:
            mid=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'user','JWT private fixture') RETURNING id",(root,)).fetchone()['id']
            record(c,root,'fixture-provider','fixture-model','fixture',(10,4,14))
        branch=a.request(f'/chats/{root}/fork','POST',{'title':title+' child','message_id':mid})['id']
        with db() as c:
            source=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'user','Private fix confirmed') RETURNING id",(branch,)).fetchone()['id']
            artifact=c.execute("""INSERT INTO artifacts(branch_id,parent_id,problem,cause,fix,evidence,verification,status,source_message_ids)
            VALUES(%s,%s,'private JWT','missing prefix','add prefix','test','verified','merged',%s) RETURNING id""",(branch,root,[source])).fetchone()['id']
        assert a.request(f'/chats/{branch}')['messages'][0]['id']==mid
        assert a.request(f'/artifacts/{artifact}/sources')[0]['id']==source
        assert a.request('/usage')[0]['total_tokens']==14
        assert b.request('/usage')==[]
        assert b.request('/search?q='+title)==[]
        assert [x['id'] for x in b.request('/chats?include_archived=true')]==[other]
        # A message from another workspace cannot be used even on an owned chat.
        b.request(f'/chats/{other}/fork','POST',{'title':'bad fork','message_id':mid},400)
        summary={'problem':'x','cause':'x','fix':'x','evidence':'x','verification':'verified'}
        for path,method,body in [
          (f'/chats/{root}','GET',None),(f'/chats/{branch}','GET',None),
          (f'/chats/{root}','PATCH',{'title':'stolen'}),(f'/chats/{root}','DELETE',None),
          (f'/chats/{root}/fork','POST',{'title':'stolen','message_id':mid}),
          (f'/chats/{branch}/summarize','POST',None),(f'/chats/{root}/send','POST',{'content':'stolen'}),
          (f'/chats/{root}/stream','POST',{'content':'stolen'}),(f'/chats/{root}/regenerate','POST',None),
          (f'/chats/{root}/archive','POST',None),(f'/chats/{root}/restore','POST',None),
          (f'/chats/{root}/delete-impact','GET',None),(f'/chats/{root}/delete-tree','POST',{'token':'0'*64}),
          (f'/chats/{root}/conflicts','GET',None),(f'/chats/{root}/usage','GET',None),
          (f'/chats/{root}/export','GET',None),(f'/chats/{root}/export?format=md','GET',None),
          (f'/artifacts/{artifact}/history','GET',None),(f'/artifacts/{artifact}/sources','GET',None),
          (f'/artifacts/{artifact}','PUT',summary),(f'/artifacts/{artifact}/replacement','POST',None),
          (f'/artifacts/{artifact}/merge','POST',None),(f'/artifacts/{artifact}/reject','POST',None),
          (f'/artifacts/{artifact}/stale','POST',None),
          (f'/artifacts/{artifact}/revalidate','POST',{'note':'bad','verification':'verified'})
        ]: b.request(path,method,body,404)
        assert a.request(f'/chats/{root}')['chat']['title']==title
        assert a.request(f'/chats/{root}')['artifacts'][0]['status']=='merged'
        # Replay a cookie saved before sign-out: server-side revocation must reject it.
        replay=Client();replay.jar.set_cookie(copy.copy(cookie))
        a.request('/auth/logout','POST')
        a.request('/auth/me',expected=401)
        replay.request('/auth/me',expected=401)
        a.login()
        assert a.request(f'/chats/{root}')['chat']['id']==root
        print('Authentication and two-account isolation smoke test passed.')
    finally:
        clean_tree(a,root);clean_tree(b,other)
        a.cleanup(db);b.cleanup(db)

if __name__=='__main__':run()
