"""[designed: T354, #570] One tick of the fixture list on another country's coming match: the fixture record's mark byte.

[confirmed: goal2-archaeology T146, F041 A, E044 `toggle-equivalence`] The original's own entry is 1771:7BA2's Enter on a pending
fixture of the list; its whole effect on the state is the first byte of the fixture record (DS:A92B's far pointer + 8 n - 8),
0xFF (an auto result) to 0xFE (to be watched) and back, up to the dead stack the list's frames leave below SP, which nothing
reads. So the tick is a one-byte state edit, as T146's handover says ("write the byte"); the host checks that one byte and nothing
else differs (`native_management_wire.fixture_watch_check`).

[confirmed: T146] It is for a pending fixture of two unmanaged countries, of the coming round or a later one of the stage [confirmed: opengoal2
98663526, `choose_matches_to_watch` 000E:0000; T406, #1229]: a mark of a later round stays in its record until that round is played; **never for a managed one**: 0xFF on
a managed fixture makes the route auto-result it, and a managed slot is 0xFE and always watched. The route then asks the watch question
of a ticked fixture (`214B:157C<0791:E86E`) and plays a computer-against-computer match with no managed side (`watch_keys`).
"""
from goal2.core.views import Memory, native_stage_fixtures
from goal2.engine.original_match import Image
from goal2.engine.original_match.image import FIXTURE_SIZE, FIXTURES_PTR
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.game import engine_tables
from goal2.game.season import canonical_hash

AUTO, WATCH = 0xFF, 0xFE


def watch_context(image, number):
    """(the managed country, the record's mark address, its mark) for a fixture the player may tick; ValueError otherwise."""
    if type(number) is not int or number < 1:
        raise ValueError('Select a fixture of this stage.')
    country, = image.managed_countries()
    rows = {row['fixture_id']: row for row in native_stage_fixtures(image, country)}
    if number not in rows:
        raise ValueError('That match is not to come in this stage.')
    fixture = Memory(image).fixture(number)
    if rows[number]['own'] or country in (fixture['a'], fixture['b']):
        raise ValueError('Your own matches are always watched.')
    at = image.far(FIXTURES_PTR) + FIXTURE_SIZE * (number - 1)
    mark = image.memory[at]
    if mark not in (AUTO, WATCH) or at + FIXTURE_SIZE > MEM_SIZE:
        raise ValueError('That match has been played.')
    return country, at, mark


def toggle_fixture_watch(state, number):
    """A verified private candidate: the state with the fixture's mark toggled."""
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    _, at, mark = watch_context(image, number)
    image.memory[at] = WATCH if mark == AUTO else AUTO
    result = image.state(tables)
    return dict(state=result, input_hash=canonical_hash(state), output_hash=canonical_hash(result),
                fixture=number, watch=mark == AUTO)


def verify_fixture_watch_edit(original, edited):
    """[designed: T354] The campaign's check of a `fixture-watch` edit, which does not know the fixture: exactly one byte of the
    career differs, and it is the mark of one fixture still to come in the stage, 0xFF to 0xFE or back."""
    if original.load != edited.load or original.header != edited.header or len(original.memory) != len(edited.memory):
        raise ValueError('The fixture tick changed the save identity.')
    changed = [at for at, (a, b) in enumerate(zip(original.memory, edited.memory)) if a != b]
    if len(changed) != 1:
        raise ValueError('The fixture tick must change exactly one byte.')
    base, size = original.far(FIXTURES_PTR), FIXTURE_SIZE
    at = changed[0]
    if (at - base) % size or {original.memory[at], edited.memory[at]} != {AUTO, WATCH}:
        raise ValueError('The fixture tick must toggle one fixture mark.')
    number = (at - base) // size + 1
    if watch_context(original, number)[1:] != (at, original.memory[at]):
        raise ValueError('The fixture tick is for a fixture the player cannot tick.')
