"""Interactive operator-only provisioning; does not open public registration."""
import getpass
from auth import normalize_email,password_hash
from database import db
from fastapi import HTTPException

def create(c,email,password):
    email=normalize_email(email)
    if not 12<=len(password)<=128:raise ValueError("Password must be 12–128 characters.")
    row=c.execute("""INSERT INTO users(email,password_hash) VALUES(%s,%s)
      ON CONFLICT(email) DO NOTHING RETURNING id""",(email,password_hash(password))).fetchone()
    if not row:raise ValueError("Account already exists; no data changed.")
    c.execute("INSERT INTO workspaces(owner_id) VALUES(%s)",(row["id"],))

if __name__=="__main__":
    try:
        email=input("Email: ")
        password=getpass.getpass("Password (12–128 characters): ")
        if password!=getpass.getpass("Confirm password: "):raise ValueError("Passwords do not match.")
        with db() as c:create(c,email,password)
        print("Account and personal workspace created.")
    except (HTTPException,ValueError) as exc:
        raise SystemExit(str(exc.detail) if isinstance(exc,HTTPException) else str(exc))
