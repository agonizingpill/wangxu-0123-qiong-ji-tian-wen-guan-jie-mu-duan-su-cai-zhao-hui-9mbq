"""盲评派片与席意见 · 穹集 · 天文馆节目段素材召回.

派片
----
馆员从球幕节目检索（`recall-dome-programs`）为盲评会开组。检索结果里排名最高的
节目作为「东篇」，其后第一个*不同节目且标题仍含检索词*的结果作为「西篇」。同一
节目即使登记了多个素材包也不能同时占两席，因为四席各取首选时全都会落在排名最前
的东篇；而失去放映权的西篇也不能由一条不相关的节目顶替。若检索里拿不到两篇互不
相同且都命中检索词的节目，或任一篇没有放映权，就不开组。开组后任一篇的素材包、
版权、通道或节目失效，该组同样关闭。

每组两桌、每桌两席，东篇和西篇各占两席：

- `same` 布局：A 桌两席都看东篇，B 桌两席都看西篇；同桌两人可核对同一处剪接。
- `split` 布局：每桌各有一席看东篇、一席看西篇；每桌都能讨论两篇的差别。

派片只做一次检索与一次目录扫描，四席结果直接由这次扫描得出，因此连续开组可在
毫秒级完成。

席意见
------
评委凭席号交意见。意见以（组号, 席号）为唯一键，重复提交、两桌并发提交或断线
后以同一幂等键重试都只会覆盖该席，不会重复计票。查询时每席的意见都归到该席实
看的篇目；没有交意见的席留空。
"""
import json

from domain import dome_recall
from domain.contract import require_int, require_text
from runtime.errors import BusinessError

SIDES = ('east', 'west')
DESKS = ('A', 'B')
SEATS = ('A1', 'A2', 'B1', 'B2')
LAYOUTS = ('same', 'split')

_SEAT_MAP = {
    'same': {'A1': ('A', 'east'), 'A2': ('A', 'east'),
             'B1': ('B', 'west'), 'B2': ('B', 'west')},
    'split': {'A1': ('A', 'east'), 'A2': ('A', 'west'),
              'B1': ('B', 'east'), 'B2': ('B', 'west')},
}


def current(conn, reference):
    return conn.execute(
        'SELECT * FROM review_current WHERE ref=?',
        (reference,),
    ).fetchone()


def _episode_word(title):
    has_east = '东' in title
    has_west = '西' in title
    if has_east and not has_west:
        return 'east'
    if has_west and not has_east:
        return 'west'
    return None


def candidates(conn, words, showing):
    """Pick the east and west episodes for one search from the live catalog.

    ``search`` already filters out expired or invalid rights, insufficient
    projection width and too-small audience slots.  The highest ranked entry is
    taken as the east episode; the west episode is the highest ranked entry
    that (1) belongs to a different program and (2) matches the search term.
    Requirement (2) stops an unrelated program from silently filling the west
    seats when the true west episode has lost its screening right; without a
    matching second episode the group is refused.  When the two chosen titles
    explicitly name 东 and 西 the names decide which is which.
    """
    body = {'words': words, 'constellation': words, 'showing': showing}
    ranked = dome_recall.search(conn, body)
    if ranked['status'] != 'available':
        raise BusinessError('Group needs both licensed episodes', code='unlicensed')
    query = dome_recall.tokens(words)
    assets = ranked['assets']
    first = ranked['order'][0]
    west = next((key for key in ranked['order']
                 if assets[key].program_ref != assets[first].program_ref
                 and query <= dome_recall.tokens(assets[key].title)), None)
    if west is None:
        raise BusinessError('Group needs both licensed episodes', code='unlicensed')
    east = first
    if _episode_word(assets[east].title) == 'west' and _episode_word(assets[west].title) == 'east':
        east, west = west, east
    return _asset_candidate(assets[east]), _asset_candidate(assets[west])


def _asset_candidate(asset):
    return {'program_ref': asset.program_ref,
            'package_key': asset.storage_key,
            'screening': asset.screening,
            'title': asset.title}


def _seat_plan(east, west, layout):
    episodes = {'east': east, 'west': west}
    return {seat: {'desk': desk, 'side': side, **episodes[side]}
            for seat, (desk, side) in _SEAT_MAP[layout].items()}


def _layout(body):
    layout = body.get('layout', body.get('mode', 'same'))
    if not isinstance(layout, str) or layout not in LAYOUTS:
        raise BusinessError('layout expects same or split', 400, code='invalid_field')
    return layout


def _check_showing(showing):
    if dome_recall.parse_date(showing) is None:
        raise BusinessError('showing expects an ISO date', 400, code='invalid_field')


def save(conn, reference, revision, withdrawn, source, prior, record):
    conn.execute(
        'INSERT INTO review_revisions (ref, revision, withdrawn, source, prior, words, showing, layout, seats) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (reference, revision, withdrawn, source, prior, *(record[k] for k in (
            'words',
            'showing',
            'layout',
            'seats',
        ))),
    )


def _live_assets(conn, showing):
    return [asset for asset in dome_recall.inventory(conn) if asset.end_date >= showing]


def _render(conn, row, assets):
    """Render one revision from a live catalog; None when any seat lost its episode."""
    if row is None or row['withdrawn']:
        return None
    stored = json.loads(row['seats'])
    live = {(asset.program_ref, asset.storage_key): asset for asset in assets}
    seats = {}
    for seat in SEATS:
        assignment = stored.get(seat)
        if assignment is None:
            return None
        asset = live.get((assignment['program_ref'], assignment['package_key']))
        if asset is None or asset.title != assignment['title']:
            return None
        seats[seat] = {'desk': assignment['desk'], 'side': assignment['side'],
                       'title': asset.title, 'package_key': asset.storage_key,
                       'screening': asset.screening}
    if sum(1 for seat in SEATS if seats[seat]['side'] == 'east') != 2:
        return None
    if sum(1 for seat in SEATS if seats[seat]['side'] == 'west') != 2:
        return None
    desks = {}
    for desk in DESKS:
        members = [seat for seat in SEATS if seats[seat]['desk'] == desk]
        if len(members) != 2:
            return None
        sides = sorted(seats[seat]['side'] for seat in members)
        desks[desk] = {'seats': members, 'sides': sides,
                       'mode': 'same' if sides[0] == sides[1] else 'split'}
    return {'ref': row['ref'], 'revision': row['revision'], 'status': 'open',
            'words': row['words'], 'showing': row['showing'], 'layout': row['layout'],
            'desks': desks, 'seats': seats}


def read(conn, reference, assets=None):
    row = current(conn, reference)
    if row is None:
        return None
    if assets is None:
        showing = dome_recall.parse_date(row['showing'])
        assets = _live_assets(conn, showing) if showing else []
    return _render(conn, row, assets)


def open(conn, body, role):
    reference = require_text(body, 'ref', limit=80)
    expect = require_int(body, 'expected_revision', 0, 1000000000, default=0)
    source = require_text(body, 'source', limit=80, default=role)
    words = require_text(body, 'words')
    showing = require_text(body, 'showing', limit=10)
    layout = _layout(body)
    _check_showing(showing)
    old = current(conn, reference)
    observed = old['revision'] if old else 0
    if expect != observed:
        raise BusinessError('Revision changed since last inspection', code='stale_revision')
    if old and old['withdrawn']:
        raise BusinessError('Withdrawn references are closed', code='withdrawn')
    east, west = candidates(conn, words, showing)
    record = {'words': words, 'showing': showing, 'layout': layout,
              'seats': json.dumps(_seat_plan(east, west, layout),
                                  ensure_ascii=False, sort_keys=True)}
    save(conn, reference, observed + 1, 0, source, observed or None, record)
    if observed:
        # A re-plan starts a fresh assignment round; earlier seat opinions
        # refer to the seats' previous episodes and must not be mixed in.
        conn.execute('DELETE FROM review_opinions WHERE ref=?', (reference,))
    assets = _live_assets(conn, dome_recall.parse_date(showing))
    return _render(conn, current(conn, reference), assets)


def open_many(conn, body, role):
    """Open a run of fresh groups from one shared search and catalog scan."""
    source = require_text(body, 'source', limit=80, default=role)
    words = require_text(body, 'words')
    showing = require_text(body, 'showing', limit=10)
    layout = _layout(body)
    _check_showing(showing)
    refs = body.get('refs')
    if refs is None:
        prefix = require_text(body, 'prefix', limit=70, default='group-')
        count = require_int(body, 'count', 1, 1000)
        refs = [f'{prefix}{number:03d}' for number in range(1, count + 1)]
    if not isinstance(refs, list) or not 1 <= len(refs) <= 1000:
        raise BusinessError('refs expects 1 to 1000 references', 400, code='invalid_field')
    references = []
    for item in refs:
        if not isinstance(item, str) or not 1 <= len(item.strip()) <= 80:
            raise BusinessError('refs expects 1 to 80 character references', 400, code='invalid_field')
        references.append(item.strip())
    if len(set(references)) != len(references):
        raise BusinessError('refs must be unique', 400, code='invalid_field')
    east, west = candidates(conn, words, showing)
    plan = json.dumps(_seat_plan(east, west, layout),
                      ensure_ascii=False, sort_keys=True)
    groups = []
    for reference in references:
        if current(conn, reference) is not None:
            raise BusinessError(f'Reference {reference} already exists', code='stale_revision')
        record = {'words': words, 'showing': showing, 'layout': layout, 'seats': plan}
        save(conn, reference, 1, 0, source, None, record)
    assets = _live_assets(conn, dome_recall.parse_date(showing))
    for reference in references:
        groups.append(_render(conn, current(conn, reference), assets))
    return {'groups': groups, 'count': len(groups)}


def inspect(conn, body, role):
    reference = require_text(body, 'ref', limit=80)
    row = current(conn, reference)
    if row is None:
        raise BusinessError('Reference does not exist', 404, code='not_found')
    active = read(conn, reference)
    if active is None and role == 'viewer':
        return {'ref': reference, 'revision': row['revision'], 'status': 'unavailable'}
    if active is None:
        return {**dict(row), 'status': 'unavailable'}
    return {**dict(row), 'status': 'open', 'desks': active['desks'], 'seats': active['seats']}


def history(conn, body, role):
    reference = require_text(body, 'ref', limit=80)
    prior_to = require_int(body, 'before_revision', 1, 1000000001, default=1000000001)
    maximum = require_int(body, 'limit', 1, 100, default=25)
    rows = conn.execute(
        'SELECT * FROM review_revisions WHERE ref=? AND revision<? ORDER BY revision DESC LIMIT ?',
        (reference, prior_to, maximum),
    ).fetchall()
    if not rows and current(conn, reference) is None:
        raise BusinessError('Reference does not exist', 404, code='not_found')
    return {'ref': reference, 'revisions': [dict(row) for row in rows]}


def withdraw(conn, body, role):
    reference = require_text(body, 'ref', limit=80)
    expect = require_int(body, 'expected_revision', 1, 1000000000)
    reason = require_text(body, 'reason', limit=80)
    old = current(conn, reference)
    if old is None:
        raise BusinessError('Reference does not exist', 404, code='not_found')
    if old['revision'] != expect:
        raise BusinessError('Revision changed since last inspection', code='stale_revision')
    if old['withdrawn']:
        return {'ref': reference, 'revision': expect, 'status': 'withdrawn'}
    save(conn, reference, expect + 1, 1, reason, expect, old)
    return {'ref': reference, 'revision': expect + 1, 'status': 'withdrawn'}


def available(conn, body, role):
    cursor = require_text(body, 'after', limit=80, default='', allow_empty=True)
    maximum = require_int(body, 'limit', 1, 100, default=25)
    candidates_list = conn.execute(
        'SELECT ref FROM review_current WHERE ref>? AND withdrawn=0 ORDER BY ref',
        (cursor,),
    )
    entries = []
    for candidate in candidates_list:
        row = read(conn, candidate['ref'])
        if row is not None:
            entries.append(row)
            if len(entries) >= maximum:
                break
    return {'entries': entries, 'after': entries[-1]['ref'] if len(entries) == maximum else None}


def _opinions(conn, reference):
    return {row['seat']: dict(row) for row in conn.execute(
        'SELECT seat, episode, title, package_key, screening, extension, opinion, source, recorded_at FROM review_opinions WHERE ref=?',
        (reference,),
    )}


def _submitted(body):
    """Normalise a single-seat submission or a list of seat submissions."""
    raw = body.get('opinions')
    if raw is None and 'seat' in body:
        raw = [{'seat': body.get('seat'), 'opinion': body.get('opinion'),
                'extension': body.get('extension')}]
    if not isinstance(raw, list) or not raw:
        raise BusinessError('opinions expects a non-empty list', 400, code='invalid_field')
    entries = {}
    for item in raw:
        if not isinstance(item, dict):
            raise BusinessError('opinions expects objects', 400, code='invalid_field')
        seat = require_text(item, 'seat', limit=20)
        opinion = require_text(item, 'opinion')
        extension = item.get('extension')
        if extension is not None:
            if not isinstance(extension, str) or len(extension) > 400:
                raise BusinessError('extension expects text of at most 400 characters', 400, code='invalid_field')
            extension = extension.strip() or None
        value = {'opinion': opinion, 'extension': extension}
        if seat in entries and entries[seat] != value:
            raise BusinessError(f'Conflicting opinions for seat {seat}', 400, code='invalid_field')
        entries[seat] = value
    return entries


def submit(conn, body, role):
    """Record seat opinions; each seat holds at most one opinion per group."""
    reference = require_text(body, 'ref', limit=80)
    source = require_text(body, 'source', limit=80, default=role)
    entries = _submitted(body)
    group = read(conn, reference)
    if group is None:
        if current(conn, reference) is None:
            raise BusinessError('Reference does not exist', 404, code='not_found')
        raise BusinessError('Group is not open', code='unavailable')
    seats = group['seats']
    for seat in entries:
        if seat not in seats:
            raise BusinessError(f'Unknown seat {seat}', 400, code='invalid_field')
    for seat, value in entries.items():
        assignment = seats[seat]
        conn.execute(
            'INSERT INTO review_opinions (ref, seat, revision, episode, title, package_key, screening, extension, opinion, source) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) '
            'ON CONFLICT(ref, seat) DO UPDATE SET revision=excluded.revision, episode=excluded.episode, '
            'title=excluded.title, package_key=excluded.package_key, screening=excluded.screening, '
            'extension=excluded.extension, opinion=excluded.opinion, source=excluded.source, '
            'recorded_at=CURRENT_TIMESTAMP',
            (reference, seat, group['revision'], assignment['side'], assignment['title'],
             assignment['package_key'], assignment['screening'], value['extension'],
             value['opinion'], source),
        )
    return report(conn, reference)


def report(conn, reference, assets=None):
    """Every seat with the episode it actually watched and its opinion, or blank.

    Every opinion is attributed from the episode the database recorded with it
    at submission time, never from a later re-plan of the group.  An
    unsubmitted seat shows the episode from the current plan and a blank
    opinion; an unavailable group has neither.
    """
    group = read(conn, reference, assets)
    stored = _opinions(conn, reference)
    seats = {}
    for seat in SEATS:
        plan = group['seats'][seat] if group else None
        opinion = stored.get(seat)
        if opinion is not None:
            seats[seat] = {
                'desk': plan['desk'] if plan is not None and opinion['episode'] == plan['side'] else seat[0],
                'episode': opinion['episode'],
                'title': opinion['title'],
                'package_key': opinion['package_key'],
                'screening': opinion['screening'],
                'extension': opinion['extension'],
                'opinion': opinion['opinion'],
                'source': opinion['source'],
                'recorded_at': opinion['recorded_at'],
            }
        elif plan is not None:
            seats[seat] = {'desk': plan['desk'], 'episode': plan['side'], 'title': plan['title'],
                           'package_key': plan['package_key'], 'screening': plan['screening'],
                           'extension': None, 'opinion': None}
        else:
            seats[seat] = {'desk': seat[0], 'episode': None, 'title': None,
                           'package_key': None, 'screening': None,
                           'extension': None, 'opinion': None}
    return {'ref': reference, 'revision': group['revision'] if group else None,
            'status': 'open' if group else 'unavailable', 'seats': seats}


def view(conn, body, role):
    refs = body.get('refs')
    if refs is None:
        reference = require_text(body, 'ref', limit=80)
        if current(conn, reference) is None:
            raise BusinessError('Reference does not exist', 404, code='not_found')
        return report(conn, reference)
    if not isinstance(refs, list) or not 1 <= len(refs) <= 1000:
        raise BusinessError('refs expects 1 to 1000 references', 400, code='invalid_field')
    reports = []
    for item in refs:
        if not isinstance(item, str) or not 1 <= len(item.strip()) <= 80:
            raise BusinessError('refs expects 1 to 80 character references', 400, code='invalid_field')
        reference = item.strip()
        if current(conn, reference) is None:
            raise BusinessError(f'Reference {reference} does not exist', 404, code='not_found')
        reports.append(report(conn, reference))
    return {'groups': reports, 'count': len(reports)}
