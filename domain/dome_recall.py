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


def tokens(value):
    text = unicodedata.normalize('NFKC', value).casefold()
    return {part for part in re.findall(r'[a-z0-9]+|[\u3400-\u9fff]', text)}


def parse_date(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def inventory(conn):
    for row in conn.execute("SELECT ref FROM screenings_current ORDER BY ref"):
        screening = screenings.read_live(conn, row['ref'])
        if screening is None:
            continue
        pack = packages.read_live(conn, screening['packages_ref'])
        grant = rights.read_live(conn, pack['rights_ref'])
        channel = channels.read_live(conn, pack['channels_ref'])
        episode = programs.read_live(conn, grant['programs_ref'])
        expiry = parse_date(grant['expires'])
        if not grant['valid'] or expiry is None:
            continue
        yield Asset(screening['ref'], episode['title'], pack['ref'], grant['holder'],
                    screening['seats'], channel['width'], expiry,
                    (episode['revision'], grant['revision'], channel['revision'], pack['revision']))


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


def recall(conn, body, role):
    words = tokens(require_text(body, 'words'))
    constellation = tokens(require_text(body, 'constellation', default='', allow_empty=True))
    showing = parse_date(require_text(body, 'showing', limit=10))
    required_width = require_int(body, 'pixels', 1024, 20000, default=2048)
    required_seats = require_int(body, 'seats', 1, 500, default=25)
    limit = require_int(body, 'limit', 1, 20, default=6)
    if showing is None or not words:
        return {'status': 'needs_review', 'reason': 'missing_showing_or_terms', 'programs': []}
    eligible = [asset for asset in inventory(conn)
                if asset.end_date >= showing and asset.width >= required_width and asset.seats >= required_seats]
    weights, origins, order = fuse(eligible, words, constellation)
    assets = {asset.storage_key: asset for asset in eligible}
    return {'status': 'available' if order else 'no_license_match',
            'programs': [{'screening': assets[key].screening, 'package': key, 'title': assets[key].title,
                          'held_through': assets[key].end_date.isoformat(), 'routes': origins[key],
                          'weight': round(weights[key], 6), 'revisions': assets[key].source}
                         for key in order[:limit]]}
