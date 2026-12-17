"""Workspace identity is server-resolved. Owner is implicit and immutable."""
from fastapi import HTTPException
import json

ROLE_CAPS={
    "owner":frozenset(("read","write","review","manage")),
    "admin":frozenset(("read","write","review","manage")),
    "editor":frozenset(("read","write")),
    "reviewer":frozenset(("read","review")),
    "viewer":frozenset(("read",)),
}
MEMBER_ROLES=("admin","editor","reviewer","viewer")

def can(role,capability):
    return capability in ROLE_CAPS.get(role,())

def may_manage_role(actor_role,target_role):
    # No one can manage the implicit owner. Only owner may grant/manage admins.
    return target_role in MEMBER_ROLES and (actor_role=="owner" or
        (actor_role=="admin" and target_role!="admin"))

def require_capability(access,capability):
    if not access:raise HTTPException(404,"Workspace not found.")
    if not can(access["role"],capability):raise HTTPException(403,"Your workspace role does not allow this action.")
    return access

def lookup(c,scope,user_id):
    if not user_id:return None
    return c.execute("""SELECT w.id,w.name,w.kind,w.owner_id,
        CASE WHEN w.owner_id=%s THEN 'owner' ELSE m.role END AS role
      FROM workspaces w LEFT JOIN workspace_members m ON m.workspace_id=w.id AND m.user_id=%s
      WHERE w.id=%s AND (w.owner_id=%s OR (w.kind='team' AND m.user_id IS NOT NULL))""",
      (user_id,user_id,scope,user_id)).fetchone()

def guard(c,scope,user_id,capability="read"):
    """Mutations call this again under the lifecycle gate in their own transaction."""
    return require_capability(lookup(c,scope,user_id),capability)

def audit(c,scope,actor,action,target_type,target_id,detail=None):
    c.execute("""INSERT INTO workspace_audit(workspace_id,actor_id,action,target_type,target_id,detail)
        VALUES(%s,%s,%s,%s,%s,%s::jsonb)""",
        (scope,actor,action,target_type,str(target_id),json.dumps(detail or {})))
