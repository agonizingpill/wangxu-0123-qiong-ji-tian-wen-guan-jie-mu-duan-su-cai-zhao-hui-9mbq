"""Open the small SQLite store and apply local migrations atomically."""
from collections import OrderedDict
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import threading

from runtime.errors import BusinessError

BASE = Path(__file__).resolve().parents[1]
DOMAIN = BASE / "domain"
_POOL = OrderedDict()
_POOL_LIMIT = 32
_POOL_LOCK = threading.RLock()


def location():
    return Path(os.environ.get("SERVICE_DATABASE", "./data/service.sqlite3"))


def statements(path):
    buffer = []
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        buffer.append(line)
        value = "".join(buffer)
        if sqlite3.complete_statement(value):
            yield value.strip()
            buffer.clear()
    if any(line.strip() and not line.lstrip().startswith("--") for line in buffer):
        raise RuntimeError(f"Incomplete SQL in {path.name}")


def initialize(conn):
    schema = DOMAIN / "schema.sql"
    migrations = sorted((DOMAIN / "migrations").glob("*.sql"))
    known = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_metadata'"
    ).fetchone()
    if known and not migrations and conn.execute(
        "SELECT 1 FROM service_metadata WHERE name='schema:domain'"
    ).fetchone():
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        for sql in statements(BASE / "runtime" / "schema.sql"):
            conn.execute(sql)
        for key, path in [("schema:domain", schema), *((f"schema:{p.name}", p) for p in migrations)]:
            if not path.is_file() or conn.execute(
                "SELECT 1 FROM service_metadata WHERE name=?", (key,),
            ).fetchone():
                continue
            for sql in statements(path):
                conn.execute(sql)
            conn.execute("INSERT INTO service_metadata VALUES (?, 'applied')", (key,))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _open(path):
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    if str(path) != ":memory:" and not Path(f"{path}-wal").exists() and not path.exists():
        # Create the store in WAL mode once, before the first pooled connection
        # pays for the one-time journal conversion under a write lock.
        with sqlite3.connect(path, timeout=8) as setup:
            setup.execute("PRAGMA journal_mode=WAL")
    conn = sqlite3.connect(path, timeout=8, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=8000")
    conn.execute("PRAGMA foreign_keys=ON")
    # WAL with NORMAL still commits atomically and survives process crashes;
    # only an OS or power loss may drop the newest transaction.  Planning a
    # run of review groups must commit in milliseconds, which FULL fsync and a
    # fresh connection's checkpoint-on-close cannot meet.
    conn.execute("PRAGMA synchronous=NORMAL")
    initialize(conn)
    return conn


def connect(path=None):
    """Return the cached connection for a store, opening it on first use.

    A fresh SQLite connection plus its WAL checkpoint on close costs several
    milliseconds on the supported filesystem, so one connection per store is
    kept open for the life of the process.  It is created with
    ``check_same_thread=False`` and every transaction holds ``_POOL_LOCK`` for
    its whole duration, so a connection is never used by two threads at once.
    """
    path = Path(path) if path is not None else location()
    key = str(path)
    with _POOL_LOCK:
        conn = _POOL.get(key)
        if conn is None:
            conn = _open(path)
            _POOL[key] = conn
            if len(_POOL) > _POOL_LIMIT:
                _, oldest = _POOL.popitem(last=False)
                oldest.close()
        else:
            _POOL.move_to_end(key)
        return conn


def forget(path=None):
    """Drop a cached connection (used when a store file is replaced)."""
    path = Path(path) if path is not None else location()
    with _POOL_LOCK:
        conn = _POOL.pop(str(path), None)
    if conn is not None:
        conn.close()


@contextmanager
def transaction(path=None, *, write=True):
    conn = connect(path)
    with _POOL_LOCK:
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield conn
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            raise BusinessError("This record conflicts with persistent constraints", code="constraint") from error
        except BaseException:
            conn.rollback()
            raise
