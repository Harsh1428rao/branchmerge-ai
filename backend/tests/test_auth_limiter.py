import unittest
from unittest.mock import Mock,patch
from auth_limiter import bucket,charge,admit

class LimiterTests(unittest.TestCase):
    def test_bucket_hash_is_scoped_and_hides_identity(self):
        secret="test-secret"
        x=bucket(secret,"login","127.0.0.1","example@example.invalid")
        self.assertEqual(len(x),64)
        self.assertNotIn("example",x)
        self.assertNotEqual(x,bucket(secret,"password","127.0.0.1","example@example.invalid"))
        self.assertNotEqual(x,bucket("other", "login","127.0.0.1","example@example.invalid"))
        self.assertNotEqual(x,bucket(secret,"login","127.0.0.2","example@example.invalid"))

    def test_charge_limit_uses_atomic_postgres_upsert(self):
        c=Mock()
        c.execute.return_value.fetchone.return_value={"attempts":10}
        self.assertTrue(charge(c,"some-key",10))
        query,params=c.execute.call_args.args
        self.assertIn("ON CONFLICT(bucket_key) DO UPDATE",query)
        self.assertIn("expires_at<=now()",query)
        self.assertEqual(params,("some-key",300,11,300))
        c.execute.return_value.fetchone.return_value={"attempts":11}
        self.assertFalse(charge(c,"some-key",10))

    def test_ip_rejection_does_not_admit_identity(self):
        c=Mock()
        with patch("auth_limiter.charge",return_value=False) as fn:
            self.assertFalse(admit(c,"secret","login","ip","email"))
            fn.assert_called_once()
        self.assertIn("SKIP LOCKED",c.execute.call_args.args[0])

    def test_shared_limits_and_identity_rejection(self):
        c=Mock()
        with patch("auth_limiter.charge",side_effect=[True,False]) as fn:
            self.assertFalse(admit(c,"secret","login","ip","email"))
            self.assertEqual([call.args[2] for call in fn.call_args_list],[40,10])
