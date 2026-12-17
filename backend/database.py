"""Bounded psycopg pool for API and worker; standalone scripts use direct connections."""
import os
from contextlib import contextmanager

_pool = None

def pool_size():
    return max(2, min(32, int(os.getenv("DB_POOL_MAX", "8"))))

def start_pool():
    global _pool
    from psycopg_pool import ConnectionPool
    from psycopg.rows import dict_row
    pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=pool_size(),
                          timeout=10, max_waiting=64, kwargs={"row_factory":dict_row}, open=False)
    try:
        pool.open(wait=True, timeout=30)
    except Exception:
        pool.close()
        raise
    _pool=pool

def stop_pool():
    global _pool
    if _pool is not None:
        _pool.close()
        _pool=None

@contextmanager
def db():
    if _pool is not None:
        with _pool.connection() as c:
            yield c
    else:
        # Local maintenance commands and integration fixtures do not run an app lifespan.
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(os.environ["DATABASE_URL"],row_factory=dict_row) as c:
            yield c
