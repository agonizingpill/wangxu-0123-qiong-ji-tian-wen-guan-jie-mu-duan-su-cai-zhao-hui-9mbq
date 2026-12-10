"""Install stable fixtures and replay the actual command handlers."""
import json
from pathlib import Path

from domain import programs, rights, channels, packages, screenings
from runtime.errors import BusinessError

DATA = Path(__file__).resolve().parents[1] / "fixtures" / "desk.json"
MODULES = {
    'programs': programs,
    'rights': rights,
    'channels': channels,
    'packages': packages,
    'screenings': screenings,
}


def samples():
    return json.loads(DATA.read_text(encoding="utf-8"))


def seed(conn):
    source = samples()
    for key, module in MODULES.items():
        record = source[key]
        if module.current(conn, record["ref"]) is None:
            module.apply(conn, record, "operator")
    return {"examples": len(source), "desk": 'screen-1'}


def demo(conn):
    source = samples()
    target = source['screenings']["ref"]
    clean = screenings.inspect(conn, {"ref": target}, "viewer")
    changed = {**source['rights'], **{'valid': False}, "ref": "correction-example"}
    dirty = rights.apply(conn, changed, "operator")
    reference = source['programs']["ref"]
    stop = programs.withdraw(conn, {"ref": reference, "expected_revision": 1, "reason": "source change"}, "admin")
    now = screenings.inspect(conn, {"ref": target}, "viewer")
    return {"result": clean, "dirty": dirty, "source_revision": stop, "current_view": now}
