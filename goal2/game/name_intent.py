"""[designed: #1144] Explicit pool renames take precedence over generated display names."""

import hashlib
import re

from goal2.engine.original_match.image import N_PLAYERS
from goal2.game.pool_names import FIRST

_DIGEST = re.compile(r'[0-9a-f]{64}')


def name_fingerprint(name):
    return hashlib.sha256(name.encode('utf-8')).hexdigest()


def validate(values):
    if not isinstance(values, dict) or any(
            type(word) is not int or not FIRST <= word < N_PLAYERS
            or not isinstance(digest, str) or not _DIGEST.fullmatch(digest)
            for word, digest in values.items()):
        raise ValueError('invalid native pool rename intent')
    return dict(values)


def from_data(values):
    if not isinstance(values, dict) or any(type(word) is not str or len(word) != 4 or not word.isascii() or not word.isdecimal()
                                           for word in values):
        raise ValueError('invalid native pool rename intent')
    return validate({int(word): digest for word, digest in values.items()})


def from_events(events):
    intents = {}
    for event in events:
        if event['kind'] != 'player_name':
            continue
        data = event['data']
        word, initial, surname = data['player'], data['initial'], data['name']
        if type(word) is int and FIRST <= word < N_PLAYERS and isinstance(initial, str) and isinstance(surname, str):
            intents[word] = name_fingerprint(f'{initial} {surname}')
    return intents
