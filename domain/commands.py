"""CLI and HTTP command table for 穹集 · 天文馆节目段素材召回."""
from domain import programs, rights, channels, packages, screenings, reviews

ALL = ("viewer", "operator", "admin")
TEAM = ("operator", "admin")
ADMIN = ("admin",)

OPERATIONS = {
    'program': (programs.apply, TEAM),
    'inspect-program': (programs.inspect, ALL),
    'history-program': (programs.history, TEAM),
    'withdraw-program': (programs.withdraw, ADMIN),
    'list-program': (programs.available, ALL),
    'right': (rights.apply, TEAM),
    'inspect-right': (rights.inspect, ALL),
    'history-right': (rights.history, TEAM),
    'withdraw-right': (rights.withdraw, ADMIN),
    'list-right': (rights.available, ALL),
    'channel': (channels.apply, TEAM),
    'inspect-channel': (channels.inspect, ALL),
    'history-channel': (channels.history, TEAM),
    'withdraw-channel': (channels.withdraw, ADMIN),
    'list-channel': (channels.available, ALL),
    'package': (packages.apply, TEAM),
    'inspect-package': (packages.inspect, ALL),
    'history-package': (packages.history, TEAM),
    'withdraw-package': (packages.withdraw, ADMIN),
    'list-package': (packages.available, ALL),
    'screening': (screenings.apply, TEAM),
    'inspect-screening': (screenings.inspect, ALL),
    'history-screening': (screenings.history, TEAM),
    'withdraw-screening': (screenings.withdraw, ADMIN),
    'list-screening': (screenings.available, ALL),
    'open-review-group': (reviews.open, TEAM),
    'open-review-groups': (reviews.open_many, TEAM),
    'inspect-review-group': (reviews.inspect, ALL),
    'history-review-group': (reviews.history, TEAM),
    'withdraw-review-group': (reviews.withdraw, ADMIN),
    'list-review-group': (reviews.available, ALL),
    'submit-review-opinions': (reviews.submit, ALL),
    'inspect-review-opinions': (reviews.view, ALL),
}

# Reads and policy-sensitive outcomes observe the newest upstream versions.
NO_REPLAY = frozenset({
    'inspect-program',
    'history-program',
    'withdraw-program',
    'list-program',
    'right',
    'inspect-right',
    'history-right',
    'withdraw-right',
    'list-right',
    'inspect-channel',
    'history-channel',
    'withdraw-channel',
    'list-channel',
    'package',
    'inspect-package',
    'history-package',
    'withdraw-package',
    'list-package',
    'screening',
    'inspect-screening',
    'history-screening',
    'withdraw-screening',
    'list-screening',
    'open-review-group',
    'open-review-groups',
    'inspect-review-group',
    'history-review-group',
    'withdraw-review-group',
    'list-review-group',
    'inspect-review-opinions',
})


from domain import dome_recall
OPERATIONS['recall-dome-programs'] = (dome_recall.recall, ('viewer', 'operator', 'admin'))
NO_REPLAY = NO_REPLAY | {'recall-dome-programs'}
