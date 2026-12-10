"""Fuse title and sky region channels for rights-safe dome program selection."""
from dataclasses import dataclass
from datetime import date
import re
import unicodedata

from domain import channels, packages, programs, rights, screenings
from domain.contract import require_int, require_text


@dataclass(frozen=True)
class Asset:
    screening: str
    title: str
    storage_key: str
    publisher: str
    seats: int
    width: int
    end_date: date
    source: tuple
    program_key: str = ""
    program_ref: str = ""


def tokens(value):
    text = unicodedata.normalize('NFKC', value).casefold()
    return {part for part in re.findall(r'[a-z0-9]+|[\u3400-\u9fff]', text)}


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


INVENTORY_QUERY = """
SELECT s.ref AS screening, s.seats AS seats,
       p.ref AS storage_key, p.revision AS package_revision, p.program_key AS program_key,
       c.width AS width, c.revision AS channel_revision,
       g.ref AS program_ref, g.title AS title, g.revision AS program_revision,
       r.holder AS publisher, r.expires AS expires, r.revision AS rights_revision,
       r.valid AS valid
FROM screenings_current AS s
JOIN packages_current AS p
  ON p.ref=s.packages_ref AND p.withdrawn=0
JOIN rights_current AS r
  ON r.ref=p.rights_ref AND r.withdrawn=0
JOIN channels_current AS c
  ON c.ref=p.channels_ref AND c.withdrawn=0
JOIN programs_current AS g
  ON g.ref=r.programs_ref AND g.withdrawn=0
WHERE s.withdrawn=0
  AND p.revision=s.packages_revision
  AND r.revision=p.rights_revision
  AND c.revision=p.channels_revision
  AND g.revision=r.programs_revision
ORDER BY s.ref
"""


def inventory(conn):
    for row in conn.execute(INVENTORY_QUERY):
        expiry = parse_date(row['expires'])
        if not row['valid'] or not expiry:
            continue
        yield Asset(row['screening'], row['title'], row['storage_key'], row['publisher'],
                    row['seats'], row['width'], expiry,
                    (row['program_revision'], row['rights_revision'],
                     row['channel_revision'], row['package_revision']),
                    row['program_key'], row['program_ref'])


def overlaps(query, document):
    docs = tokens(document)
    return len(query & docs) / len(query | docs) if docs else 0.0


def fuse(eligible, words, constellation):
    channel_inputs = [
        (lambda asset: overlaps(words, asset.title), 1.0),
        (lambda asset: overlaps(constellation, asset.title + ' ' + asset.publisher), 0.65),
    ]
    weights = {}
    origins = {}
    for number, (metric, boost) in enumerate(channel_inputs, start=1):
        scored = [(metric(item), item.storage_key, item) for item in eligible]
        matches = sorted((item for item in scored if item[0] > 0), key=lambda item: (-item[0], item[1]))
        for rank, (_, identity, item) in enumerate(matches, start=1):
            weights[identity] = weights.get(identity, 0) + boost / (20 + rank)
            origins.setdefault(identity, []).append(number)
    order = sorted(weights, key=lambda key: (-weights[key], key))
    return weights, origins, order


def search(conn, body):
    """Return the full ranked catalog for one query without a display limit.

    ``recall`` truncates for presentation; planning a blind-review group needs
    the full order so a second, differently packaged program can still be found
    even when the head of the list repeats one program.
    """
    words = tokens(require_text(body, 'words'))
    constellation = tokens(require_text(body, 'constellation', default='', allow_empty=True))
    showing = parse_date(require_text(body, 'showing', limit=10))
    required_width = require_int(body, 'pixels', 1024, 20000, default=2048)
    required_seats = require_int(body, 'seats', 1, 500, default=25)
    if showing is None or not words:
        return {'status': 'needs_review', 'reason': 'missing_showing_or_terms',
                'programs': [], 'assets': [], 'order': []}
    eligible = [asset for asset in inventory(conn)
                if asset.end_date >= showing and asset.width >= required_width and asset.seats >= required_seats]
    weights, origins, order = fuse(eligible, words, constellation)
    assets = {asset.storage_key: asset for asset in eligible}
    return {'status': 'available' if order else 'no_license_match',
            'assets': assets, 'weights': weights, 'origins': origins, 'order': order,
            'eligible': eligible}


def recall(conn, body, role):
    limit = require_int(body, 'limit', 1, 20, default=6)
    ranked = search(conn, body)
    assets = ranked.get('assets', {})
    order = ranked.get('order', [])
    weights = ranked.get('weights', {})
    origins = ranked.get('origins', {})
    if ranked['status'] != 'available':
        return {'status': ranked['status'], 'programs': [], **(
            {'reason': ranked['reason']} if 'reason' in ranked else {})}
    return {'status': 'available',
            'programs': [{'screening': assets[key].screening, 'package': key, 'program': assets[key].program_ref,
                          'title': assets[key].title,
                          'held_through': assets[key].end_date.isoformat(), 'routes': origins[key],
                          'weight': round(weights[key], 6), 'revisions': assets[key].source}
                         for key in order[:limit]]}

