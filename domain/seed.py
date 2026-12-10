"""Install stable fixtures and replay the actual command handlers."""
import json
from pathlib import Path

from domain import programs, rights, channels, packages, screenings, reviews

DATA = Path(__file__).resolve().parents[1] / "fixtures" / "desk.json"
REVIEW = Path(__file__).resolve().parents[1] / "fixtures" / "review.json"
MODULES = {
    'programs': programs,
    'rights': rights,
    'channels': channels,
    'packages': packages,
    'screenings': screenings,
}


def samples():
    return json.loads(DATA.read_text(encoding="utf-8"))


def review_samples():
    return json.loads(REVIEW.read_text(encoding="utf-8"))


def install(conn, source):
    for key, records in source.items():
        module = MODULES[key]
        for record in records:
            if module.current(conn, record["ref"]) is None:
                module.apply(conn, record, "operator")


def seed(conn):
    source = samples()
    for key, module in MODULES.items():
        record = source[key]
        if module.current(conn, record["ref"]) is None:
            module.apply(conn, record, "operator")
    return {"examples": len(source), "desk": 'screen-1'}


def seed_review(conn):
    """Install the 月海 blind-review catalog used by the review demonstration."""
    source = review_samples()
    install(conn, source)
    return {"programs": len(source['programs']), "packages": len(source['packages'])}


def demo(conn):
    source = samples()
    target = source['screenings']["ref"]
    clean = screenings.inspect(conn, {"ref": target}, "viewer")
    changed = {**source['rights'], **{'valid': False}, "ref": "correction-example"}
    dirty = rights.apply(conn, changed, "operator")
    reference = source['programs']["ref"]
    stop = programs.withdraw(conn, {"ref": reference, "expected_revision": 1, "reason": "source change"}, "admin")
    now = screenings.inspect(conn, {"ref": target}, "viewer")
    seed_review(conn)
    group = reviews.open(conn, {'ref': 'group-1', 'words': '月海', 'showing': '2026-12-18', 'layout': 'same'},
                         'operator')
    split = reviews.open(conn, {'ref': 'group-1-split', 'words': '月海', 'showing': '2026-12-18',
                                'layout': 'split'}, 'operator')
    seated = reviews.submit(conn, {'ref': 'group-1', 'opinions': [
        {'seat': 'A1', 'opinion': '东篇第二盘剪接偏紧'},
        {'seat': 'B2', 'opinion': '西篇收束完整'},
    ]}, 'viewer')
    return {"result": clean, "dirty": dirty, "source_revision": stop, "current_view": now,
            "review_group": group, "split_group": split, "review_opinions": seated}
