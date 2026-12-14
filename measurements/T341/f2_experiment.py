"""Throwaway (T341 feasibility): run the original's F2 (1771:4859, the editor 214B:1086) on the reference native state."""
import sys
from pathlib import Path
from goal2.engine.original_match.image import Image
from goal2.engine.original_match.port.engine import PortMachine
from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.assets import reference_image
from goal2.core.views import Memory
from goal2.game.native_squad_menu import PREPARE, EXIT, KEY_ADDRESS, far_menu_call, install_menu_ports, manager_roster

typed = sys.argv[1] if len(sys.argv) > 1 else "X Zorro"
raw = reference_image(Path("/home/user/goal2/.cache"))
image = Image.from_bytes(raw)
roster = manager_roster(image)
squad, pool = roster.words(lambda at, size: image.memory[at:at + size])
word = squad[0]
print("impl", sys.implementation.name, "word", word, "before", repr(Memory(image).raw_player_name(word)))


class Keys:
    def __init__(self, machine, text):
        self.m, self.queue, self.sites = machine, [ord(c) for c in text] + [13], []

    def keypressed(self, site):
        return bool(self.queue)

    def key(self, site):
        if not self.queue:
            raise RuntimeError("keys exhausted at " + site)
        k = self.queue.pop(0)
        self.sites.append((site, k))
        self.m.wr(KEY_ADDRESS, k | (k << 8))
        self.m.set_reg("ax", (self.m.reg("ax") & 0xFF00) | k)
        return k


before = bytes(image.memory[:MEM_SIZE])
machine = PortMachine(image.memory, image.load)
keys = Keys(machine, typed)
install_menu_ports(machine, keys=keys)
machine.wr(0xC20, 0, 1)
far_menu_call(machine, PREPARE, (roster.country,), "0791:E491")
flag0 = machine.rd(0xC1A, 1)
far_menu_call(machine, "1771:4859", (word, 8, 2), "0791:E700")
far_menu_call(machine, EXIT, (), "0791:E7E7")
image.memory[:MEM_SIZE] = machine.read(0, MEM_SIZE)
print("after", repr(Memory(image).raw_player_name(word)), "flag C1A", flag0, "->", machine.rd(0xC1A, 1))
print("keys used", len(keys.sites), keys.sites[:3], "left", keys.queue)

after = bytes(image.memory[:MEM_SIZE])
diff = [i for i in range(MEM_SIZE) if before[i] != after[i]]
ds = image.DS * 16
from goal2.engine.original_match.image import PLAYERS_PTR
spans = []
for i in diff:
    if spans and i - spans[-1][1] <= 8:
        spans[-1][1] = i
    else:
        spans.append([i, i])
print("changed bytes", len(diff), "spans", [(hex(a - ds) if a >= ds else hex(a), b - a + 1) for a, b in spans][:30])
names = image.far(0x9B6C) if False else None
from goal2.core.views import PLAYER_NAMES, PLAYER_INITIALS
mem = Memory(image)
sa, ia = mem.far(PLAYER_NAMES) + 11 * word, mem.far(PLAYER_INITIALS) + word
print("name array addr", hex(sa), "initial addr", hex(ia), "in diff:", ia in diff, [i for i in range(sa, sa + 11) if i in diff])
