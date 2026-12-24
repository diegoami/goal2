"""[designed: T357, #571] Cancel or rearrange the manager's own friendly on the original's fixture list.

[confirmed: goal2-archaeology T146 (docs/handover/T146.md), F041 B, E044] The original does both inside `1771:7BA2` (the list of one country's
fixtures, S11), by keys: Enter on a pending friendly (kind 1) of the managed country's own list cancels it (kind := 0); Enter on a cancelled one
(kind 0) opens `1771:7A9A` rearrange_friendly, whose picker `1771:26B9` takes a country: the friendly is kind 1 again against that country, its first
byte 0xFE, and the two opponents' lists are corrected. The sealed port runs the same far call on a private frame with a scripted key queue
(`Script`), as `native_team_tactic` runs the tactic editor. This module is the rig's `Script`, `cursor_to`, `picker_to` and the two key lists,
taken into a host op (the rig, `experiments/E044-fixture-list-edits/fixture_list.py`, is not vendored).

A cancelled friendly makes the next press a `0791:BB2F` preparation (no match); a rearranged one stops at `0791:F1F6` with the new sides, kind 1.
"""
from goal2.core.views import (COUNTRY_NAMES, COUNTRY_ORDER, GROUP_TABLES, MANAGER_INITIALS, MANAGER_NAMES, Memory, PLAYER_INITIALS,
                              PLAYER_NAMES)
from goal2.engine.original_match import Image
from goal2.engine.original_match.image import (COUNTRIES_PTR, COUNTRY_SIZE, FIXTURE_SIZE, FIXTURES_PTR, GAME_PTR, MANAGERS_PTR, N_COUNTRIES,
                                                N_PLAYERS, NAME_LEN, PLAYER_SIZE, PLAYERS_PTR)
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.engine import PortMachine
from goal2.game import engine_tables
from goal2.game.native_squad_menu import KEY_ADDRESS, far_menu_call, install_menu_ports
from goal2.game.season import canonical_hash

LISTS_PTR = 0xA92F                  # [confirmed: globals.tsv, F023] far pointer to 128 lists of 36 words
LIST_WORDS = 36
ORDER_BY_CONTINENT, ORDER_BY_WORLD = 0x9C7E, 0x9BFD   # [confirmed: 26B9] the picker's country order, 1-based
UP, DOWN, HOME = 0xAC, 0xB1, 0xAB        # [confirmed: 214B:08DD's key map]
ENTER, ESC = 0x0D, 0x1B
LIST_CALL = '1771:7BA2'
RETURN_TO = '1771:2CE5'             # [confirmed: 26B9 mode 1 calls 7BA2 here] a return address the call never executes
DISPLAY_STUBS = ('1771:0AF8', '1771:1527')   # the two display routines the picker reaches
CANCELLED = 0
MANAGERS = 135                      # [confirmed: F024/F034] the coaches 1..128 and the managers 129..134, from word 0
GAME_BLOCK = 0x10E                  # [confirmed: F031, 1771:027B]
RNG_WORDS = (0x7B62, 0x8336)        # [confirmed: F004]
GROUPS_SIZE = 0x1C00                # [confirmed: F023, 1771:9028] two classes of 0xE00 bytes from [DS:A933]
# [T390, #1197] the far pointers the career is read through: they are saved with it, and nothing points them again on load
POINTERS = (COUNTRIES_PTR, PLAYERS_PTR, MANAGERS_PTR, GAME_PTR, FIXTURES_PTR, LISTS_PTR, GROUP_TABLES, COUNTRY_ORDER, COUNTRY_NAMES,
            PLAYER_NAMES, PLAYER_INITIALS, MANAGER_NAMES, MANAGER_INITIALS)


class Script:
    """The key service of the port: the queue, and every site that asked."""

    def __init__(self, keys, machine):
        self.queue = list(keys)
        self.machine = machine
        self.sites = []

    def keypressed(self, site):
        self.sites.append(('poll', site, None))
        return bool(self.queue)

    def key(self, site):
        if not self.queue:
            raise RuntimeError(f'the key script is exhausted at the read from {site}')
        key = self.queue.pop(0)
        self.sites.append(('read', site, key))
        self.machine.wr(KEY_ADDRESS, key | (key << 8))
        self.machine.set_reg('ax', (self.machine.reg('ax') & 0xFF00) | key)
        return key


def _word(image, at):
    return int.from_bytes(image.memory[at:at + 2], 'little')


def _list_at(image, country):
    return image.far(LISTS_PTR) + 2 * LIST_WORDS * country


def country_list(image, country):
    at = _list_at(image, country)
    return [_word(image, at + 2 * i) for i in range(LIST_WORDS)]


def picker_order(image):
    """[confirmed: 26B9] The picker's country order (1-based: index 0 is unused), the one `[game + 0x40]` selects."""
    by_world = image.memory[image.far(GAME_PTR) + 0x40]
    order = ORDER_BY_WORLD if by_world else ORDER_BY_CONTINENT
    return bytes(image.rd(order + i, 1) for i in range(129))


def friendly_context(image, number):
    """(the managed country, its fixture's record address, the record) for an own friendly the player may edit; ValueError otherwise.

    [confirmed: T146] A pending kind-1 fixture can be cancelled and a kind-0 one rearranged, both from the managed country's own list, any other
    fixture changes nothing; the managed slot is the one the coming call stops at."""
    if type(number) is not int or number < 1:
        raise ValueError('Select a friendly of this round.')
    country, = image.managed_countries()
    memory = Memory(image)
    record = memory.fixture(number)
    if country not in (record['a'], record['b']):
        raise ValueError('Only your own friendly can be cancelled or rearranged.')
    if record['kind'] not in (1, CANCELLED) or record['mark'] < 0xFE:
        raise ValueError('That match is not a friendly that can still be edited.')
    if number not in country_list(image, country):
        raise ValueError('That friendly is not in your list.')
    at = image.far(FIXTURES_PTR) + FIXTURE_SIZE * (number - 1)
    return country, at, record


def _window_top(entries):
    """[confirmed: 7BA2] The list screen starts at position 21 (1-based) and moves on to the first non-empty entry."""
    top = 21
    while top <= LIST_WORDS and entries[top - 1] == 0:
        top += 1
    if top > LIST_WORDS:
        raise ValueError('the list has no entry from position 21 on')
    return top


def cursor_to(image, country, number):
    """The keys that move the fixture list's cursor from its first row to the fixture's position."""
    entries = country_list(image, country)
    position = entries.index(number) + 1
    top = _window_top(entries)
    return [DOWN] * (position - top) if position >= top else [UP] * (top - position)


def picker_to(image, opponent):
    """[confirmed: 26B9] Home puts the picker on position 1; each Down moves one position on; Enter takes it."""
    order = picker_order(image)
    if type(opponent) is not int or opponent not in order[1:]:
        raise ValueError('That country is not in the picker.')
    return [HOME] + [DOWN] * (order.index(opponent, 1) - 1) + [ENTER]


def cancel_keys(image, country, number):
    return cursor_to(image, country, number) + [ENTER, ESC]


def rearrange_keys(image, country, number, opponent, *, refused=False):
    """Enter on the cancelled friendly opens the picker; the picker's country, a key for the refusal's message when it is refused, Esc from the list."""
    keys = cursor_to(image, country, number) + [ENTER] + picker_to(image, opponent)
    if refused:
        keys.append(ENTER)
    return keys + [ESC]


def _run(image, country, keys):
    machine = PortMachine(bytearray(image.memory), image.load)
    script = Script(keys, machine)
    install_menu_ports(machine, keys=script, display_stubs=DISPLAY_STUBS)
    far_menu_call(machine, LIST_CALL, (country,), RETURN_TO)
    if script.queue:
        raise RuntimeError(f'the call returned with keys left: {script.queue}')
    return machine.read(0, MEM_SIZE)


def edit_friendly(state, number, opponent=None):
    """A verified private candidate: the fixture list's own edit of one friendly of the manager. `opponent` None cancels a pending friendly,
    a country rearranges a cancelled one (the original refuses a country whose oldest list entry is still pending: `refused`, the friendly
    stays cancelled and the state is None)."""
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    country, at, record = friendly_context(image, number)
    cancelled = record['kind'] == CANCELLED
    if opponent is None:
        if cancelled:
            raise ValueError('That friendly is already cancelled.')
        memory = _run(image, country, cancel_keys(image, country, number))
        refused = False
    else:
        if not cancelled:
            raise ValueError('Cancel the friendly first.')
        if opponent == country:
            raise ValueError('Pick another country.')
        memory, refused = None, False
        for refusal in (False, True):
            try:
                memory = _run(image, country, rearrange_keys(image, country, number, opponent, refused=refusal))
            except RuntimeError:
                continue
            refused = refusal
            break
        if memory is None:
            raise RuntimeError('The original fixture list did not take the opponent.')
    edited = Image.from_state(state, tables)
    edited.memory[:MEM_SIZE] = memory
    after = Memory(edited).fixture(number)
    if refused or (opponent is not None and after['kind'] != 1):
        refused = True
        result = None
    else:
        result = edited.state(tables)
    kind = after['kind']
    return dict(state=result, input_hash=canonical_hash(state), output_hash=None if result is None else canonical_hash(result),
                fixture=number, opponent=opponent, kind=kind, refused=refused)


def _other_side(record, country):
    return 'b' if record['a'] == country else 'a'


def _list_with(entries, number, present):
    """[measured: T357, the reference state on the real route] A country's list is its fixture numbers in ascending order, right-aligned in 36 words
    (zeros first): the old opponent's list loses the number and the new one's gains it in place."""
    kept = sorted(word for word in entries if word and word != number)
    if present:
        kept = sorted(kept + [number])
    if len(kept) > LIST_WORDS:
        raise ValueError('the country has no room for the friendly')
    return [0] * (LIST_WORDS - len(kept)) + kept


def expected_edit(image, number, opponent=None):
    """(the fixture's record after the edit, {country: its list after}) as the original's list leaves them: a cancel sets the kind to 0 and no list
    changes (measured); a rearrange makes it kind 1 against `opponent` with its first byte 0xFE, takes the number from the old opponent's list and
    puts it in the new one's."""
    country, at, record = friendly_context(image, number)
    raw = bytearray(image.memory[at:at + FIXTURE_SIZE])
    if opponent is None:
        if record['kind'] == CANCELLED:
            raise ValueError('That friendly is already cancelled.')
        raw[2] = CANCELLED
        return bytes(raw), {}
    if record['kind'] != CANCELLED:
        raise ValueError('Cancel the friendly first.')
    if type(opponent) is not int or not 1 <= opponent <= 128 or opponent == country:
        raise ValueError('Pick another country.')
    side = _other_side(record, country)
    old = record[side]
    start = 4 if side == 'b' else 6
    raw[start:start + 2] = opponent.to_bytes(2, 'little')
    raw[2], raw[0] = 1, 0xFE
    lists = {old: _list_with(country_list(image, old), number, False)}
    if opponent != old:
        lists[opponent] = _list_with(country_list(image, opponent), number, True)
    return bytes(raw), lists


def career_blocks(image):
    """[T386, #1192] The career's own tables the fixture list never writes, as (name, start, size), and [T390, #1197] the pointers they are
    read through. [measured: T386, T390, the reference state and a new Denmark career] a cancel and a rearrange leave every one as it was."""
    far, data = image.far, image.DS * 16
    return (('players', far(PLAYERS_PTR), PLAYER_SIZE * N_PLAYERS), ('countries', far(COUNTRIES_PTR), COUNTRY_SIZE * N_COUNTRIES),
            ('game block', far(GAME_PTR), GAME_BLOCK), ('player surnames', far(PLAYER_NAMES), NAME_LEN * N_PLAYERS),
            ('player initials', far(PLAYER_INITIALS), N_PLAYERS), ('managers', far(MANAGERS_PTR), 3 * MANAGERS),
            ('manager names', far(MANAGER_NAMES), 13 * MANAGERS), ('manager initials', far(MANAGER_INITIALS), MANAGERS),
            ('group tables', far(GROUP_TABLES), GROUPS_SIZE),
            *(('random numbers', data + word, 2) for word in RNG_WORDS), *(('table pointers', data + word, 4) for word in POINTERS))


def verify_edit(source, edited, number, opponent=None):
    """[designed: T357] The host's check of a reply: against the source, the fixture's record and the two opponents' lists are exactly the original's
    edit (`expected_edit`), every other fixture record and every other list are the source's, and so are the identity and the career's own tables
    (`career_blocks`) [T386, #1192]. The rest is not compared: the edit leaves the original list's own work there (screen pages, the last key, the
    picker's cursor, dead stack) and installs it as the original would. [measured: #1192] Part of it is still there after the next press, which gave
    the same status and the same match with and without it."""
    if source.load != edited.load or source.header != edited.header or len(source.memory) != len(edited.memory):
        raise ValueError('the friendly edit changed the save identity')
    for name, start, size in career_blocks(source):
        if source.memory[start:start + size] != edited.memory[start:start + size]:
            raise ValueError(f'the friendly edit changed the {name}')
    record, lists = expected_edit(source, number, opponent)
    base = source.far(FIXTURES_PTR)
    at = base + FIXTURE_SIZE * (number - 1)
    if edited.memory[at:at + FIXTURE_SIZE] != record:
        raise ValueError('the edited fixture differs from the original list\'s edit')
    span = Memory(source).game(0x28, 2)
    for other in range(1, span):
        if other != number:
            there = base + FIXTURE_SIZE * (other - 1)
            if source.memory[there:there + FIXTURE_SIZE] != edited.memory[there:there + FIXTURE_SIZE]:
                raise ValueError('the friendly edit changed another fixture')
    for country in range(1, 129):
        want = lists.get(country, country_list(source, country))
        if country_list(edited, country) != want:
            raise ValueError('the friendly edit changed a fixture list it must not')


def verify_published_edit(original, edited, *, rearranged):
    """[designed: T357] The campaign's check of a `friendly-cancel` or `friendly-rearrange` edit, which does not know the fixture: exactly one fixture
    record of the career differs, and it is the manager's own friendly edited as the original's list edits it (`verify_edit`)."""
    base, span = original.far(FIXTURES_PTR), Memory(original).game(0x28, 2)
    changed = [n for n in range(1, span)
               if original.memory[base + FIXTURE_SIZE * (n - 1):base + FIXTURE_SIZE * n]
               != edited.memory[base + FIXTURE_SIZE * (n - 1):base + FIXTURE_SIZE * n]]
    if len(changed) != 1:
        raise ValueError('The friendly edit must change exactly one fixture.')
    number = changed[0]
    opponent = None
    if rearranged:
        country, _, record = friendly_context(original, number)
        after = Memory(edited).fixture(number)
        opponent = after[_other_side(record, country)]
    verify_edit(original, edited, number, opponent)
