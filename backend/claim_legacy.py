"""Local administrator-only migration of all quarantined legacy conversations."""
import argparse
from auth import db, normalize_email
from lifecycle import lifecycle_lock

def claim(email, confirm=False):
    with db() as c:
        lifecycle_lock(c,exclusive=True)
        user=c.execute("SELECT w.id,u.email FROM users u JOIN workspaces w ON w.owner_id=u.id AND w.kind='personal' WHERE email=%s",(normalize_email(email),)).fetchone()
        if not user: raise SystemExit('Register the intended owner first.')
        # Validate every pre-existing edge. A partial or inconsistent migration must not expose data.
        bad=c.execute("""
            SELECT ch.id FROM chats ch JOIN chats p ON p.id=ch.parent_id
            WHERE ch.workspace_id IS DISTINCT FROM p.workspace_id
            LIMIT 1
        """).fetchone()
        if bad: raise SystemExit('Inconsistent chat ownership; migration refused. Inspect the database.')
        bad=c.execute("""
            SELECT ch.id FROM chats ch LEFT JOIN messages m ON m.id=ch.fork_id
            LEFT JOIN chats source ON source.id=m.chat_id
            WHERE ch.parent_id IS NOT NULL AND (m.id IS NULL OR source.workspace_id IS DISTINCT FROM ch.workspace_id)
            LIMIT 1
        """).fetchone()
        if bad: raise SystemExit('Invalid fork reference; migration refused.')
        bad=c.execute("""
            SELECT a.id FROM artifacts a JOIN chats b ON b.id=a.branch_id JOIN chats p ON p.id=a.parent_id
            LEFT JOIN artifacts prev ON prev.id=a.supersedes_id
            LEFT JOIN artifacts nxt ON nxt.id=a.superseded_by
            WHERE b.workspace_id IS DISTINCT FROM p.workspace_id OR b.parent_id IS DISTINCT FROM p.id
            OR (prev.id IS NOT NULL AND (prev.parent_id<>a.parent_id OR prev.branch_id<>a.branch_id))
            OR (nxt.id IS NOT NULL AND (nxt.parent_id<>a.parent_id OR nxt.branch_id<>a.branch_id))
            LIMIT 1
        """).fetchone()
        if bad: raise SystemExit('Inconsistent artifact ownership or provenance; migration refused.')
        count=c.execute('SELECT count(*) AS n FROM chats WHERE workspace_id IS NULL').fetchone()['n']
        print(f'{count} unowned conversations; target workspace #{user["id"]}, account {user["email"]}.')
        if not confirm:
            print('Preview only. Add --confirm to assign ALL unowned conversations to this account.')
            return
        if not count:
            print('Nothing to migrate.')
            return
        c.execute('UPDATE chats SET workspace_id=%s WHERE workspace_id IS NULL',(user['id'],))
        # Check deferred graph constraints before reporting completion.
        c.execute('SET CONSTRAINTS ALL IMMEDIATE')
    print(f'Assigned {count} conversations. Messages, artifacts, revisions and usage are unchanged.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--email',required=True)
    parser.add_argument('--confirm',action='store_true')
    args=parser.parse_args()
    claim(args.email,args.confirm)
