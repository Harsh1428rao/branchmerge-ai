import ast
import hashlib
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from fastapi import HTTPException
from permissions import can,may_manage_role,guard,require_capability
from teams import token_digest,accept,InviteAccept,check_grant
from auth import selected_access
import jobs

class PermissionTests(unittest.TestCase):
    def test_exact_capability_matrix(self):
        expected={
            'owner':{'read','write','review','manage'},'admin':{'read','write','review','manage'},
            'editor':{'read','write'},'reviewer':{'read','review'},'viewer':{'read'},
        }
        for role,allowed in expected.items():
            for cap in ('read','write','review','manage'):
                self.assertEqual(can(role,cap),cap in allowed,(role,cap))
        self.assertFalse(can('unknown','read'))
    def test_no_owner_or_admin_escalation(self):
        for actor in ('owner','admin','editor','reviewer','viewer'):
            self.assertFalse(may_manage_role(actor,'owner'))
        self.assertTrue(may_manage_role('owner','admin'))
        self.assertFalse(may_manage_role('admin','admin'))
        self.assertTrue(may_manage_role('admin','editor'))
        self.assertFalse(may_manage_role('editor','viewer'))
    def test_nonmember_404(self):
        c=Mock();c.execute.return_value.fetchone.return_value=None
        with self.assertRaises(HTTPException) as exc:guard(c,5,7)
        self.assertEqual(exc.exception.status_code,404)
        self.assertEqual(c.execute.call_args.args[1],(7,7,5,7))
    def test_read_only_403(self):
        with self.assertRaises(HTTPException) as exc:require_capability({'role':'viewer'},'write')
        self.assertEqual(exc.exception.status_code,403)
    def test_null_actor_rejected(self):
        c=Mock()
        with self.assertRaises(HTTPException):guard(c,5,None)
        c.execute.assert_not_called()
    def test_selected_access_defaults_personal(self):
        c=Mock();c.execute.return_value.fetchone.return_value={'id':9,'role':'owner'}
        @contextmanager
        def fake_db():yield c
        with patch('auth.db',fake_db):
            self.assertEqual(selected_access(SimpleNamespace(headers={}),{'workspace_id':9,'id':3})['id'],9)
        self.assertEqual(c.execute.call_args.args[1],(3,3,9,3))
    def test_header_must_resolve_through_membership(self):
        c=Mock();c.execute.return_value.fetchone.return_value=None
        @contextmanager
        def fake_db():yield c
        with patch('auth.db',fake_db):
            with self.assertRaises(HTTPException) as exc:selected_access(SimpleNamespace(headers={'X-Workspace-ID':'11'}),{'workspace_id':9,'id':3})
        self.assertEqual(exc.exception.status_code,404)
        self.assertEqual(c.execute.call_args.args[1],(3,3,11,3))
    def test_invalid_workspace_header(self):
        for h in ('garbage','-1','0',str(2**63)):
            with self.assertRaises(HTTPException) as exc:selected_access(SimpleNamespace(headers={'X-Workspace-ID':h}),{'workspace_id':9,'id':3})
            self.assertEqual(exc.exception.status_code,422)

class InviteTests(unittest.TestCase):
    def test_hash_only(self):
        code='secret-invite-code-123456789'
        self.assertEqual(token_digest(code),hashlib.sha256(code.encode()).hexdigest())
        self.assertNotIn(code,token_digest(code))
    def test_wrong_email_no_insert(self):
        c=Mock();c.execute.return_value.fetchone.return_value={'email':'intended@example.invalid'}
        @contextmanager
        def fake_db():yield c
        with patch('teams.db',fake_db),patch('teams.lifecycle_lock'):
            with self.assertRaises(HTTPException) as exc:accept(InviteAccept(token='x'*32),{'id':7,'email':'wrong@example.invalid'})
        self.assertEqual(exc.exception.status_code,404)
        self.assertEqual(c.execute.call_count,1)
    def test_removed_issuer_no_insert(self):
        c=Mock();c.execute.return_value.fetchone.return_value={'email':'intended@example.invalid','workspace_id':1,'created_by':2,'role':'editor'}
        @contextmanager
        def fake_db():yield c
        with patch('teams.db',fake_db),patch('teams.lifecycle_lock'),patch('teams.lookup',return_value=None):
            with self.assertRaises(HTTPException) as exc:accept(InviteAccept(token='x'*32),{'id':7,'email':'intended@example.invalid'})
        self.assertEqual(exc.exception.status_code,404)
        self.assertEqual(c.execute.call_count,1)
    def test_admin_cannot_grant_admin(self):
        with self.assertRaises(HTTPException) as exc:check_grant('admin','admin')
        self.assertEqual(exc.exception.status_code,403)
    def test_job_replay_rejects_other_requester(self):
        c=Mock();c.execute.return_value.fetchone.return_value={'id':'existing','question':'q','requested_by':10}
        with self.assertRaises(HTTPException) as exc:jobs.enqueue(c,1,2,'q','request',20)
        self.assertEqual(exc.exception.status_code,409)
    def test_worker_checks_actor_before_history(self):
        import worker
        c=Mock()
        with patch.dict('sys.modules',{'main':SimpleNamespace(chat=Mock())}),patch('worker.guard',side_effect=HTTPException(403,'revoked')) as permission:
            with self.assertRaises(HTTPException):worker.lock_chat(c,{'workspace_id':4,'chat_id':6,'requested_by':9})
        permission.assert_called_once_with(c,4,9,'write');c.execute.assert_not_called()
