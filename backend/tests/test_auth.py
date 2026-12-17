import os
import unittest
import uuid
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from types import SimpleNamespace
import jwt
from fastapi import HTTPException
from auth import (password_hash,password_matches,normalize_email,issue_token,decode_token,signing_key,require_origin,ISSUER,AUDIENCE)

class AuthTests(unittest.TestCase):
    def setUp(self):
        self.patch=patch.dict(os.environ,{'JWT_SECRET':'unit-test-secret-not-for-deployment-1234'})
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_password_is_salted(self):
        a=password_hash('a long password')
        b=password_hash('a long password')
        self.assertNotEqual(a,b)
        self.assertNotIn('a long password',a)
        self.assertTrue(password_matches('a long password',a))
        self.assertFalse(password_matches('wrong',a))
        self.assertFalse(password_matches('wrong','invalid'))

    def test_normalize(self):
        self.assertEqual(normalize_email(' USER@Example.COM '),'user@example.com')
        with self.assertRaises(HTTPException):normalize_email('wrong')

    def test_jwt_round_trip(self):
        sid=str(uuid.uuid4())
        self.assertEqual(decode_token(issue_token(3,sid)),(3,sid))

    def test_wrong_signature(self):
        token=issue_token(3,str(uuid.uuid4()))
        with patch.dict(os.environ,{'JWT_SECRET':'different-signing-key-not-production-1234'}):
            with self.assertRaises(HTTPException) as cm:decode_token(token)
        self.assertEqual(cm.exception.status_code,401)

    def test_expired(self):
        with self.assertRaises(HTTPException):
            decode_token(issue_token(2,str(uuid.uuid4()),datetime.now(timezone.utc)-timedelta(hours=2)))

    def test_missing_claims(self):
        token=jwt.encode({'sub':'2'},signing_key(),algorithm='HS256')
        with self.assertRaises(HTTPException):decode_token(token)

    def test_invalid_audience(self):
        now=datetime.now(timezone.utc)
        token=jwt.encode(dict(sub='2',jti=str(uuid.uuid4()),iat=now,exp=now+timedelta(minutes=1),iss=ISSUER,aud='other'),signing_key(),algorithm='HS256')
        with self.assertRaises(HTTPException):decode_token(token)

    def test_invalid_subject(self):
        with self.assertRaises(HTTPException):decode_token(issue_token(-1,str(uuid.uuid4())))

    def test_requires_random_secret_configuration(self):
        for bad in ('','short','replace-me-with-a-fresh-random-secret'):
            with patch.dict(os.environ,{'JWT_SECRET':bad}):
                with self.assertRaises(RuntimeError):signing_key()

    def test_origin_policy(self):
        require_origin(SimpleNamespace(method='POST',headers={'origin':'http://localhost:5173'}))
        require_origin(SimpleNamespace(method='GET',headers={}))
        for headers in ({},{'origin':'https://other.example'}):
            with self.assertRaises(HTTPException) as cm:require_origin(SimpleNamespace(method='POST',headers=headers))
            self.assertEqual(cm.exception.status_code,403)

    def test_production_requires_exact_https_origin(self):
        from auth import allowed_origins
        for raw in ("","*","http://example.com","https://example.com/path","https://example.com/","https://user:pass@example.com"):
            with self.assertRaises(RuntimeError):
                allowed_origins({"APP_ENV":"production","AUTH_ALLOWED_ORIGINS":raw})
        self.assertEqual(allowed_origins({"APP_ENV":"production","AUTH_ALLOWED_ORIGINS":"https://chat.example.com"}),{"https://chat.example.com"})

    def test_production_requires_secure_cookies(self):
        with patch.dict(os.environ,{"APP_ENV":"production","AUTH_COOKIE_SECURE":"false"}):
            with self.assertRaises(RuntimeError):signing_key()
