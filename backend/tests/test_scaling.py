import json
import os
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch,Mock
from fastapi import HTTPException
import cache
import jobs
import quotas
import worker

VALID=json.dumps([0.1]*384)
class CacheTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"JWT_SECRET":"unit-test-secret-not-for-deployment-1234"})
        self.env.start();self.addCleanup(self.env.stop)
    def test_scope_and_model_isolation(self):
        a=cache.cache_key(1,"m","question")
        self.assertNotEqual(a,cache.cache_key(2,"m","question"))
        self.assertNotEqual(a,cache.cache_key(1,"m2","question"))
        self.assertNotIn("question",a)
    def test_valid_vector(self):
        self.assertTrue(cache.valid_vector(VALID))
        for bad in ("[1]",json.dumps([True]*384),json.dumps([float("nan")]*384),"x"):
            self.assertFalse(cache.valid_vector(bad))
    def test_hit_skips_compute(self):
        r=Mock();r.get.return_value=VALID;compute=Mock()
        with patch("cache.redis_client",return_value=r):
            self.assertEqual(cache.cached_embedding(1,"m","q",compute),VALID)
        compute.assert_not_called()
    def test_cache_miss_and_write(self):
        r=Mock();r.get.return_value=None;compute=Mock(return_value=VALID)
        with patch("cache.redis_client",return_value=r):
            self.assertEqual(cache.cached_embedding(1,"m","q",compute),VALID)
        r.setex.assert_called_once()
    def test_outage_falls_back(self):
        r=Mock();r.get.side_effect=ConnectionError();r.setex.side_effect=ConnectionError()
        with patch("cache.redis_client",return_value=r):
            self.assertEqual(cache.cached_embedding(1,"m","q",lambda _:VALID),VALID)

class QuotaTests(unittest.TestCase):
    def test_rejection_thresholds(self):
        lim={"requests_per_day":2,"requests_per_minute":1,"reported_tokens_per_day":50}
        row={"requests":0,"minute_requests":0,"reported_tokens":0}
        self.assertIsNone(quotas.rejection(row,lim))
        for field,limit in (("requests",2),("minute_requests",1),("reported_tokens",50)):
            self.assertIsNotNone(quotas.rejection({**row,field:limit},lim))
    def test_account_unknown(self):
        c=Mock();quotas.account(c,5,None)
        self.assertEqual(c.execute.call_args.args[1],(5,0,1))
    def test_account_reported(self):
        c=Mock();quotas.account(c,5,(10,4,14))
        self.assertEqual(c.execute.call_args.args[1],(5,14,0))
    def test_reserve_is_locked(self):
        c=Mock();c.execute.return_value.fetchone.return_value={"requests":0,"reported_tokens":0,"minute_requests":0}
        quotas.reserve(c,1)
        sql=[arg.args[0] for arg in c.execute.call_args_list]
        self.assertIn("FOR UPDATE",sql[1]);self.assertIn("requests=requests+1",sql[2])

class JobTests(unittest.TestCase):
    def test_fingerprint_changes_with_content_and_revision(self):
        self.assertNotEqual(jobs.fingerprint([{"id":1,"content":"old"}]),jobs.fingerprint([{"id":1,"content":"new"}]))
        self.assertNotEqual(jobs.fingerprint([{"id":1,"revision":1}]),jobs.fingerprint([{"id":1,"revision":2}]))
    def test_idempotent_replay_does_not_reserve(self):
        c=Mock();c.execute.return_value.fetchone.return_value={"question":"q","id":"saved"}
        with patch("jobs.reserve") as reserve:
            self.assertEqual(jobs.enqueue(c,1,2,"q","request")["id"],"saved")
            reserve.assert_not_called()
    def test_reused_request_with_other_content_conflicts(self):
        c=Mock();c.execute.return_value.fetchone.return_value={"question":"old"}
        with self.assertRaises(HTTPException) as cm:jobs.enqueue(c,1,2,"other","request")
        self.assertEqual(cm.exception.status_code,409)
    def test_claim_uses_skip_locked_and_fencing(self):
        c=Mock();jobs.claim(c)
        sql=c.execute.call_args.args[0]
        self.assertIn("SKIP LOCKED",sql);self.assertIn("claim_token",sql)
    def test_foreign_get_returns_404(self):
        c=Mock();c.execute.return_value.fetchone.return_value=None
        with self.assertRaises(HTTPException) as cm:jobs.get(c,"job",8)
        self.assertEqual(cm.exception.status_code,404)
        self.assertIn("workspace_id=%s",c.execute.call_args.args[0])
    def test_active_job_blocks_direct_generation(self):
        c=Mock();c.execute.return_value.fetchone.return_value={"id":1}
        with self.assertRaises(HTTPException) as cm:jobs.assert_idle(c,1)
        self.assertEqual(cm.exception.status_code,409)
    def test_cancelled_claim_does_not_write(self):
        c=Mock()
        @contextmanager
        def fake_db():yield c
        fake_main=SimpleNamespace(history=Mock(),PROVIDER="test")
        with patch.dict("sys.modules",{"main":fake_main}),patch("worker.db",fake_db),patch("worker.lock_chat"),patch("worker.lifecycle_lock"),patch("jobs.owns_claim",return_value=False):
            self.assertFalse(worker.persist({"chat_id":1,"workspace_id":2},"answer",[],"h","m",None,"demo",True))
        c.execute.assert_not_called()
    def test_changed_context_does_not_write(self):
        c=Mock()
        @contextmanager
        def fake_db():yield c
        fake_main=SimpleNamespace(history=Mock(return_value=[{"id":1,"content":"new"}]),PROVIDER="test")
        with patch.dict("sys.modules",{"main":fake_main}),patch("worker.db",fake_db),patch("worker.lock_chat"),patch("worker.lifecycle_lock"),patch("jobs.owns_claim",return_value=True),patch("jobs.fail") as failure:
            self.assertFalse(worker.persist({"chat_id":1,"workspace_id":2},"answer",[],"old","m",None,"demo",True))
            failure.assert_called_once()
        c.execute.assert_not_called()

    def test_request_id_cannot_change_provider_preferences(self):
        c=Mock()
        c.execute.return_value.fetchone.return_value={"question":"q","model_profile":"groq","allow_fallback":False}
        with self.assertRaises(HTTPException) as cm:
            jobs.enqueue(c,1,2,"q","request",model_profile="openai")
        self.assertEqual(cm.exception.status_code,409)
        with self.assertRaises(HTTPException) as cm:
            jobs.enqueue(c,1,2,"q","request",model_profile="groq",allow_fallback=True)
        self.assertEqual(cm.exception.status_code,409)
