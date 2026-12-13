"""[designed: owner, 2026-12-13, #1103; T336] The selected extras of a 22-place squad in an engine decision payload.

[measured: T335, `goal2/tests/test_native_extended_match_t335.py`] A held match configured with `extra_players` lists
them in its decisions: `bench` is the physical nine plus the extras, `national_squad` is the twenty plus the extras, and
`positions` / `player_records` cover all of them. The native snapshots check a payload against the native twenty and
eighty (`prematch_view`, `stopped_snapshot`); the extras are pool words the DOS layout still holds in the pool, so the
split here lets those checks stay as strict as they were on the twenty.
"""


def split(data):
    """(eleven, physical bench, extras) of a decision payload; the extras are () without `national_squad`."""
    eleven, bench, national = data.get('eleven'), data.get('bench'), data.get('national_squad')
    if national is None:
        return eleven, bench, ()
    if (not isinstance(eleven, list) or not isinstance(bench, list) or not isinstance(national, list)
            or not 20 < len(national) <= 24 or len(bench) != len(national) - 11 or len(eleven) != 11
            or national[:11] != eleven or national[11:] != bench):
        raise ValueError('selected bench differs from the national squad')
    return eleven, bench[:9], tuple(national[20:])
