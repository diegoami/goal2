"""[designed: T170bo] One original standalone Desk team-tactic toggle."""

from goal2.engine.original_match import Image
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.engine import PortMachine
from goal2.game import engine_tables
from goal2.game.native_squad_menu import (
    KEY_ADDRESS, TacticMenuKeys, active_manager, far_menu_call, install_menu_ports,
)
from goal2.game.season import canonical_hash


_EDIT = '1771:1981'
_ROW = 0xD8E
_ROW_MAP = 0x6BBF
_DISPLAY_STUBS = ('1771:0AF8', '1771:1527')


def validate_team_element(element):
    if type(element) is not int or not 1 <= element <= 8:
        raise ValueError('Select a team tactic from 1 through 8.')


def team_tactic_context(image, element, country=None):
    context = active_manager(image)
    if country is not None and (type(country) is not int or country != context[0]):
        raise ValueError('Select the current native manager country.')
    if image.rd(0xC20, 1):
        raise ValueError('These team tactics are for viewing only.')
    # [confirmed: F010, 1981/1A4C] The native display order indexes the bit elements.
    elements = [image.rd(_ROW_MAP + row, 1) for row in range(1, 9)]
    if sorted(elements) != list(range(1, 9)):
        raise ValueError('The native team tactic row map is invalid.')
    return context, elements.index(element) + 1


def toggle_team_tactic(state, element, *, country=None):
    """Return a verified private candidate after one Enter in the original Desk editor."""
    validate_team_element(element)
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    (country, _, _, country_at), row = team_tactic_context(image, element, country)
    target = country_at + 0x2D
    bit = 1 << (element - 1)
    expected = image.memory[target] ^ bit

    machine = PortMachine(image.memory, image.load)
    keys = TacticMenuKeys(machine, _ROW, row)
    # [confirmed: 157D] Only these two text/card display routines are stubs.
    install_menu_ports(machine, keys=keys, display_stubs=_DISPLAY_STUBS)
    visits, toggles = [], []

    def enter(replay):
        if not replay:
            visits.append((machine.stack_word(4), machine.rd(KEY_ADDRESS, 1), machine.rd(_ROW)))

    def toggle(replay):
        if not replay:
            caller = machine.where(machine.stack_word(2), machine.stack_word(0))
            address = machine.stack_word(6) * 16 + machine.stack_word(4)
            toggles.append((caller, address, machine.stack_word(8)))

    machine.at(_EDIT, enter)
    machine.at('214B:0CF4', toggle)
    machine.wr(_ROW, row)
    machine.wr(KEY_ADDRESS, 0x5454)
    # [confirmed: 000E:7628–7667] Desk T enters 1981 directly.
    far_menu_call(machine, _EDIT, (country,), '000E:7667')
    if (visits != [(country, ord('T'), row)] or keys.presses != 2
            or toggles != [('1771:1A4C', target, element)]
            or machine.read(target, 1) != bytes([expected]) or machine.rd(0xC1A, 1) != 1):
        raise RuntimeError('The original team tactic did not toggle the selected element and return.')
    machine.wr(_ROW, image.rd(_ROW))
    image.memory[:MEM_SIZE] = machine.read(0, MEM_SIZE)
    result = image.state(tables)
    return dict(state=result, input_hash=canonical_hash(state), output_hash=canonical_hash(result),
                country=country, element=element, enabled=bool(expected & bit))
