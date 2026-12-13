"""[designed: owner, 2026-12-13, #1103; T334] The optional 22-place squad of a native career.

[designed: owner, 2026-12-04; T316] A new career starts at 22: the country's twenty and two empty places.
[designed: owner, 2026-12-13] That start is required for m3 on native careers too. The overlay is the Python route's
(`goal2/game/extended_squad.py`, docs/extended-squads.md): the DOS layout (twenty and eighty) is never widened, so a native
career holds the capacity and the extra places beside its engine state, and its `.g2game` document carries them
only when the capacity is not twenty (an ordinary twenty-place save keeps its encoding).

[designed: T334] Slice 1 held empty places only. [designed: T335] A place may be filled with a player of the manager's
made pool, outside the native twenty; the held match is configured with the filled words (`extra_players`,
goal2/engine/original_match/match.py `configure_route_entry`), so no extra is ever silently ignored. A round or a
management edit that takes a selected player out of the pool (a retirement, a transfer, a move into the twenty)
empties his place (`repaired`).
"""

CAPACITIES = (20, 22)
START_CAPACITY = 22
FIELDS = {'capacity', 'players'}


def words(state):
    """(the native twenty, the made pool) of the managed country in a native `state/2`: the words, in order."""
    from goal2.core.views import Memory, pool, squad
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    image = Image.from_state(state, engine_tables.load())
    country, = image.managed_countries()
    return ([row['player'] for row in squad(Memory(image), country)],
            [row['player'] for row in pool(image)['rows'] if row['player']])


def validate(capacity, slots, state=None):
    """The (capacity, slots) pair as a checked tuple, or ValueError. A filled place needs `state` to be checked against:
    a distinct word outside the native twenty and inside the made pool."""
    if type(capacity) is not int or capacity not in CAPACITIES:
        raise ValueError('squad capacity must be 20 or 22')
    if not isinstance(slots, (list, tuple)) or len(slots) != capacity - 20:
        raise ValueError('extra squad places differ from capacity')
    filled = [word for word in slots if word is not None]
    if any(type(word) is not int or not 1 <= word <= 3060 for word in filled) or len(set(filled)) != len(filled):
        raise ValueError('extra squad words must be distinct player words')
    if filled:
        if state is None:
            raise ValueError('a filled extra squad place is checked against the career state')
        core, made = words(state)
        if set(filled) & set(core) or not set(filled) <= set(made):
            raise ValueError('extra squad players must belong to the made pool, outside the twenty')
    return capacity, tuple(slots)


def resized(capacity, slots, new, state=None):
    """Capacity `new`; the filled places that still fit stay, in order, the rest of the places empty."""
    validate(capacity, slots, state)
    if type(new) is not int or new not in CAPACITIES:
        raise ValueError('squad capacity must be 20 or 22')
    return validate(new, (list(slots) + [None] * (new - 20))[:new - 20], state)


def fill(capacity, slots, slot, word, state):
    """`word` in place `slot` (0-based among the extra places), or the place emptied for None. The pool is not written:
    the overlay says who is selected."""
    validate(capacity, slots, state)
    if type(slot) is not int or not 0 <= slot < capacity - 20:
        raise ValueError('there is no such extra squad place')
    if word is None:
        return validate(capacity, [None if i == slot else w for i, w in enumerate(slots)], state)
    if word in slots:
        raise ValueError('that player already has an extra place')
    return validate(capacity, [word if i == slot else w for i, w in enumerate(slots)], state)


def repaired(capacity, slots, state):
    """The overlay as a changed `state` leaves it: a place whose player left the made pool or joined the twenty is empty."""
    if capacity not in CAPACITIES or not isinstance(slots, (list, tuple)) or len(slots) != capacity - 20:
        raise ValueError('extra squad places differ from capacity')
    slots = tuple(slots)
    if all(word is None for word in slots):
        return capacity, slots
    core, made = words(state)
    return capacity, tuple(word if word is not None and word in made and word not in core else None for word in slots)


def to_data(capacity, slots, state=None):
    """The document member, or None for an ordinary twenty."""
    capacity, slots = validate(capacity, slots, state)
    return None if capacity == 20 else {'capacity': capacity, 'players': list(slots)}


def from_data(data, state=None):
    """(capacity, slots) from a document member; filled places are checked against `state`."""
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise ValueError('extended squad has missing or unknown fields')
    if type(data['capacity']) is not int or data['capacity'] != 22:
        raise ValueError('extended squad data requires 22 places')
    return validate(data['capacity'], data['players'], state)
