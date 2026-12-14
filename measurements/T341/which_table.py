import sys
sys.path.insert(0, "/home/user/goal2")
from pathlib import Path
from goal2.engine.original_match.image import Image, COUNTRIES_PTR, COUNTRY_SIZE, GAME_PTR, N_COUNTRIES, N_PLAYERS, PLAYER_SIZE, PLAYERS_PTR
from goal2.engine.original_match.assets import reference_image
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port.engine import PortMachine
from goal2.game import engine_tables
from goal2.game import native_player_name as n
from goal2.game.native_squad_menu import PREPARE, EXIT, far_menu_call, install_menu_ports, manager_roster
image = Image.from_bytes(reference_image(Path("/home/user/goal2/.cache")))
roster = manager_roster(image)
squad, _ = roster.words(lambda at, size: image.memory[at:at + size])
word = squad[0]
machine = PortMachine(bytearray(image.memory), image.load)
keys = n._Keys(machine, "X Zorro")
install_menu_ports(machine, keys=keys)
machine.wr(0xC20, 0, 1)
far_menu_call(machine, PREPARE, (roster.country,), "0791:E491")
far_menu_call(machine, "1771:4859", (word, 8, 2), "0791:E700")
far_menu_call(machine, EXIT, (), "0791:E7E7")
ported = machine.read(0, MEM_SIZE)
for label, start, size in (("players", image.far(PLAYERS_PTR), PLAYER_SIZE * N_PLAYERS), ("countries", image.far(COUNTRIES_PTR), COUNTRY_SIZE * N_COUNTRIES), ("game", image.far(GAME_PTR), 0x10E)):
    diff = [i for i in range(start, start + size) if image.memory[i] != ported[i]]
    print(label, hex(start), size, "diff bytes:", len(diff), [(hex(i - start), image.memory[i], ported[i]) for i in diff[:12]])
print("player record offset", hex(image.far(PLAYERS_PTR) + PLAYER_SIZE * word - image.far(PLAYERS_PTR)), "word", word)
