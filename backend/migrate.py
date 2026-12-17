"""Transactionally apply immutable SQL migrations under a PostgreSQL advisory lock."""
import hashlib
import re
from pathlib import Path
from database import db

LOCK_ID=908732145
MIGRATIONS=Path(__file__).with_name("migrations")

def discover(directory=MIGRATIONS):
    files=sorted(Path(directory).glob("*.sql"))
    result=[]
    for path in files:
        match=re.fullmatch(r"(\d{4})_[a-z0-9_]+\.sql",path.name)
        if not match:raise RuntimeError("Invalid migration filename.")
        raw=path.read_bytes()
        result.append((int(match.group(1)),path.name,hashlib.sha256(raw).hexdigest(),raw.decode("utf-8")))
    if not result or [r[0] for r in result]!=list(range(1,len(result)+1)):
        raise RuntimeError("Missing or duplicate migration version.")
    return result

def apply(c,directory=MIGRATIONS):
    """Caller owns a transaction; ledger and DDL commit together or all roll back."""
    migrations=discover(directory)
    c.execute("SELECT pg_advisory_xact_lock(%s)",(LOCK_ID,))
    c.execute("""CREATE TABLE IF NOT EXISTS schema_migrations(
      version integer PRIMARY KEY,name text NOT NULL,checksum text NOT NULL,
      applied_at timestamptz NOT NULL DEFAULT now())""")
    applied=c.execute("SELECT version,name,checksum FROM schema_migrations ORDER BY version").fetchall()
    expected={v:(name,checksum) for v,name,checksum,_ in migrations}
    if [row["version"] for row in applied]!=list(range(1,len(applied)+1)):
        raise RuntimeError("Migration ledger is not contiguous.")
    for row in applied:
        if expected.get(row["version"])!=(row["name"],row["checksum"]):
            raise RuntimeError("Migration checksum mismatch or database is newer than application.")
    for v,name,checksum,sql in migrations[len(applied):]:
        c.execute(sql)
        c.execute("INSERT INTO schema_migrations(version,name,checksum) VALUES(%s,%s,%s)",(v,name,checksum))
    return migrations[-1][0]

def run():
    with db() as c:return apply(c)

def ready(c):
    records=c.execute("SELECT version,name,checksum FROM schema_migrations ORDER BY version").fetchall()
    return [(r["version"],r["name"],r["checksum"]) for r in records]==[r[:3] for r in discover()]

if __name__=="__main__":
    print("Schema version:",run())
