"""Local accounts, password hashing and revocable cookie JWT sessions."""
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import jwt
from fastapi import APIRouter, HTTPException, Request, Response, Depends
from permissions import guard,require_capability
from auth_limiter import admit
from pydantic import BaseModel, Field

router = APIRouter(prefix='/auth', tags=['authentication'])
COOKIE = 'branchmerge_session'
TTL = 3600
LOCAL_ORIGINS = {'http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:8000', 'http://127.0.0.1:8000'}

def allowed_origins(env=None):
    env=os.environ if env is None else env
    production=env.get("APP_ENV","development")=="production"
    raw=env.get("AUTH_ALLOWED_ORIGINS","").strip()
    if not raw:
        if production:raise RuntimeError("Configure AUTH_ALLOWED_ORIGINS for production.")
        return set(LOCAL_ORIGINS)
    origins=set()
    for item in raw.split(","):
        origin=item.strip()
        try:
            url=urlsplit(origin)
            # Access port to also validate malformed port syntax.
            _=url.port
            valid=(url.scheme in ("https",) if production else url.scheme in ("http","https"))
            valid=valid and bool(url.hostname) and url.username is None and url.password is None and not any((url.path,url.query,url.fragment))
            valid=valid and origin==f"{url.scheme}://{url.netloc}" and "*" not in origin and not any(c.isspace() for c in origin)
        except ValueError:valid=False
        if not valid:raise RuntimeError("AUTH_ALLOWED_ORIGINS must contain exact origins, without paths or wildcards.")
        origins.add(origin)
    return origins

ORIGINS=allowed_origins()
ISSUER = 'branchmerge'
AUDIENCE = 'branchmerge-web'
KDF_SLOTS = threading.BoundedSemaphore(2)

def signing_key():
    if os.getenv('APP_ENV')=='production' and os.getenv('AUTH_COOKIE_SECURE','false').lower()!='true':
        raise RuntimeError('Production requires AUTH_COOKIE_SECURE=true.')
    key = os.getenv('JWT_SECRET','')
    if len(key.encode()) < 32 or key.startswith('replace-me'):
        raise RuntimeError('Set JWT_SECRET in .env to a fresh random secret of at least 32 bytes.')
    return key

from database import db

def normalize_email(value):
    email = value.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or len(email)>254:
        raise HTTPException(422,'Enter a valid email address.')
    return email

def password_hash(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    if not KDF_SLOTS.acquire(timeout=5):
        raise HTTPException(503,'Authentication is busy. Try again shortly.')
    try:
        digest = hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=128*1024*1024, dklen=32)
    finally:
        KDF_SLOTS.release()
    return salt.hex()+':'+digest.hex()

def password_matches(password, encoded):
    try:
        salt, _ = encoded.split(':')
        return hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), encoded)
    except (ValueError, TypeError):
        return False

# Fixed dummy salt/hash shape: unknown emails incur the same KDF work.
DUMMY_HASH = '00'*16+':'+ '00'*32

def issue_token(user_id, session_id, now=None):
    now = now or datetime.now(timezone.utc)
    return jwt.encode({'sub':str(user_id),'jti':session_id,'iat':now,
        'exp':now+timedelta(seconds=TTL),'iss':ISSUER,'aud':AUDIENCE}, signing_key(), algorithm='HS256')

def decode_token(token):
    try:
        claims = jwt.decode(token,signing_key(),algorithms=['HS256'],issuer=ISSUER,audience=AUDIENCE,
            options={'require':['exp','iat','sub','jti','iss','aud']})
        uid = int(claims['sub'])
        if uid <= 0 or uid >= 2**63: raise ValueError('invalid subject')
        return uid, str(uuid.UUID(claims['jti']))
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise HTTPException(401,'Session expired or invalid. Sign in again.') from None

def require_origin(request: Request):
    # Cookies are same-site; explicit Origin validation blocks sibling-origin CSRF.
    if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') not in ORIGINS:
        raise HTTPException(403,'Request origin not allowed.')

def principal(request: Request):
    require_origin(request)
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401,'Sign in to continue.')
    uid, sid = decode_token(token)
    with db() as c:
        row = c.execute("""SELECT u.id,u.email,w.id AS workspace_id,s.id AS session_id
            FROM users u JOIN workspaces w ON w.owner_id=u.id AND w.kind='personal' JOIN auth_sessions s ON s.user_id=u.id
            WHERE u.id=%s AND s.id=%s AND s.expires_at>now() AND s.revoked_at IS NULL""",(uid,sid)).fetchone()
    if not row: raise HTTPException(401,'Session expired or invalid. Sign in again.')
    return row

def selected_access(request: Request,user=Depends(principal)):
    value=request.headers.get('X-Workspace-ID')
    if value is None:scope=user['workspace_id']
    else:
        try:
            scope=int(value)
            if not 0<scope<2**63:raise ValueError()
        except ValueError:raise HTTPException(422,"Invalid workspace ID.") from None
    with db() as c:return guard(c,scope,user['id'])

def workspace(access=Depends(selected_access)):
    return access['id']

def write_workspace(access=Depends(selected_access)):
    return require_capability(access,"write")['id']

def review_workspace(access=Depends(selected_access)):
    return require_capability(access,"review")['id']

def manage_workspace(access=Depends(selected_access)):
    return require_capability(access,"manage")['id']

def public_user(user):
    return {k:user[k] for k in ('id','email','workspace_id')}

def session(c,user,response):
    sid = str(uuid.uuid4())
    c.execute("INSERT INTO auth_sessions(id,user_id,expires_at) VALUES(%s,%s,now()+interval '1 hour')",(sid,user['id']))
    response.set_cookie(COOKIE,issue_token(user['id'],sid),max_age=TTL,httponly=True,
        secure=os.getenv('AUTH_COOKIE_SECURE','false').lower()=='true',samesite='strict',path='/')
    response.headers['Cache-Control']='no-store'
    return public_user(user)

def throttle(request,kind,email):
    # Never trust client-supplied forwarding headers directly.
    ip=request.client.host if request.client else "unknown"
    # Commit unsuccessful admissions too, so repeated denied attempts remain counted.
    with db() as c:allowed=admit(c,signing_key(),kind,ip,email)
    if not allowed:
        raise HTTPException(429,"Too many authentication attempts. Try again in 5 minutes.",
                            headers={"Retry-After":"300"})

class Credentials(BaseModel):
    email: str=Field(min_length=1,max_length=254)
    password: str=Field(min_length=1,max_length=128)

@router.post('/register')
def register(p:Credentials,request:Request,response:Response):
    require_origin(request)
    if os.getenv('ALLOW_REGISTRATION','true').lower()!='true':
        raise HTTPException(403,'Registration is disabled.')
    email=normalize_email(p.email)
    throttle(request,'register',email)
    if len(p.password)<12: raise HTTPException(422,'Use at least 12 password characters.')
    encoded=password_hash(p.password)
    with db() as c:
        row=c.execute('INSERT INTO users(email,password_hash) VALUES(%s,%s) ON CONFLICT(email) DO NOTHING RETURNING id,email',(email,encoded)).fetchone()
        if not row: raise HTTPException(409,'Unable to register this email. Try signing in.')
        row['workspace_id']=c.execute('INSERT INTO workspaces(owner_id) VALUES(%s) RETURNING id',(row['id'],)).fetchone()['id']
        return session(c,row,response)

@router.post('/login')
def login(p:Credentials,request:Request,response:Response):
    require_origin(request)
    email=normalize_email(p.email)
    throttle(request,'login',email)
    with db() as c:
        row=c.execute("SELECT u.*,w.id AS workspace_id FROM users u JOIN workspaces w ON w.owner_id=u.id AND w.kind='personal' WHERE email=%s FOR UPDATE OF u",(email,)).fetchone()
        valid=password_matches(p.password,row['password_hash'] if row else DUMMY_HASH)
        if not valid or not row: raise HTTPException(401,'Invalid email or password.')
        # Replace current browser session, if present, without revoking other devices.
        previous=request.cookies.get(COOKIE)
        if previous:
            try:
                old_uid, old_sid=decode_token(previous)
                c.execute('UPDATE auth_sessions SET revoked_at=now() WHERE id=%s AND user_id=%s',(old_sid,old_uid))
            except HTTPException: pass
        c.execute('DELETE FROM auth_sessions WHERE user_id=%s AND expires_at<=now()',(row['id'],))
        return session(c,row,response)

@router.get('/me')
def me(response:Response,user=Depends(principal)):
    response.headers['Cache-Control']='no-store'
    return public_user(user)

@router.post('/logout')
def logout(response:Response,user=Depends(principal)):
    with db() as c:
        c.execute('UPDATE auth_sessions SET revoked_at=now() WHERE id=%s AND user_id=%s',(user['session_id'],user['id']))
    response.delete_cookie(COOKIE,path='/',httponly=True,samesite='strict',secure=os.getenv('AUTH_COOKIE_SECURE','false').lower()=='true')
    response.headers['Cache-Control']='no-store'
    return {'status':'signed out'}


class PasswordChange(BaseModel):
    current_password:str=Field(min_length=1,max_length=128)
    new_password:str=Field(min_length=12,max_length=128)

@router.post('/password')
def change_password(p:PasswordChange,request:Request,response:Response,user=Depends(principal)):
    throttle(request,"password",user["email"])
    if p.current_password==p.new_password:
        raise HTTPException(422,"Choose a different password.")
    with db() as c:
        row=c.execute("SELECT password_hash FROM users WHERE id=%s FOR UPDATE",(user["id"],)).fetchone()
        active=c.execute("""SELECT id FROM auth_sessions WHERE id=%s AND user_id=%s
            AND revoked_at IS NULL AND expires_at>now() FOR UPDATE""",
            (user["session_id"],user["id"])).fetchone()
        if not row or not active:raise HTTPException(401,"Session expired. Sign in again.")
        if not password_matches(p.current_password,row["password_hash"]):
            raise HTTPException(401,"Current password is incorrect.")
        c.execute("UPDATE users SET password_hash=%s WHERE id=%s",(password_hash(p.new_password),user["id"]))
        c.execute("UPDATE auth_sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL",(user["id"],))
    response.delete_cookie(COOKIE,path='/',httponly=True,samesite='strict',secure=os.getenv('AUTH_COOKIE_SECURE','false').lower()=='true')
    response.headers["Cache-Control"]="no-store"
    return {"status":"password_changed","sign_in_required":True}
