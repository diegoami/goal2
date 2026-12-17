"""[designed: T351, #1129] The host's check of one F2 rename at a held team menu.

[confirmed: goal2-archaeology T145, `Match.answer(edit_only=True, names=...)`; 1771:4859] The engine types the text into the
original's own name editor and stores the result in the name arrays (the initial at DS:9B70 + w, the surname record at
DS:9B6C + 11 w; DS:0C1A is set). The host asks for one rename and checks the answer it gets back by the **name arrays only**:
every player's name entry in the new memory is the old one, except the named player's, which is the name the original's editor
leaves for the typed text (`native_player_name.renamed`, measured in T341). It does not compare the rest of the held memory:
the visit runs the original's team menu, which writes screen and stack scratch that no screen reads, and the other edits of a
visit have their own checks (the preview's hash and its roster checks, `PrematchView.from_preview`).
"""
from goal2.game.memory_names import read
from goal2.game.native_player_name import renamed, validate_selection


def current_name(initials, surnames, player):
    """The player's name as 1771:2E93 builds it: the initial, a space, the surname."""
    return f'{initials[player] or chr(0)} {surnames[player]}'


def expected_name(memory_component, player, text):
    """[derived: T341] The 'I Surname' the original's editor leaves for `text` over the player's name in this memory;
    ValueError for text the editor cannot take, a bad word, or a name that stays as it is (nothing is stored then)."""
    validate_selection(player, text)
    initials, surnames = read(memory_component)
    before = current_name(initials, surnames, player)
    after = renamed(before, text)
    if after == before:
        raise ValueError('His name is already that.')
    return after


def check_rename(before_memory, after_memory, player, text):
    """Raise ValueError unless the name arrays of `after_memory` are those of `before_memory` with exactly `player`'s entry
    replaced by the name the editor leaves for `text`. Returns the new name."""
    expected = expected_name(before_memory, player, text)
    old_initials, old_surnames = read(before_memory)
    new_initials, new_surnames = read(after_memory)
    if len(old_initials) != len(new_initials):
        raise ValueError('The rename changed the number of players.')
    for word in range(len(old_initials)):
        if word == player:
            continue
        if old_initials[word] != new_initials[word] or old_surnames[word] != new_surnames[word]:
            raise ValueError('The rename changed another player\'s name.')
    if current_name(new_initials, new_surnames, player) != expected:
        raise ValueError('The original rename did not leave the expected name.')
    return expected
