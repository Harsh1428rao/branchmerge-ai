"""Opt-in test on running local API. Isolated disposable data, no paid LLM calls.
Run: docker compose exec -T api python tests/knowledge_smoke.py
"""
import uuid
from lifecycle_smoke import request, db, retrieve, client
from usage import record

if __name__=='__main__':
    client.register()
    scope=client.user['workspace_id']
    title='Knowledge smoke '+uuid.uuid4().hex
    root=request('/chats','POST',{'title':title})['id']
    try:
        with db() as c:
            root_message=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'user','JWT authorization issue') RETURNING id",(root,)).fetchone()['id']
        branch=request(f'/chats/{root}/fork','POST',{'title':title+' branch','message_id':root_message})['id']
        with db() as c:
            mid=c.execute("INSERT INTO messages(chat_id,role,content) VALUES(%s,'user','Bearer prefix was missing; after fixing it HTTP 200') RETURNING id",(branch,)).fetchone()['id']
            old=c.execute("""INSERT INTO artifacts(branch_id,parent_id,problem,cause,fix,evidence,verification,status,source_message_ids)
              VALUES(%s,%s,'JWT authorization','Missing Bearer','Add Bearer prefix','Fixture HTTP 200','verified','merged',%s) RETURNING id""",(branch,root,[mid])).fetchone()['id']
        assert request(f'/artifacts/{old}/history')[0]['revision']==1
        assert request(f'/artifacts/{old}/sources')[0]['id']==mid
        draft=request(f'/artifacts/{old}/replacement','POST')
        new=draft['id']
        assert draft['verification']=='unverified' and draft['supersedes_id']==old
        assert request(f'/artifacts/{old}/replacement','POST')['id']==new
        with db() as c:assert [a['id'] for a in retrieve(c,root,'JWT authorization',scope)]==[old]
        body=dict(problem='JWT authorization',cause='Incorrect signing secret',fix='Correct signing secret',evidence='Fixture retest',verification='verified',source_message_ids=[root_message],expected_revision=draft['revision'])
        request(f'/artifacts/{new}','PUT',body,422)
        body['source_message_ids']=[mid]
        updated=request(f'/artifacts/{new}','PUT',body)
        assert updated['revision']==2
        request(f'/artifacts/{new}','PUT',body,409)
        request(f'/artifacts/{new}/merge','POST',{'expected_revision':1},409)
        current=request(f'/artifacts/{new}/merge','POST',{'expected_revision':updated['revision']})
        assert current['status']=='merged'
        assert request(f'/artifacts/{old}/history')[0]['snapshot']['status']=='superseded'
        assert request(f'/artifacts/{new}/history')[0]['revision']==3
        assert request(f'/artifacts/{new}/sources?revision=2')[0]['id']==mid
        with db() as c:
            assert [a['id'] for a in retrieve(c,root,'JWT authorization',scope)]==[new]
            assert not retrieve(c,root,f'artifact #{old}',scope)
            record(c,root,'test-provider','test-model','fixture',(10,5,15))
        assert request(f'/chats/{root}/usage')[0]['total_tokens']==15
        request(f'/artifacts/{old}/revalidate','POST',{'note':'fixture','verification':'unverified'},409)
        request(f'/artifacts/{new}/stale','POST')
        request(f'/artifacts/{new}/revalidate','POST',{'note':'fixture','verification':'unverified'})
        assert request(f'/artifacts/{new}/history')[0]['revision']==5
        # Legacy deletion still protects the tree. Explicit tree deletion cascades revisions and usage.
        request(f'/chats/{root}','DELETE',expected=409)
        plan=request(f'/chats/{root}/delete-impact')
        request(f'/chats/{root}/delete-tree','POST',{'token':plan['token']})
        request(f'/artifacts/{old}/history',expected=404)
        with db() as c:
            assert c.execute('SELECT count(*) AS n FROM artifact_revisions WHERE artifact_id=ANY(%s)',([old,new],)).fetchone()['n']==0
            assert c.execute('SELECT count(*) AS n FROM generation_usage WHERE chat_id=%s',(root,)).fetchone()['n']==0
        print('Knowledge smoke test passed.')
        root=None
    finally:
        if root is not None:
            try:
                plan=request(f'/chats/{root}/delete-impact')
                request(f'/chats/{root}/delete-tree','POST',{'token':plan['token']})
            except Exception as e:print('Fixture cleanup failed; review test chat only:',root,e)

        client.cleanup(db)
