"""[designed: T170ca] Project a Desk name into detached native manager records."""

from goal2.core.views import MANAGER_INITIALS, MANAGER_NAMES, Memory
from goal2.engine.original_match.image import Image
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.game import engine_tables
from goal2.game.identities import MANAGER_MAX, clean
from goal2.game.native_squad_menu import active_manager
from goal2.game.season import canonical_hash


_MANAGERS = 135
_SURNAME_WIDTH = 13


def _addresses(memory, index):
    initials = memory.far(MANAGER_INITIALS)
    surnames = memory.far(MANAGER_NAMES)
    initials_end = initials + _MANAGERS
    surnames_end = surnames + _SURNAME_WIDTH * _MANAGERS
    if (not 0 < initials < initials_end <= MEM_SIZE or not 0 < surnames < surnames_end <= MEM_SIZE
            or (initials < surnames_end and surnames < initials_end)):
        raise ValueError('The native manager name arrays have invalid bounds.')
    return initials + index, surnames + _SURNAME_WIDTH * index


def rename_manager(state, text, *, manager=None):
    """Return the new native name and a private candidate for the active manager."""
    text = clean(text, MANAGER_MAX)
    # [confirmed: 214B:112B–1134] The original editor takes ASCII 20h–7Eh.
    if not text.isascii():
        raise ValueError('The native manager name must use printable ASCII.')
    typed = text.encode('ascii')
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    country, current, _, _ = active_manager(image)
    if manager is not None and (type(manager) is not int or manager != current):
        raise ValueError('Choose the current native manager.')
    memory = Memory(image)
    index = 0x80 + current
    initial_at, surname_at = _addresses(memory, index)
    if not 1 <= memory.byte(surname_at) < _SURNAME_WIDTH:
        raise ValueError('The native manager needs an initialised surname.')

    # [confirmed: 214B:1147 and 1771:09A0] The first typed letter is
    # upcased; the surname loses one separator and upcases its own first letter.
    image.memory[initial_at:initial_at + 1] = typed[:1].upper()
    surname = typed[2:] if typed[1:2] == b' ' else typed[1:]
    if surname:
        surname = surname[:1].upper() + surname[1:_SURNAME_WIDTH - 1]
        # [confirmed: 23E4:0644] Store the Pascal length and payload only.
        record = bytes([len(surname)]) + surname
        image.memory[surname_at:surname_at + len(record)] = record
    edited = image.state(tables)
    return {'state': edited, 'input_hash': canonical_hash(state), 'output_hash': canonical_hash(edited),
            'country': country, 'manager': current, 'name': memory.manager_name(index)}


def verify_manager_name_edit(original, edited):
    """[designed: T170cb] The native publication can only install the manager's name."""
    _, manager, _, _ = active_manager(original)
    initial, surname = _addresses(Memory(original), 0x80 + manager)
    ranges = sorted(((initial, initial + 1), (surname, surname + _SURNAME_WIDTH)))
    cursor = 0
    before, after = original.memory, edited.memory
    if original.load != edited.load or original.header != edited.header:
        raise ValueError('The native manager-name edit changed the save identity.')
    for start, end in ranges:
        if before[cursor:start] != after[cursor:start]:
            raise ValueError('The native manager-name edit changed other career bytes.')
        cursor = end
    if before[cursor:] != after[cursor:]:
        raise ValueError('The native manager-name edit changed other career bytes.')
    if not 1 <= after[surname] < _SURNAME_WIDTH:
        raise ValueError('The native manager needs an initialised surname.')
