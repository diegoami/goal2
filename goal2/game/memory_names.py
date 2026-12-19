"""[designed: T349, #1133] The names a held view's memory holds, laid over GOAL.DAT's.

[confirmed: goal2-archaeology 1771:2E93 player_name, as `core.views.Memory.raw_player_name`] A player's name is the
initial at DS:9B70 + w and the surname record at DS:9B6C + 11 w. [derived: T341/T342] A rename on the native squad or
pool screen changes those two places in the season state, never GOAL.DAT, so a screen that formats a name through the
static file shows the old one. A view that holds the season's memory (the held pre-match view) names every player
from it; GOAL.DAT keeps what the memory does not hold (country names, managers).
"""
from dataclasses import replace

from goal2.core.views import Memory, PLAYER_INITIALS, PLAYER_NAMES
from goal2.engine.original_match.image import Image, N_PLAYERS
from goal2.game.pool_names import FIRST


def read(memory_component):
    """(initials, surnames) of players 0..3060 from a Memory component: '' for an unset initial and word 0, as
    `goaldat.load` reads them, the surname as the original's Pascal record holds it (at most 10 characters)."""
    view = Memory(Image.from_memory_component(memory_component))
    return _read(view)


def _read(view):
    surnames_at, initials_at = view.far(PLAYER_NAMES), view.far(PLAYER_INITIALS)
    initials, surnames = [], []
    for word in range(N_PLAYERS):
        letter = view.byte(initials_at + word)
        initials.append(chr(letter) if letter else '')
        surnames.append(view.pstr(surnames_at + 11 * word, 10))
    return initials, surnames


def overlay(goaldat, memory_component, *, explicit=None):
    """[designed: #1144] Present stopped player names with the same aliases as the career desk."""
    from goal2.desktop.core_names import NamesPolicy

    view = Memory(Image.from_memory_component(memory_component))
    initials, surnames = _read(view)
    if len(initials) != len(goaldat.player_names):
        raise ValueError('the memory and GOAL.DAT disagree on the number of players')
    resolve = NamesPolicy(goaldat).resolver(view, explicit)
    for word in range(FIRST, len(surnames)):
        initial, surname = resolve(word, f'{initials[word]} {surnames[word]}').split(' ', 1)
        initials[word], surnames[word] = initial, surname
    return replace(goaldat, player_names=surnames, player_initials=initials)
