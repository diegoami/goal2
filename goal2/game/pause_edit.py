"""[designed: T170al/T170ap] Guard disjoint edits at an ordinary pause."""

from goal2.game.half_time_edit import validate_names, validate_player_tactics, validate_position, validate_tactic


def validate_pause_edit(data, answer, *, mark_targets=None):
    if set(answer) == {'edit_only', 'names'}:
        # [confirmed: goal2-archaeology T145] F2 is ungated in the pause menu's SELECT TEAM, whatever the substitution state
        if data.get('context') != 'pause':
            raise ValueError('A new name requires a current ordinary pause.')
        return validate_names(data, answer)
    if set(answer) == {'edit_only', 'tactics'}:
        # [confirmed: #679/#680] The team menu is legal independently of SELECT TEAM.
        if data.get('context') != 'pause' or answer['edit_only'] is not True:
            raise ValueError('A team tactic requires a current ordinary pause.')
        return validate_tactic(answer['tactics'])
    if set(answer) in ({'edit_only', 'own_tactics'}, {'edit_only', 'marking'}):
        # [confirmed: goal2-archaeology #754, T147] SELECT TEAM allows player tactics with swaps closed.
        if data.get('context') != 'pause' or data.get('substitutions_now') is not False:
            raise ValueError('Individual tactics require a current ordinary pause.')
        return validate_player_tactics(data, answer, mark_targets=mark_targets, include_bench=True)
    if set(answer) == {'edit_only', 'positions'}:
        # [confirmed: goal2-archaeology #763, T152; opengoal2 98663526, 0791:E44F] So are R and C, the player's position.
        if data.get('context') != 'pause' or data.get('substitutions_now') is not False or answer['edit_only'] is not True:
            raise ValueError('A position requires a current ordinary pause.')
        return validate_position(data, answer['positions'])
    validate_request_edit(data, answer)


def validate_request_edit(data, answer):
    """[confirmed: archaeology #695/#696] Only the desired latch is submitted."""
    if (data.get('context') != 'pause' or data.get('substitutions_now') is not False
            or type(data.get('request_substitution')) is not bool):
        raise ValueError('A substitution request is unavailable at this stop.')
    if (set(answer) != {'edit_only', 'request_substitution'} or answer['edit_only'] is not True
            or type(answer['request_substitution']) is not bool):
        raise ValueError('Send only a request or cancel at this pause.')
