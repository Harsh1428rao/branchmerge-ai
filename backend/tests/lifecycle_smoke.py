"""Opt-in integration test against the running local API/PG. No provider calls.
Run inside api container: python tests/lifecycle_smoke.py
Creates and removes only its own uniquely named fixture tree.
"""
import json
import os
import sys
import uuid
import urllib.error
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ['LOCAL_EMBEDDINGS']='false'
from main import db, retrieve

from auth_client import Client
client=Client()
request=client.request

if __name__=='__main__':
    client.register()
    scope=client.user['workspace_id']
    title='Lifecycle smoke '+uuid.uuid4().hex
    root=request('/chats','POST',{'title':title})['id']
    try:
        with db() as c:
            m=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'user','test JWT authorization') RETURNING id",(root,)).fetchone()['id']
        child=request(f'/chats/{root}/fork','POST',{'title':title+' child','message_id':m})['id']
        grand=request(f'/chats/{child}/fork','POST',{'title':title+' grandchild','message_id':m})['id']
        with db() as c:
            a=c.execute("""INSERT INTO artifacts(branch_id,parent_id,problem,cause,fix,evidence,verification,status)
                VALUES(%s,%s,'JWT authorization','Missing Bearer','Add Bearer prefix','Fixture evidence','verified','merged') RETURNING id""",(child,root)).fetchone()['id']
        def eligible():
            with db() as c:return a in [r['id'] for r in retrieve(c,root,'JWT authorization Bearer',scope)]
        assert eligible()
        p=request(f'/chats/{root}/delete-impact');assert p['conversation_count']==3 and p['artifact_count']==1
        request(f'/chats/{root}','DELETE',expected=409)
        request(f'/chats/{child}/archive','POST')
        active={r['id'] for r in request('/chats')}
        assert root in active and child not in active and grand not in active
        assert eligible(), 'Archived source must preserve merged knowledge'
        request(f'/chats/{child}/send','POST',{'content':'should be blocked'},409)
        request(f'/chats/{grand}/restore','POST',expected=409)
        p=request(f'/chats/{root}/delete-impact')
        request(f'/chats/{child}/restore','POST')
        request(f'/artifacts/{a}/stale','POST');assert not eligible()
        request(f'/artifacts/{a}/revalidate','POST',{'note':'Fixture revalidation','verification':'unverified'})
        assert eligible()
        request(f'/chats/{root}/delete-tree','POST',{'token':p['token']},409)
        p=request(f'/chats/{child}/delete-impact');assert p['external_artifact_count']==1
        request(f'/chats/{child}/delete-tree','POST',{'token':p['token']})
        assert not eligible()
        request(f'/chats/{child}',expected=404);request(f'/chats/{grand}',expected=404)
        assert request(f'/chats/{root}')['chat']['id']==root
        print('Lifecycle smoke test passed.')
    finally:
        try:
            p=request(f'/chats/{root}/delete-impact')
            request(f'/chats/{root}/delete-tree','POST',{'token':p['token']})
        except Exception as e:
            print('Fixture cleanup failed; review test chat only:',root,e)

        client.cleanup(db)
