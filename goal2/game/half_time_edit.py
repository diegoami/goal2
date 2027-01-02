"""[designed: T170aj/T170an/T170aq] Guard single edits at a legal stopped bench."""


def validate_edit(data, answer, *, mark_targets=None):
    """Check the public decision domain before the SDK consumes the answer."""
    if (data.get('context') != 'half_time' or data.get('substitutions_now') is not True
            or answer.get('edit_only') is not True):
        raise ValueError('Changes are unavailable at this stop.')
    if set(answer) == {'edit_only', 'tactics'}:
        return validate_tactic(answer['tactics'])
    _validate_bench_edit(data, answer, mark_targets)


def validate_names(data, answer):
    """[designed: T352, #1129; confirmed: goal2-archaeology T145] F2 at a stopped team menu: one current managed player (the
    eleven or the nine on the bench; a selected extra is in the engine's pool, which only the pre-match menu renames) and the
    text the original's editor can take. The engine's own check follows before it consumes the decision."""
    from goal2.game.native_player_name import validate_text
    if set(answer) != {'edit_only', 'names'} or answer['edit_only'] is not True:
        raise ValueError('Send only one new name.')
    names = answer['names']
    if not isinstance(names, dict) or len(names) != 1:
        raise ValueError('Choose one current managed player and a new name.')
    word, text = next(iter(names.items()))
    if not _current_player(data, word):
        raise ValueError('Choose one current managed player.')
    validate_text(text)


def extra_time_half(data):
    """[confirmed: Match._on_team_menu] The SDK publishes one of two stops."""
    half = data.get('half')
    if data.get('context') != 'extra_time' or type(half) is not int or half not in (1, 2):
        raise ValueError('An extra-time stop needs an exact half.')
    return half


def validate_extra_time(data, answer):
    """[confirmed: #679/#680] One tactics-only edit at either verified half."""
    extra_time_half(data)
    if set(answer) == {'edit_only', 'names'}:
        return validate_names(data, answer)
    if set(answer) != {'edit_only', 'tactics'} or answer['edit_only'] is not True:
        raise ValueError('Send only one extra-time team tactic.')
    validate_tactic(answer['tactics'])


def validate_tactic(values):
    if isinstance(values, dict) and len(values) == 1:
        element, value = next(iter(values.items()))
        # The worker receives map keys through JSON.
        if (type(value) is bool
                and ((type(element) is int and 1 <= element <= 8)
                     or (type(element) is str and len(element) == 1 and element in '12345678'))):
            return
    raise ValueError('Choose one team tactic.')


def validate_substitution(data, answer, *, mark_targets=None):
    """[confirmed: Match.answer/#695] One legal in-match edit without Play."""
    if data.get('context') != 'substitution' or data.get('substitutions_now') is not True:
        raise ValueError('A substitution is unavailable at this stop.')
    if set(answer) == {'edit_only', 'tactics'} and answer['edit_only'] is True:
        return validate_tactic(answer['tactics'])
    _validate_bench_edit(data, answer, mark_targets)


def _validate_bench_edit(data, answer, mark_targets):
    if set(answer) == {'edit_only', 'names'}:
        return validate_names(data, answer)
    if set(answer) == {'edit_only', 'positions'} and answer['edit_only'] is True:
        return validate_position(data, answer['positions'])
    if set(answer) in ({'edit_only', 'own_tactics'}, {'edit_only', 'marking'}):
        return validate_player_tactics(data, answer, mark_targets=mark_targets)
    _validate_pair(data, answer)


def validate_position(data, positions):
    if isinstance(positions, dict) and len(positions) == 1:
        word, position = next(iter(positions.items()))
        # [confirmed: Match.answer] Live position goals are numeric.
        if _current_player(data, word) and type(position) is int and 0 <= position <= 13:
            return
    raise ValueError('Choose one current managed player and a position from 0 to 13.')


def validate_player_tactics(data, answer, *, mark_targets=None, include_bench=False):
    from goal2.game.selected_bench import split

    eleven, bench, _ = split(data)
    if set(answer) == {'edit_only', 'own_tactics'} and answer['edit_only'] is True:
        choices = answer['own_tactics']
        if isinstance(choices, dict) and len(choices) == 1:
            word, tactics = next(iter(choices.items()))
            word = _player_word(word)
            if word > 0 and word in eleven + bench and isinstance(tactics, dict) and len(tactics) == 1:
                element, value = next(iter(tactics.items()))
                if (type(element) is int and 1 <= element <= 4
                        or type(element) is str and element in ('1', '2', '3', '4')):
                    if value is None or type(value) is bool:
                        return
        raise ValueError('Choose one current managed player and one own tactic.')
    if set(answer) == {'edit_only', 'marking'} and answer['edit_only'] is True:
        marking = answer['marking']
        if mark_targets is not None and isinstance(marking, dict) and len(marking) == 1:
            word, target = next(iter(marking.items()))
            word = _player_word(word)
            eligible = word > 0 and word in (eleven + bench if include_bench else eleven)
            if eligible and type(target) is int and target in mark_targets(word):
                return
        raise ValueError('Choose an eligible player and a current marking target.')
    raise ValueError('Send only one player tactic or marking choice.')


def _player_word(word):
    if type(word) is str and 1 <= len(word) <= 4 and word[0] != '0' and word.isascii() and word.isdecimal():
        return int(word)
    return word if type(word) is int else 0


def _current_player(data, word):
    word = _player_word(word)
    return word > 0 and word in data['eleven'] + data['bench']


def _validate_pair(data, answer):
    if set(answer) != {'edit_only', 'substitutions'} or answer['edit_only'] is not True:
        raise ValueError('Send only one substitution.')
    pairs = answer['substitutions']
    if (not isinstance(pairs, list) or len(pairs) != 1 or not isinstance(pairs[0], list)
            or len(pairs[0]) != 2 or any(type(word) is not int or word <= 0 for word in pairs[0])):
        raise ValueError('Choose one outgoing and one incoming player.')
    outgoing, incoming = pairs[0]
    if outgoing not in data['eleven'] or incoming not in data['bench']:
        raise ValueError('Choose an outgoing starter and an incoming bench player.')
    if data['substitutions_left'] <= 0:
        raise ValueError('No substitutions remain.')
    # [confirmed: Match._available] Availability comes from this decision's live player record.
    records = dict(data['player_records'])
    withdrawn = bytes.fromhex(records.get(outgoing, ''))
    if len(withdrawn) != 20 or withdrawn[16] & 0x24:
        raise ValueError('That starter is dismissed or already withdrawn.')
    record = bytes.fromhex(records.get(incoming, ''))
    if len(record) != 20 or not 0 < record[14] < 128 or record[16] & 0xA4:
        raise ValueError('That bench player is unavailable.')
