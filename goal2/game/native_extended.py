"""[designed: owner, 2026-12-13, #1103; T334] The optional 22-place squad of a native career.

[designed: owner, 2026-12-04; T316] A new career starts at 22: the country's twenty and two empty places.
[designed: owner, 2026-12-13] That start is required for m3 on native careers too. The overlay is the Python route's
(`goal2/game/extended_squad.py`, docs/extended-squads.md): the DOS layout (twenty and eighty) is never widened, so a native
career holds the capacity and the extra places beside its engine state, and its `.g2game` document carries them
only when the capacity is not twenty (an ordinary twenty-place save keeps its encoding).

[designed: T334] This slice holds empty places only: a place filled with a player is refused until a match plays it
(slice 2), so no extra is ever silently ignored.
"""

CAPACITIES = (20, 22)
START_CAPACITY = 22
FIELDS = {'capacity', 'players'}


def validate(capacity, slots):
    """The (capacity, slots) pair as a checked tuple, or ValueError."""
    if type(capacity) is not int or capacity not in CAPACITIES:
        raise ValueError('squad capacity must be 20 or 22')
    if not isinstance(slots, (list, tuple)) or len(slots) != capacity - 20:
        raise ValueError('extra squad places differ from capacity')
    if any(word is not None for word in slots):
        raise ValueError('a filled extra squad place is not playable yet')
    return capacity, tuple(slots)


def resized(capacity, slots, new):
    """Capacity `new`, the filled places kept first (all empty in this slice)."""
    validate(capacity, slots)
    if type(new) is not int or new not in CAPACITIES:
        raise ValueError('squad capacity must be 20 or 22')
    return validate(new, (None,) * (new - 20))


def to_data(capacity, slots):
    """The document member, or None for an ordinary twenty."""
    capacity, slots = validate(capacity, slots)
    return None if capacity == 20 else {'capacity': capacity, 'players': list(slots)}


def from_data(data):
    """(capacity, slots) from a document member."""
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError('extended squad has missing or unknown fields')
    if type(data['capacity']) is not int or data['capacity'] != 22:
        raise ValueError('extended squad data requires 22 places')
    return validate(data['capacity'], data['players'])
