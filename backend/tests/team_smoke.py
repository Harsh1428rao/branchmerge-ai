"""Disposable local integration test. Run inside API container with DEMO_MODE=true.
No actual provider calls. Creates six accounts and one team; never touches existing data.
"""
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client
from database import db
from permissions import guard

def cleanup(owner,clients,team_id,root):
    if team_id:
        try:
            owner.workspace_id=team_id
            if root:
                plan=owner.request(f'/chats/{root}/delete-impact')
                owner.request(f'/chats/{root}/delete-tree','POST',{'token':plan['token']})
            with db() as c:
                if c.execute('SELECT 1 FROM chats WHERE workspace_id=%s LIMIT 1',(team_id,)).fetchone():
                    raise RuntimeError('Fixture chats remain; not deleting team.')
                c.execute("DELETE FROM workspaces WHERE id=%s AND owner_id=%s AND kind='team'",(team_id,owner.user['id']))
        except Exception as exc:print('Fixture team cleanup failed:',team_id,exc)
    for client in clients:
        client.workspace_id=None
        if client.user:
            try:client.cleanup(db)
            except Exception as exc:print('Fixture account cleanup failed:',client.email,exc)

def run():
    owner,editor,reviewer,viewer,outsider,admin=[Client() for _ in range(6)]
    clients=[owner,editor,reviewer,viewer,outsider,admin]
    team_id=root=None
    try:
        if not owner.request('/health')['demo']:raise RuntimeError('Set DEMO_MODE=true and recreate API and worker before testing.')
        owner.request('/workspaces',expected=401)
        for client in clients:client.register()
        own_personal=owner.user['workspace_id']
        team=owner.request('/workspaces','POST',{'name':'Collaboration smoke '+uuid.uuid4().hex})
        team_id=team['id'];assert team['kind']=='team' and team['role']=='owner' and team_id!=own_personal
        assert len(owner.request('/workspaces'))==2
        assert owner.request('/auth/me')['workspace_id']==own_personal
        owner.workspace_id=team_id;outsider.workspace_id=team_id
        outsider.request('/chats',expected=404)
        outsider.request(f'/workspaces/{team_id}/members',expected=404)
        outsider.request(f'/workspaces/{team_id}/audit',expected=404)
        # Personal workspace cannot be made shared by an invite.
        owner.request(f'/workspaces/{own_personal}/invites','POST',{'email':editor.email,'role':'editor'},409)
        for client,role in [(editor,'editor'),(reviewer,'reviewer'),(viewer,'viewer'),(admin,'admin')]:
            issued=owner.request(f'/workspaces/{team_id}/invites','POST',{'email':client.email,'role':role})
            with db() as c:
                stored=c.execute('SELECT token_hash FROM workspace_invites WHERE id=%s',(issued['id'],)).fetchone()['token_hash']
                assert stored!=issued['token']
            if role=='editor':
                outsider.request('/workspaces/accept','POST',{'token':issued['token']},404)
                assert 'token' not in owner.request(f'/workspaces/{team_id}/invites')[0]
            accepted=client.request('/workspaces/accept','POST',{'token':issued['token']})
            assert accepted['id']==team_id and accepted['role']==role
            client.request('/workspaces/accept','POST',{'token':issued['token']},404)
            client.workspace_id=team_id
        assert len(viewer.request(f'/workspaces/{team_id}/members'))==5
        editor.request(f'/workspaces/{team_id}/invites',expected=403)
        viewer.request(f'/workspaces/{team_id}/invites','POST',{'email':outsider.email,'role':'viewer'},403)
        admin.request(f'/workspaces/{team_id}/invites','POST',{'email':outsider.email,'role':'admin'},403)
        admin.request(f"/workspaces/{team_id}/members/{owner.user['id']}",'DELETE',expected=403)
        admin.request(f"/workspaces/{team_id}/members/{admin.user['id']}",'PATCH',{'role':'editor'},403)
        issued=owner.request(f'/workspaces/{team_id}/invites','POST',{'email':outsider.email,'role':'viewer'})
        owner.request(f"/workspaces/{team_id}/invites/{issued['id']}/revoke",'POST')
        outsider.request('/workspaces/accept','POST',{'token':issued['token']},404)
        # Editor creates and forks a shared conversation; reviewer may only review.
        root=editor.request('/chats','POST',{'title':'Team JWT debug'})['id']
        response=editor.request(f'/chats/{root}/send','POST',{'content':'JWT authentication returns 401'})
        mid=response['messages'][0]['id']
        assert response['messages'][0]['author_id']==editor.user['id']
        branch=editor.request(f'/chats/{root}/fork','POST',{'title':'Investigate Bearer','message_id':mid})['id']
        editor.request(f'/chats/{branch}/send','POST',{'content':'JWT authentication works by adding Bearer prefix.'})
        artifact=editor.request(f'/chats/{branch}/summarize','POST')
        aid=artifact['id']
        assert artifact['created_by']==editor.user['id']
        for client in (viewer,reviewer):
            client.request('/chats','POST',{'title':'Forbidden'},403)
            client.request(f'/chats/{root}/send','POST',{'content':'Forbidden'},403)
            client.request(f'/chats/{root}/jobs','POST',{'content':'Forbidden','request_id':str(uuid.uuid4())},403)
        viewer.request(f'/artifacts/{aid}/merge','POST',{'expected_revision':artifact['revision']},403)
        editor.request(f'/artifacts/{aid}/merge','POST',{'expected_revision':artifact['revision']},403)
        editor.request(f'/chats/{root}/archive','POST',expected=403)
        change={'problem':'JWT authentication returns 401','cause':'Missing Bearer prefix','fix':'Add Bearer prefix to Authorization header',
                'evidence':'Test fixture','verification':'verified','source_message_ids':artifact['source_message_ids'],'expected_revision':artifact['revision']}
        reviewer.request(f'/artifacts/{aid}','PUT',change,403)
        updated=editor.request(f'/artifacts/{aid}','PUT',change)
        reviewer.request(f'/artifacts/{aid}/merge','POST',{'expected_revision':artifact['revision']},409)
        reviewer.request(f'/artifacts/{aid}/merge','POST',expected=422)
        merged=reviewer.request(f'/artifacts/{aid}/merge','POST',{'expected_revision':updated['revision']})
        assert merged['status']=='merged' and merged['reviewed_by']==reviewer.user['id']
        assert viewer.request(f'/chats/{root}')['artifacts'][0]['id']==aid
        recall=editor.request(f'/chats/{root}/send','POST',{'content':'What caused our JWT authentication error?'})
        assert any(a['id']==aid for a in recall['retrieved'])
        events=owner.request(f'/workspaces/{team_id}/audit')
        assert any(e['action']=='artifact.merge' and e['actor_id']==reviewer.user['id'] and e['detail']['reviewed_revision']==updated['revision'] for e in events)
        # Private default is still isolated even for a joined editor.
        editor.workspace_id=None
        editor.request(f'/chats/{root}',expected=404)
        assert editor.request('/chats')==[]
        editor.workspace_id=team_id
        # Simulate a claimed job without invoking a provider, then remove write access.
        jid=uuid.uuid4()
        with db() as c:
            c.execute("""INSERT INTO generation_jobs(id,chat_id,request_id,question,status,started_at,lease_until,claim_token,requested_by)
              VALUES(%s,%s,%s,'fixture','running',now(),now()+interval '5 minutes',%s,%s)""",
              (jid,root,uuid.uuid4(),uuid.uuid4(),editor.user['id']))
        owner.request(f"/workspaces/{team_id}/members/{editor.user['id']}",'PATCH',{'role':'viewer'})
        assert owner.request(f'/jobs/{jid}')['status']=='cancelled'
        editor.request(f'/chats/{root}/send','POST',{'content':'Forbidden'},403)
        owner.request(f"/workspaces/{team_id}/members/{editor.user['id']}",'DELETE')
        editor.request(f'/chats/{root}',expected=404)
        editor.request('/jobs',expected=404)
        editor.request(f'/workspaces/{team_id}/audit',expected=404)
        editor.workspace_id=None
        assert editor.request('/chats')==[]
        assert len(editor.request('/workspaces'))==1
        assert owner.request('/auth/me')['workspace_id']==own_personal
        print('Team smoke passed: role matrix, isolation, invites/replay, shared draft/review, attribution/audit, retrieval, demotion/cancellation and removal.')
    finally:cleanup(owner,clients,team_id,root)

if __name__=='__main__':run()
