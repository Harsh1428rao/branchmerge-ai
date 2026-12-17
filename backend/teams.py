"""Shared workspace membership and single-use invitation codes."""
import hashlib
import secrets
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from auth import principal,normalize_email
from database import db
from lifecycle import lifecycle_lock
from permissions import guard,lookup,may_manage_role,can,audit

router=APIRouter(prefix="/workspaces",tags=["workspaces"])
MemberRole=Literal["admin","editor","reviewer","viewer"]

class TeamCreate(BaseModel):
    name:str=Field(min_length=1,max_length=100)
class InviteCreate(BaseModel):
    email:str=Field(min_length=1,max_length=254)
    role:MemberRole
class InviteAccept(BaseModel):
    token:str=Field(min_length=20,max_length=200)
class RoleChange(BaseModel):
    role:MemberRole

def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def cancel_member_jobs(c,scope,uid):
    c.execute("""UPDATE generation_jobs j SET status='cancelled',finished_at=now(),lease_until=NULL,
      error='Requester no longer has generation permission.'
      WHERE requested_by=%s AND status IN ('queued','running') AND EXISTS
      (SELECT 1 FROM chats ch WHERE ch.id=j.chat_id AND ch.workspace_id=%s)""",(uid,scope))

def team_access(c,scope,uid,capability="read"):
    row=guard(c,scope,uid,capability)
    if row["kind"]!="team":raise HTTPException(409,"Personal workspaces cannot have team members.")
    return row

def check_grant(actor,target):
    if not may_manage_role(actor,target):raise HTTPException(403,"Only the owner can grant or manage admin access.")

def member(c,scope,uid):
    row=lookup(c,scope,uid)
    if not row:raise HTTPException(404,"Member not found.")
    return row

@router.get('')
def workspaces(user=Depends(principal)):
    with db() as c:
        return c.execute("""SELECT w.id,w.name,w.kind,w.owner_id,
            CASE WHEN w.owner_id=%s THEN 'owner' ELSE m.role END AS role
          FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id AND m.user_id=%s
          WHERE w.owner_id=%s OR (w.kind='team' AND m.user_id IS NOT NULL)
          ORDER BY (w.kind='personal') DESC,w.id""",(user['id'],user['id'],user['id'])).fetchall()

@router.post('')
def create_team(p:TeamCreate,user=Depends(principal)):
    name=p.name.strip()
    if not name:raise HTTPException(422,"Enter a workspace name.")
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        row=c.execute("INSERT INTO workspaces(owner_id,kind,name) VALUES(%s,'team',%s) RETURNING id,name,kind,owner_id",(user['id'],name)).fetchone()
        row['role']='owner'
        audit(c,row['id'],user['id'],'workspace.create','workspace',row['id'])
        return row

@router.get('/{wid}/members')
def members(wid:int,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c)
        ws=guard(c,wid,user['id'])
        return c.execute("""SELECT u.id,u.email,'owner' AS role FROM users u WHERE u.id=%s
          UNION ALL SELECT u.id,u.email,m.role FROM workspace_members m JOIN users u ON u.id=m.user_id
          WHERE m.workspace_id=%s AND m.user_id<>%s AND %s='team'
          ORDER BY role,email""",(ws['owner_id'],wid,ws['owner_id'],ws['kind'])).fetchall()

@router.get('/{wid}/invites')
def invites(wid:int,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c)
        team_access(c,wid,user['id'],"manage")
        return c.execute("""SELECT id,email,role,created_by,created_at,expires_at,revoked_at,accepted_at
          FROM workspace_invites WHERE workspace_id=%s ORDER BY id DESC LIMIT 100""",(wid,)).fetchall()

@router.post('/{wid}/invites')
def invite(wid:int,p:InviteCreate,user=Depends(principal)):
    email=normalize_email(p.email)
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        ws=team_access(c,wid,user['id'],"manage")
        check_grant(ws['role'],p.role)
        target=c.execute("SELECT id FROM users WHERE email=%s",(email,)).fetchone()
        if target and lookup(c,wid,target['id']):raise HTTPException(409,"This account is already a member.")
        # Explicit revocation avoids silently replacing another manager's active invitation.
        if c.execute("""SELECT 1 FROM workspace_invites WHERE workspace_id=%s AND email=%s
           AND accepted_at IS NULL AND revoked_at IS NULL AND expires_at>now()""",(wid,email)).fetchone():
            raise HTTPException(409,"A live invitation already exists. Revoke it first.")
        token=secrets.token_urlsafe(32)
        row=c.execute("""INSERT INTO workspace_invites(workspace_id,email,role,token_hash,created_by,expires_at)
          VALUES(%s,%s,%s,%s,%s,now()+interval '48 hours')
          RETURNING id,email,role,expires_at""",(wid,email,p.role,token_digest(token),user['id'])).fetchone()
        audit(c,wid,user['id'],'invite.create','invite',row['id'],{'role':p.role})
        return {**row,'token':token}

@router.post('/accept')
def accept(p:InviteAccept,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        row=c.execute("""SELECT * FROM workspace_invites WHERE token_hash=%s AND accepted_at IS NULL
          AND revoked_at IS NULL AND expires_at>now() FOR UPDATE""",(token_digest(p.token.strip()),)).fetchone()
        # Avoid revealing an email/role on invalid, expired, revoked or mismatching codes.
        if not row or row['email']!=user['email']:raise HTTPException(404,"Invitation is invalid, expired, or not for this account.")
        wid=row['workspace_id']
        issuer=lookup(c,wid,row['created_by'])
        if not issuer or issuer['kind']!='team' or not may_manage_role(issuer['role'],row['role']):
            raise HTTPException(404,"Invitation is no longer valid.")
        if lookup(c,wid,user['id']):raise HTTPException(409,"You are already a member.")
        c.execute("INSERT INTO workspace_members(workspace_id,user_id,role) VALUES(%s,%s,%s)",(wid,user['id'],row['role']))
        c.execute("UPDATE workspace_invites SET accepted_at=now(),accepted_by=%s WHERE id=%s",(user['id'],row['id']))
        audit(c,wid,user['id'],'invite.accept','invite',row['id'],{'role':row['role']})
        return guard(c,wid,user['id'])

@router.post('/{wid}/invites/{iid}/revoke')
def revoke(wid:int,iid:int,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        ws=team_access(c,wid,user['id'],"manage")
        row=c.execute("SELECT * FROM workspace_invites WHERE workspace_id=%s AND id=%s",(wid,iid)).fetchone()
        if not row:raise HTTPException(404,"Invitation not found.")
        check_grant(ws['role'],row['role'])
        if row['accepted_at'] or row['revoked_at']:raise HTTPException(409,"Invitation is no longer pending.")
        c.execute("UPDATE workspace_invites SET revoked_at=now() WHERE id=%s",(iid,))
        audit(c,wid,user['id'],'invite.revoke','invite',iid)
        return {'revoked':iid}

@router.patch('/{wid}/members/{uid}')
def change_role(wid:int,uid:int,p:RoleChange,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        ws=team_access(c,wid,user['id'],"manage")
        target=member(c,wid,uid)
        if uid==user['id'] or target['role']=='owner':raise HTTPException(403,"Owner access and your own role cannot be changed here.")
        check_grant(ws['role'],target['role']);check_grant(ws['role'],p.role)
        c.execute("UPDATE workspace_members SET role=%s WHERE workspace_id=%s AND user_id=%s",(p.role,wid,uid))
        if not can(p.role,'write'):cancel_member_jobs(c,wid,uid)
        if p.role!='admin':
            c.execute("UPDATE workspace_invites SET revoked_at=now() WHERE workspace_id=%s AND created_by=%s AND accepted_at IS NULL AND revoked_at IS NULL",(wid,uid))
        audit(c,wid,user['id'],'member.role','member',uid,{'from':target['role'],'to':p.role})
        return {'id':uid,'role':p.role}

@router.delete('/{wid}/members/{uid}')
def remove(wid:int,uid:int,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        ws=team_access(c,wid,user['id'],"manage")
        target=member(c,wid,uid)
        if uid==user['id'] or target['role']=='owner':raise HTTPException(403,"The owner or your own account cannot be removed here.")
        check_grant(ws['role'],target['role'])
        cancel_member_jobs(c,wid,uid)
        c.execute("""UPDATE workspace_invites SET revoked_at=now() WHERE workspace_id=%s
          AND (created_by=%s OR email=(SELECT email FROM users WHERE id=%s))
          AND accepted_at IS NULL AND revoked_at IS NULL""",(wid,uid,uid))
        c.execute("DELETE FROM workspace_members WHERE workspace_id=%s AND user_id=%s",(wid,uid))
        audit(c,wid,user['id'],'member.remove','member',uid,{'role':target['role']})
        return {'removed':uid}

@router.get('/{wid}/audit')
def activity(wid:int,user=Depends(principal)):
    with db() as c:
        lifecycle_lock(c)
        guard(c,wid,user['id'])
        return c.execute("""SELECT id,actor_id,action,target_type,target_id,detail,created_at
          FROM workspace_audit WHERE workspace_id=%s ORDER BY id DESC LIMIT 100""",(wid,)).fetchall()
