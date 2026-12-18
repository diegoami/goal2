"""[designed: T341, #1103] One original F2 on a private native state: a player's new name.

[confirmed: goal2-archaeology `static/goal-exe/named/seg_1771_04.c`, 1771:4859 `edit_player_name`] F2 on a player's card edits
his name through a 12-character temporary and stores it in the game's own name arrays: the first character typed is the
initial (`DS:9B70 + w`), the rest, without one following space, the surname (`DS:9B6C + 11 w`, at most 10 characters, the
first one upper-cased), and `DS:0C1A` is set; a text equal to the old name stores nothing. Those arrays are part of the
state a native career holds, so a rename is a state edit like a position or a tactic: the vendored port of the routine
(`goal2/engine/original_match/port/menus.py`, with its editor 214B:1086 in `port/newgame_ui.py`) runs on a private
candidate, the typed keys supplied as the player's keyboard would, and the host verifies the result
(`native_management_wire.player_name_check`). [confirmed: 214B:112B-1134, as T170ca's manager name] The editor takes the
printable ASCII characters 20h-7Eh; [confirmed: docs/play-guide.md C30, C30b] at most 12, the first key replaces the name.

[derived: 1771:E6E7 and E700, the managed squad's F2] The routine is called with the player, the editor's row (8) and its
left column (2). Not here: a rename at the held pre-match or half-time bench (the held match's memory is the seam's), and
the original's other copies of a name (news and history texts keep the name they were written with).
"""

from goal2.core.views import PLAYER_INITIALS, PLAYER_NAMES, Memory
from goal2.engine.original_match import Image
from goal2.engine.original_match.image import GAME_PTR, N_PLAYERS, PLAYER_SIZE, PLAYERS_PTR
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.engine import PortMachine
from goal2.game import engine_tables
from goal2.game.identities import PLAYER_MAX
from goal2.game.native_squad_menu import EXIT, KEY_ADDRESS, PREPARE, far_menu_call, install_menu_ports, manager_roster
from goal2.game.season import canonical_hash


_EDIT = '1771:4859'
_KEY_SITE = '214B:112B'
_ROW, _COLUMN = 8, 2
_SURNAME = 10                      # [confirmed: 1771:4859] the stored surname's longest length
_ENTER = 13
_FLAG = 0xC1A                      # [confirmed: 1771:4859] DS:0C1A, set to 1 when a name was stored
_NAME_RECORD = 11                  # the surname's Pascal record: a length byte and 10 characters
_GAME_BLOCK = 0x10E                # [confirmed: F031, 1771:027B]


def validate_text(text):
    """The typed text as the original's editor can take it, or ValueError."""
    if type(text) is not str:
        raise ValueError('A name must be text.')
    if not 1 <= len(text) <= PLAYER_MAX:
        raise ValueError(f'A name has 1 to {PLAYER_MAX} characters.')
    if any(not 0x20 <= ord(char) <= 0x7E for char in text):
        raise ValueError('A name uses printable ASCII only, as the original\'s editor does.')
    if text[0] == ' ':
        raise ValueError('The first character is the initial.')
    return text


def validate_selection(player, text):
    if type(player) is not int or not 1 <= player < N_PLAYERS:
        raise ValueError('A rename needs a valid player word.')
    return validate_text(text)


def _upper(char):
    return chr(ord(char) - 32) if 'a' <= char <= 'z' else char          # [confirmed: 23E4:19B2 on ASCII]


def editor_text(text):
    """[derived: T341, from the names the original leaves, measured under PyPy on the reference state
    (`measurements/T341/f2-measured.txt`); the temporary itself is not visible after the call] What the editor leaves in the
    temporary: the first character and each character after a space capitalised, nothing lower-cased. The measured names
    follow only from that: `q jones` -> `Q Jones`; `ab cd` -> `A B Cd`, from the temporary `Ab Cd` (the initial `A`, the surname
    `b Cd` with its first character capitalised again by 1771:4859); `z-y` -> `Z -y`, from `Z-y`; `X ZORRO` stays as typed."""
    out, previous = [], ' '
    for char in text:
        out.append(_upper(char) if previous == ' ' else char)
        previous = char
    return ''.join(out)


def renamed(current, text):
    """[confirmed: 1771:4859; measured: T341] The name ('I Surname') the original leaves after `text` is typed over
    `current`: the editor's temporary, compared with the old name; if it differs, its first character is the initial and the
    rest, without one following space, the surname with its first character capitalised and at most 10 characters; a rest
    that is empty leaves the surname as it was."""
    typed = editor_text(text)
    if typed == current[:PLAYER_MAX]:
        return current
    initial, rest = typed[0], typed[2:] if typed[1:2] == ' ' else typed[1:]
    surname = (_upper(rest[0]) + rest[1:])[:_SURNAME] if rest else current[2:]
    return f'{initial} {surname}'


def rename_context(image, player, text):
    """[derived: T341] (the manager's roster, his words, the player's name now, the name the rename leaves) for a player of
    the native squad or pool; ValueError for anyone else or for his name unchanged."""
    validate_selection(player, text)
    roster = manager_roster(image)
    squad, pool = roster.words(lambda at, size: image.memory[at:at + size])
    if squad.count(player) + pool.count(player) != 1:
        raise ValueError('Select a player in the current native squad or pool.')
    before = Memory(image).raw_player_name(player)
    after = renamed(before, text)
    if after == before:
        raise ValueError('His name is already that.')
    return roster, (squad, pool), before, after


class _Keys:
    """The keyboard of the original's name editor: the typed characters, then Enter. [confirmed: 214B:112B] The editor
    reads each key at that one site."""

    def __init__(self, machine, text):
        self.machine = machine
        self.queue = [ord(char) for char in text] + [_ENTER]
        self.read = 0

    def keypressed(self, site):
        return bool(self.queue)

    def key(self, site):
        if site != _KEY_SITE or not self.queue:
            raise RuntimeError('The original name editor asked for an unexpected key.')
        key = self.queue.pop(0)
        self.read += 1
        self.machine.wr(KEY_ADDRESS, key | (key << 8))
        self.machine.set_reg('ax', (self.machine.reg('ax') & 0xFF00) | key)
        return key


def regions(image, player):
    """[derived: T341] The only bytes a rename may change, as sorted absolute (start, end) ranges: the player's initial, his
    surname record and the flag DS:0C1A."""
    memory = Memory(image)
    initial = memory.far(PLAYER_INITIALS) + player
    surname = memory.far(PLAYER_NAMES) + _NAME_RECORD * player
    flag = image.DS * 16 + _FLAG
    ranges = sorted(((initial, initial + 1), (surname, surname + _NAME_RECORD), (flag, flag + 1)))
    if ranges[-1][1] > MEM_SIZE or any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])):
        raise ValueError('The native name arrays have invalid bounds.')
    return ranges


def verify_name_edit(original, edited, player):
    """[designed: T341, as T170cb's verify_manager_name_edit] The native publication can only install one player's name:
    every byte of the career outside `regions` is the original's."""
    if original.load != edited.load or original.header != edited.header:
        raise ValueError('The native rename changed the save identity.')
    before, after = original.memory, edited.memory
    cursor = 0
    for start, end in regions(original, player):
        if before[cursor:start] != after[cursor:start]:
            raise ValueError('The native rename changed other career bytes.')
        cursor = end
    if before[cursor:] != after[cursor:]:
        raise ValueError('The native rename changed other career bytes.')


def verify_player_name_edit(original, edited):
    """[designed: T341] The campaign's check of a `player-name` edit, which does not know the player: exactly one player's
    name entry differs, and `verify_name_edit` holds for him."""
    old_initials, old_surnames = name_arrays(original)
    new_initials, new_surnames = name_arrays(edited)
    changed = [word for word in range(N_PLAYERS)
               if old_initials[word] != new_initials[word]
               or old_surnames[_NAME_RECORD * word:_NAME_RECORD * (word + 1)]
               != new_surnames[_NAME_RECORD * word:_NAME_RECORD * (word + 1)]]
    if len(changed) != 1:
        raise ValueError('The native rename must change exactly one player\'s name.')
    verify_name_edit(original, edited, changed[0])
    return changed[0]


def _kept(image, ported):
    """The career tables the original's F2 never touches, still the original's in the port's memory: the players and the
    game block. [measured: T341, the reference state] The preparation the squad screen runs first (1771:52CC) swaps squad
    words in the countries table (123/124 and 139/140 there); that is the visit, not the rename, and is not installed, so the
    countries are not compared. The port also leaves scratch (the editor's screen and stack), likewise not installed."""
    for start, size in ((image.far(PLAYERS_PTR), PLAYER_SIZE * N_PLAYERS), (image.far(GAME_PTR), _GAME_BLOCK)):
        if bytes(image.memory[start:start + size]) != ported[start:start + size]:
            return False
    return True


def rename_player(state, player, text):
    """[designed: T341] Produce a detached candidate for one original F2: the state with `text` typed over the player's name.
    The vendored port runs as the oracle on a private copy; the candidate is the original state with only what the port
    stored (the initial, the surname record, the flag), which the host's checks then require to be all that differs."""
    validate_selection(player, text)
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    roster, _, _, expected = rename_context(image, player, text)

    machine = PortMachine(bytearray(image.memory), image.load)
    keys = _Keys(machine, text)
    install_menu_ports(machine, keys=keys)
    machine.wr(0xC20, 0, 1)
    far_menu_call(machine, PREPARE, (roster.country,), '0791:E491')
    # [confirmed: 1771:E6E7, E700] the managed squad's F2: the player, the editor's row and its left column
    far_menu_call(machine, _EDIT, (player, _ROW, _COLUMN), '0791:E700')
    far_menu_call(machine, EXIT, (), '0791:E7E7')
    if keys.queue or keys.read != len(text) + 1:
        raise RuntimeError('The original name editor did not take the typed name.')
    ported = machine.read(0, MEM_SIZE)
    if not _kept(image, ported):
        raise RuntimeError('The original rename changed a career table.')

    edited = Image.from_state(state, tables)
    for start, end in regions(image, player):
        edited.memory[start:end] = ported[start:end]
    name = Memory(edited).raw_player_name(player)
    if name != expected:
        raise RuntimeError('The original rename did not leave the expected name.')
    verify_name_edit(image, edited, player)
    value = edited.state(tables)
    return dict(state=value, input_hash=canonical_hash(state), output_hash=canonical_hash(value),
                player=player, text=text, name=name)


def name_arrays(image):
    """The initials and the surname records of every player word, as bytes: (initials, surnames)."""
    memory = Memory(image)
    initials, surnames = memory.far(PLAYER_INITIALS), memory.far(PLAYER_NAMES)
    return (bytes(image.memory[initials:initials + N_PLAYERS]),
            bytes(image.memory[surnames:surnames + _NAME_RECORD * N_PLAYERS]))
