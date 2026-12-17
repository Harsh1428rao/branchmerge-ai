import unittest
from fastapi import HTTPException
from lifecycle import require_active, impact, validate_preview, set_archived, delete_subtree, conflict_ids, lifecycle_lock

class Result:
    def __init__(self, rows): self.rows=rows
    def fetchone(self): return self.rows[0] if self.rows else None
    def fetchall(self): return self.rows

class FixtureDB:
    """Scripted DB responses: verifies lifecycle application logic, not PostgreSQL SQL semantics."""
    def __init__(self, rows=None, artifacts=None, messages=3, parent_archived=None):
        self.rows=rows if rows is not None else [
            dict(id=3,parent_id=None,title='Parent',archived_at=None,depth=0),
            dict(id=4,parent_id=3,title='Child',archived_at=None,depth=1)]
        self.artifacts=artifacts if artifacts is not None else [
            dict(id=2,parent_id=3,branch_id=4,status='merged',stale=False)]
        self.messages=messages
        self.parent_archived=parent_archived; self.calls=[]
    def execute(self,sql,params=()):
        self.calls.append((" ".join(sql.split()),params))
        if 'WITH RECURSIVE' in sql:return Result(self.rows)
        if 'count(*)' in sql:return Result([{'n':self.messages}])
        if 'SELECT id, parent_id, branch_id' in sql:return Result(self.artifacts)
        if 'SELECT archived_at' in sql:return Result([{'archived_at':self.parent_archived}])
        if 'SELECT DISTINCT parent_id' in sql:return Result([{'parent_id':a['parent_id']} for a in self.artifacts if a['parent_id'] not in params[0]])
        return Result([])

class LifecycleTests(unittest.TestCase):
    def test_archive_blocks_mutation(self):
        with self.assertRaises(HTTPException) as cm:require_active({'archived_at':'now'})
        self.assertEqual(cm.exception.status_code,409)
        self.assertEqual(require_active({'archived_at':None}),{'archived_at':None})
    def test_impact_counts_nested_tree(self):
        c=FixtureDB()
        c.rows.append(dict(id=5,parent_id=4,title='Grandchild',archived_at=None,depth=2))
        p=impact(c,3)
        self.assertEqual((p['conversation_count'],p['descendant_count'],p['message_count'],p['artifact_count'],p['merged_count']),(3,2,3,1,1))
        self.assertEqual(len(p['token']),64)
    def test_preview_changes_after_new_message(self):
        c=FixtureDB();p=impact(c,3);c.messages+=1
        with self.assertRaises(HTTPException):validate_preview(impact(c,3),p['token'])
    def test_preview_stable(self):
        c=FixtureDB();validate_preview(impact(c,3),impact(c,3)['token'])
    def test_archive_preserves_data(self):
        c=FixtureDB();set_archived(c,3,True)
        self.assertIn('SET archived_at=COALESCE',c.calls[-1][0])
        self.assertEqual(c.calls[-1][1],([3,4],))
    def test_restore_requires_active_parent(self):
        c=FixtureDB(rows=[dict(id=4,parent_id=3,title='Child',archived_at='now',depth=0)],parent_archived='now')
        with self.assertRaises(HTTPException):set_archived(c,4,False)
    def test_external_artifact_removal_and_delete_order(self):
        c=FixtureDB(rows=[dict(id=4,parent_id=3,title='Child',archived_at=None,depth=0)])
        p=impact(c,4);self.assertEqual(p['external_artifact_count'],1)
        self.assertEqual(delete_subtree(c,p),[3])
        self.assertEqual([q.split()[2] for q,_ in c.calls if q.startswith('DELETE')],['artifacts','messages','chats'])
    def test_conflict_recomputation(self):
        a=dict(id=1,problem='JWT authentication error',fix='Bearer prefix')
        b=dict(id=2,problem='JWT authentication error',fix='Signing secret')
        self.assertEqual(conflict_ids([a,b],lambda t:set(t.lower().split())),[1,2])
        self.assertEqual(conflict_ids([a],lambda t:set(t.lower().split())),[])
    def test_gate_modes(self):
        c=FixtureDB();lifecycle_lock(c);lifecycle_lock(c,exclusive=True)
        self.assertIn('pg_advisory_xact_lock_shared',c.calls[0][0])
        self.assertIn('pg_advisory_xact_lock(',c.calls[1][0])
