"""[designed: T170bl] One original standalone personal tactic cycle on a private state."""

from goal2.engine.original_match import Image
from goal2.engine.original_match.image import COUNTRIES_PTR, COUNTRY_SIZE, N_COUNTRIES, N_PLAYERS, PLAYERS_PTR, PLAYER_SIZE
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.engine import PortMachine
from goal2.game import engine_tables
from goal2.game.native_squad_menu import EXIT, PREPARE, far_menu_call, install_menu_ports, manager_roster
from goal2.game.season import canonical_hash


_EDIT = '1771:4B61'
_CARD_DISPLAY = '1771:3947'
_KEY = 0xA976
_LINE = 0xF38


class _TacticKeys:
    def __init__(self, machine, element):
        self.machine = machine
        self.element = element
        self.presses = 0

    def key(self, site):
        # [confirmed: 4C0A / 214B:1560] Enter once on this row, then leave the editor.
        if site != '214B:157C' or self.machine.rd(_LINE) != self.element or self.presses >= 2:
            raise RuntimeError('The original tactic editor asked for an unexpected key.')
        key = (13, 27)[self.presses]
        self.presses += 1
        self.machine.wr(_KEY, key | (key << 8))
        return key

    def keypressed(self, site):
        return self.presses < 2


def next_tactics(current, default, element):
    """[confirmed: F010 / 4B61] Inherited, explicit off, explicit on, then inherit."""
    option = 1 << (element - 1)
    personal = option << 4
    if not current & personal:
        return (current | personal) & ~option, False
    if not current & option:
        return current | option, True
    return (current & ~(personal | option)) | (default & option), None


def validate_tactic_selection(player, element):
    if type(player) is not int or not 1 <= player < N_PLAYERS:
        raise ValueError('Select a native player.')
    if type(element) is not int or element not in (1, 2, 3, 4):
        raise ValueError('Select a personal tactic from 1 through 4.')


def tactic_context(image, player):
    roster = manager_roster(image)
    squad, pool = roster.words(lambda at, size: image.memory[at:at + size])
    if squad.count(player) + pool.count(player) != 1:
        raise ValueError('Select a player in the current native squad or pool.')
    player_at = image.far(PLAYERS_PTR) + PLAYER_SIZE * player
    if player_at + PLAYER_SIZE > MEM_SIZE:
        raise ValueError('The selected native player record is outside guest memory.')
    country = image.memory[player_at]
    country_at = image.far(COUNTRIES_PTR) + COUNTRY_SIZE * country
    if not 1 <= country < N_COUNTRIES or country_at + COUNTRY_SIZE > MEM_SIZE:
        raise ValueError('The player has no valid native country default.')
    return roster, int(player in squad), player_at, country_at


def cycle_own_tactic(state, player, element):
    """Return one verified detached tactic candidate for a native squad or pool word."""
    validate_tactic_selection(player, element)
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    roster, pane, player_at, country_at = tactic_context(image, player)
    before = image.memory[player_at + 0x0F]
    default = image.memory[country_at + 0x2D]
    expected, setting = next_tactics(before, default, element)

    machine = PortMachine(image.memory, image.load)
    keys = _TacticKeys(machine, element)
    # [confirmed: 42BC / 4654] This existing stub is confined to card presentation.
    install_menu_ports(machine, keys=keys, display_stubs=(_CARD_DISPLAY,))
    entries = []

    def witness(replay):
        if not replay:
            entries.append((machine.stack_word(6), machine.stack_word(4), machine.rd(_KEY, 1)))

    machine.at(_EDIT, witness)
    machine.wr(0xC20, 0, 1)
    far_menu_call(machine, PREPARE, (roster.country,), '0791:E491')
    machine.wr(_LINE, element)
    machine.wr(_KEY, 0x5454)
    far_menu_call(machine, _EDIT, (player, pane), '0791:E75D')
    if entries != [(player, pane, ord('T'))] or keys.presses != 2:
        raise RuntimeError('The original tactic edit did not visit the selected player and row.')
    far_menu_call(machine, EXIT, (), '0791:E7E7')
    if machine.read(player_at + 0x0F, 1) != bytes([expected]):
        raise RuntimeError('The original tactic edit did not reach the next personal setting.')
    machine.wr(_LINE, image.rd(_LINE))
    image.memory[:MEM_SIZE] = machine.read(0, MEM_SIZE)
    result = image.state(tables)
    return dict(state=result, input_hash=canonical_hash(state), output_hash=canonical_hash(result),
                player=player, element=element, setting=setting)
