"""Real API/DB password rotation and shared auth admission acceptance test."""
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from auth_client import Client
from database import db
from auth import signing_key
from auth_limiter import admit,bucket

def run():
    a,other,anon=Client(),Client(),Client()
    assert anon.request("/health")["demo"],"Use demo mode for the test suite."
    try:
        a.register()
        old=a.password
        other.email=a.email;other.password=old;other.login()
        anon.request("/auth/password","POST",{"current_password":old,"new_password":"new-password-test-123"},401)
        a.request("/auth/password","POST",{"current_password":"wrong","new_password":"new-password-test-123"},401)
        assert a.request("/auth/me")["id"]==a.user["id"]
        a.request("/auth/password","POST",{"current_password":old,"new_password":old},422)
        a.request("/auth/password","POST",{"current_password":old,"new_password":"new-password-test-123"},403,origin="https://invalid.example")
        new="Changed-"+uuid.uuid4().hex
        result=a.request("/auth/password","POST",{"current_password":old,"new_password":new})
        assert result["sign_in_required"] is True
        a.request("/auth/me",expected=401)
        other.request("/auth/me",expected=401)
        a.request("/auth/login","POST",{"email":a.email,"password":old},401)
        a.password=new;a.login()
        assert a.request("/auth/me")["id"]==a.user["id"]
        # Isolated synthetic keys, across distinct committed transactions.
        ip="fixture-"+uuid.uuid4().hex
        kind="fixture";identity="fixture@example.invalid"
        secret=signing_key()
        try:
            for i in range(11):
                with db() as c:allowed=admit(c,secret,kind,ip,identity)
                assert allowed==(i<10)
        finally:
            with db() as c:c.execute("DELETE FROM auth_rate_limits WHERE bucket_key IN (%s,%s)",
                    (bucket(secret,kind,ip),bucket(secret,kind,ip,identity)))
        print("Security smoke passed: password change, session revocation, CSRF policy, shared limiter.")
    finally:a.cleanup(db)

if __name__=="__main__":run()
