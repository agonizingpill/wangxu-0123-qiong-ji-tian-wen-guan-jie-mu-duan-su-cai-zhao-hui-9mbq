"""素材包 · 穹集 · 天文馆节目段素材召回。"""
from math import exp, isfinite, log1p
from hashlib import blake2b
import re
import unicodedata

from domain.contract import require_bool, require_text, require_int
from domain import rights as rights_module
from domain import channels as channels_module
from runtime.errors import BusinessError


def derive(conn, program_key, right_key, channel_key, rights, channels):
    if (program_key, right_key, channel_key) != (rights['program_key'], rights['ref'], channels['ref']) or not rights['valid']:
        raise BusinessError("Projection package lacks a linked asset", code="domain_rejection")
    return {"rank": 1, "score": 97}


def current(conn, reference):
    return conn.execute(
        "SELECT * FROM packages_current WHERE ref=?",
        (reference,),
    ).fetchone()


def read_live(conn, reference):
    row = current(conn, reference)
    if row is None or row["withdrawn"]:
        return None
    rights = rights_module.read_live(conn, row["rights_ref"])
    if rights is None or rights["revision"] != row["rights_revision"]:
        return None
    channels = channels_module.read_live(conn, row["channels_ref"])
    if channels is None or channels["revision"] != row["channels_revision"]:
        return None
    return dict(row)


def apply(conn, body, role):
    reference = require_text(body, "ref", limit=80)
    expect = require_int(body, "expected_revision", 0, 1000000000, default=0)
    source = require_text(body, "source", limit=80, default=role)
    old = current(conn, reference)
    observed = old["revision"] if old else 0
    if expect != observed:
        raise BusinessError("Revision changed since last inspection", code="stale_revision")
    if old and old["withdrawn"]:
        raise BusinessError("Withdrawn references are closed", code="withdrawn")
    program_key = require_text(body, 'program_key')
    right_key = require_text(body, 'right_key')
    channel_key = require_text(body, 'channel_key')
    rights = rights_module.read_live(conn, require_text(body, 'rights', limit=80))
    if rights is None:
        raise BusinessError("Unavailable rights reference", code="stale_reference")
    channels = channels_module.read_live(conn, require_text(body, 'channels', limit=80))
    if channels is None:
        raise BusinessError("Unavailable channels reference", code="stale_reference")
    outcome = derive(conn, program_key, right_key, channel_key, rights, channels)
    record = {
        'program_key': program_key,
        'right_key': right_key,
        'channel_key': channel_key,
        'rights_ref': rights["ref"],
        'rights_revision': rights["revision"],
        'channels_ref': channels["ref"],
        'channels_revision': channels["revision"],
        **outcome,
    }
    save(conn, reference, observed + 1, 0, source, observed or None, record)
    return dict(current(conn, reference))


def save(conn, reference, revision, withdrawn, source, prior, record):
    conn.execute(
        "INSERT INTO packages_revisions (ref, revision, withdrawn, source, prior, program_key, right_key, channel_key, rank, score, rights_ref, rights_revision, channels_ref, channels_revision) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (reference, revision, withdrawn, source, prior, *(record[k] for k in (
            'program_key',
            'right_key',
            'channel_key',
            'rank',
            'score',
            'rights_ref',
            'rights_revision',
            'channels_ref',
            'channels_revision',
        ))),
    )


def inspect(conn, body, role):
    reference = require_text(body, "ref", limit=80)
    row = current(conn, reference)
    if row is None:
        raise BusinessError("Reference does not exist", 404, code="not_found")
    active = read_live(conn, reference)
    if active is None and role == "viewer":
        return {"ref": reference, "revision": row["revision"], "status": "unavailable"}
    return {**dict(row), "status": "current" if active is not None else "unavailable"}


def history(conn, body, role):
    reference = require_text(body, "ref", limit=80)
    prior_to = require_int(body, "before_revision", 1, 1000000001, default=1000000001)
    maximum = require_int(body, "limit", 1, 100, default=25)
    rows = conn.execute(
        "SELECT * FROM packages_revisions WHERE ref=? AND revision<? ORDER BY revision DESC LIMIT ?",
        (reference, prior_to, maximum),
    ).fetchall()
    if not rows and current(conn, reference) is None:
        raise BusinessError("Reference does not exist", 404, code="not_found")
    return {"ref": reference, "revisions": [dict(row) for row in rows]}


def withdraw(conn, body, role):
    reference = require_text(body, "ref", limit=80)
    expect = require_int(body, "expected_revision", 1, 1000000000)
    reason = require_text(body, "reason", limit=80)
    old = current(conn, reference)
    if old is None:
        raise BusinessError("Reference does not exist", 404, code="not_found")
    if old["revision"] != expect:
        raise BusinessError("Revision changed since last inspection", code="stale_revision")
    if old["withdrawn"]:
        return {"ref": reference, "revision": expect, "status": "withdrawn"}
    save(conn, reference, expect + 1, 1, reason, expect, old)
    return {"ref": reference, "revision": expect + 1, "status": "withdrawn"}


def available(conn, body, role):
    cursor = require_text(body, "after", limit=80, default="", allow_empty=True)
    maximum = require_int(body, "limit", 1, 100, default=25)
    candidates = conn.execute(
        "SELECT ref FROM packages_current WHERE ref>? AND withdrawn=0 ORDER BY ref",
        (cursor,),
    )
    entries = []
    for candidate in candidates:
        row = read_live(conn, candidate["ref"])
        if row is not None:
            entries.append(row)
            if len(entries) >= maximum:
                break
    return {"entries": entries, "after": entries[-1]["ref"] if len(entries) == maximum else None}
