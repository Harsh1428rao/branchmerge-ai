"""HTTP cookie client for local disposable integration fixtures."""
import json
import secrets
import uuid
import http.cookiejar
import urllib.request
import urllib.error

BASE='http://127.0.0.1:8000'
ORIGIN='http://127.0.0.1:5173'

class Client:
    def __init__(self):
        self.jar=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.user=None
        self.workspace_id=None
        self.email=f'test-{uuid.uuid4().hex}@example.invalid'
        self.password=secrets.token_urlsafe(24)

    def request(self,path,method='GET',body=None,expected=200,origin=ORIGIN):
        headers={'Content-Type':'application/json'}
        if self.workspace_id is not None:headers['X-Workspace-ID']=str(self.workspace_id)
        if origin is not None: headers['Origin']=origin
        req=urllib.request.Request(BASE+path,method=method,data=json.dumps(body).encode() if body is not None else None,headers=headers)
        try:
            with self.opener.open(req,timeout=90) as r:
                code=r.status;raw=r.read().decode()
        except urllib.error.HTTPError as e:
            code=e.code;raw=e.read().decode()
        try: data=json.loads(raw)
        except ValueError: data=raw
        assert code==expected,(path,code,data)
        return data

    def register(self):
        self.user=self.request('/auth/register','POST',{'email':self.email,'password':self.password})
        return self.user

    def login(self):
        return self.request('/auth/login','POST',{'email':self.email,'password':self.password})

    def cleanup(self,db):
        if not self.user:return
        # Only delete this script's explicitly registered, random account.
        with db() as c:
            row=c.execute('SELECT id FROM users WHERE id=%s AND email=%s',(self.user['id'],self.email)).fetchone()
            if not row:return
            w=self.user['workspace_id']
            if c.execute('SELECT 1 FROM chats WHERE workspace_id=%s LIMIT 1',(w,)).fetchone():
                print('Fixture account retained because test conversations still exist:',self.email)
                return
            c.execute('DELETE FROM workspaces WHERE id=%s AND owner_id=%s',(w,self.user['id']))
            c.execute('DELETE FROM users WHERE id=%s',(self.user['id'],))
