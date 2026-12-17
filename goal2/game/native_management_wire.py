"""[designed: T170bj] Host validation of private standalone native edit replies."""

from goal2.engine.original_match import Image
from goal2.engine.original_match.image import COUNTRY_SIZE, PLAYER_SIZE
from goal2.game import engine_tables
from goal2.game.native_own_tactic import next_tactics, tactic_context
from goal2.game.native_player_name import rename_context, verify_name_edit
from goal2.game.native_position import position_codes, position_goal
from goal2.game.native_roster_move import move_context, pool_pick_context
from goal2.game.native_squad_menu import manager_roster
from goal2.game.native_team_tactic import team_tactic_context


def position_check(source, player, key):
    position, club = position_codes(source, player)
    expected = position_goal(position, club, key), club

    def verify(state, fields):
        if (set(fields) != {'position', 'club_position'}
                or any(type(code) is not int for code in fields.values())
                or (fields['position'], fields['club_position']) != expected):
            raise ValueError('position codes differ')
        if position_codes(state, player) != expected:
            raise ValueError('saved position codes differ')

    return verify


def roster_check(source, first, second):
    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    roster, squad, pool = move_context(image, (first, second))
    swapped = {first: second, second: first}
    expected = tuple(sorted(swapped.get(word, word) for word in block)
                     for block in (squad[:11], squad[11:], pool))
    exchange = first in pool or second in pool

    def verify(state, fields):
        if set(fields) != {'refusal'}:
            raise ValueError('invalid roster result fields')
        refusal = fields['refusal']
        if refusal is not None:
            if not exchange or refusal not in ('finals', 'tour') or state is not None:
                raise ValueError('invalid roster refusal')
            return
        image = Image.from_state(state, tables)
        if manager_roster(image) != roster:
            raise ValueError('roster manager context differs')
        actual_squad, actual_pool = roster.words(lambda at, size: image.memory[at:at + size])
        if tuple(sorted(block) for block in (actual_squad[:11], actual_squad[11:], actual_pool)) != expected:
            raise ValueError('returned roster membership differs from the requested move')

    return verify


def pool_pick_check(source, player):
    pool_pick_context(Image.from_state(source, engine_tables.load()), player)

    def verify(state, fields):
        if set(fields) != {'refusal'} or fields['refusal'] not in (None, 'finals', 'tour') or state is not None:
            raise ValueError('invalid pool permission result')

    return verify


def own_tactic_check(source, player, element):
    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    context = tactic_context(image, player)
    _, _, player_at, country_at = context
    expected_record = image.memory[player_at:player_at + PLAYER_SIZE]
    default = image.memory[country_at + 0x2D]
    expected_record[0x0F], setting = next_tactics(expected_record[0x0F], default, element)

    def verify(state, fields):
        if set(fields) != {'setting'} or fields['setting'] is not setting:
            raise ValueError('the personal setting differs from the expected cycle')
        edited = Image.from_state(state, tables)
        if tactic_context(edited, player) != context:
            raise ValueError('the tactic manager or player context differs')
        if (edited.memory[player_at:player_at + PLAYER_SIZE] != expected_record
                or edited.memory[country_at + 0x2D] != default):
            raise ValueError('the saved personal tactic record differs')

    return verify


def team_tactic_check(source, country, element):
    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    context, row = team_tactic_context(image, element, country)
    country_at = context[3]
    expected_record = image.memory[country_at:country_at + COUNTRY_SIZE]
    bit = 1 << (element - 1)
    expected_record[0x2D] ^= bit
    enabled = bool(expected_record[0x2D] & bit)

    def verify(state, fields):
        if set(fields) != {'enabled'} or fields['enabled'] is not enabled:
            raise ValueError('the team tactic outcome differs from the expected toggle')
        edited = Image.from_state(state, tables)
        if team_tactic_context(edited, element, country) != (context, row):
            raise ValueError('the team tactic manager or row differs')
        if edited.memory[country_at:country_at + COUNTRY_SIZE] != expected_record:
            raise ValueError('the saved country record differs from the expected toggle')

    return verify


def fixture_watch_check(source, number):
    """[designed: T354, #570] The tick is one byte: the fixture record's mark, 0xFF to 0xFE or back. Every other byte of the
    career and its identity are the source's (the host recomputes the expected mark itself)."""
    from goal2.game.native_fixture_watch import AUTO, WATCH, watch_context

    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    _, at, mark = watch_context(image, number)
    expected = WATCH if mark == AUTO else AUTO

    def verify(state, fields):
        # the fixture is bound into the request (as a rename's player and text): the reply's own field is the new tick
        if set(fields) != {'watch'} or fields['watch'] is not (expected == WATCH):
            raise ValueError('the fixture tick differs from the expected toggle')
        edited = Image.from_state(state, tables)
        if edited.load != image.load or edited.header != image.header:
            raise ValueError('the fixture tick changed the save identity')
        if watch_context(edited, number)[1:] != (at, expected):
            raise ValueError('the ticked fixture differs')
        before, after = bytes(image.memory), bytes(edited.memory)
        if before[:at] != after[:at] or before[at + 1:] != after[at + 1:] or after[at] != expected:
            raise ValueError('the fixture tick changed other career bytes')

    return verify


def friendly_edit_check(source, number, opponent=None):
    """[designed: T357, #571] A cancel or a rearrange of the manager's own friendly: the fixture's record and the two opponents' lists are exactly the
    original fixture list's edit and nothing else of the lists or the fixtures differs (`native_friendly_edit.verify_edit`); a refused rearrange (the
    original keeps the friendly cancelled) carries no state."""
    from goal2.game.native_friendly_edit import expected_edit, verify_edit

    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    expected_edit(image, number, opponent)          # the request is refused before any pipe when it is not for an editable friendly

    def verify(state, fields):
        if (set(fields) != {'kind', 'refused'} or type(fields['kind']) is not int or type(fields['refused']) is not bool):
            raise ValueError('invalid friendly edit result fields')
        if fields['refused']:
            if opponent is None or state is not None or fields['kind'] != 0:
                raise ValueError('invalid friendly refusal')
            return
        if state is None or fields['kind'] != (0 if opponent is None else 1):
            raise ValueError('the friendly edit outcome differs from the request')
        verify_edit(image, Image.from_state(state, tables), number, opponent)

    return verify


def player_name_check(source, player, text):
    """[designed: T341] The original's F2 left exactly the name its rule gives for the typed text, and nothing but that
    player's name entry and the flag differs (`verify_name_edit`)."""
    tables = engine_tables.load()
    image = Image.from_state(source, tables)
    roster, words, _, expected = rename_context(image, player, text)

    def verify(state, fields):
        if set(fields) != {'name'} or fields['name'] != expected:
            raise ValueError('the new name differs from the original\'s rule')
        edited = Image.from_state(state, tables)
        if manager_roster(edited) != roster:
            raise ValueError('the name manager context differs')
        if roster.words(lambda at, size: edited.memory[at:at + size]) != words:
            raise ValueError('the manager squad or pool differs')
        from goal2.core.views import Memory
        if Memory(edited).raw_player_name(player) != expected:
            raise ValueError('the saved name differs')
        verify_name_edit(image, edited, player)

    return verify
