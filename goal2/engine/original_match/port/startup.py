"""T143b (#743): the original's memory at the title's key read, built without GOAL.EXE, DOS or an emulator.

`title(tables, load=..., year=..., tick=...)` returns the guest's first 1 MiB + 64 KiB as the original holds it when
the title (`1771:080C`) waits for its first key, from GOAL.EXE's constant tables (port.tables) and the inputs a DOS
start-up gives the program: the load segment, the DOS year, the BIOS tick, the delay calibration and the top of DOS
memory. What it writes, in the order the original's start-up writes it [confirmed: F040, E041
Amendments 1-5, goal2-archaeology T143a]:

- the tables at the load segment, and the set-DS stub's relocated immediate (code-data offset 0x23952 = DS);
- System (`23E4`): the heap's origin SS + 0x400 (the overlay words 7B34/36/38 and HeapOrg 7B40), HeapPtr 7B44 after
  every allocation, HeapEnd 7B48 at the top of DOS memory, ExitProc 7B52 = 214B:136B, PrefixSeg 7B5C = load - 0x10;
- `214B:206A`: the screen pointer DS:A96A = B800:0000, two zeroed 4000-byte buffers (DS:A96E, A972), the RNG pointer
  DS:A978 = DS:7B62, the year DS:A9FD (F033), the delay calibration DS:A9FF;
- `2139:0000`: sixteen zeroed blocks at DS:9B68..9B78 and A917..A93F, and the set DS:A943 (the union of the set
  constants DS:695A and 697A);
- `0791:F3F2`: DS:7C16 and 7C26 = DS:A96A, 7C1A = DS:A96E, a zeroed 4000-byte block at 7C1E, 7C22 = DS:A972, and the
  BIOS tick's low word at DS:8336 (F006);
- the title tune `1771:06F3` played to its end (no key during it): DS:7966 = 0x19, 7968 = 0x0D;
- a DOS memory control block named GOAL and the PSP's first words below the load segment, so that
  `image.find_load_segment` finds the program [designed: the DOS structures the route's Image needs, not DOS's own].

Heap blocks follow each other without rounding, each pointer normalised (offset 0..15) [confirmed: F040, the sixteen
blocks from 3E69:0000 at the date-call state's load 0823]. What it does not write is zero, as the port reads it:
DOS's own memory, GOAL.EXE's code, the LZEXE leftovers DS:7B70..8655, the stack, the screens (F040's exclusions).
"""
from .tables import DS_PARAGRAPH

SIZE = 0x110000                 # the guest's first 1 MiB + 64 KiB, as image.Image holds it
SS_PARAGRAPH = 0x3052           # [confirmed: F040] SS = load + 0x3052 (GOAL.EXE's header), Turbo Pascal's 16 KB stack
STACK = 0x4000
EXIT_PROC = (0x214B, 0x136B)    # [confirmed: F040, E041 Amendment 3] ExitProc = load + 214B : 136B
SET_DS_IMMEDIATE = 0x23952      # [confirmed: F040, #638] the set-DS stub's immediate, a code-data byte pair
SCREEN = 0xB800                 # [confirmed: F040] DS:A96A..A96D, the colour text screen
BUFFER = 4000                   # 80 x 25 cells of two bytes
ALLOCS = ((0x9B68, 0x810), (0x9B6C, 0x8387), (0x9B70, 0xBF5), (0x9B74, 0x6DB), (0x9B78, 0x87), (0xA917, 0x603F),
          (0xA91B, 0xEF24), (0xA91F, 0x195), (0xA923, 0x10E), (0xA927, 0x3C2), (0xA92B, 0x4B48), (0xA92F, 0x2448),
          (0xA933, 0x1C00), (0xA937, 0x348), (0xA93B, 0x348), (0xA93F, 0x1E0))
# [confirmed: static/goal-exe/code/seg_2139_01.asm 0000..00E1, F040] u2139_alloc_arrays's sixteen 214B:0A62 calls
TUNE_END = (0x19, 0x0D)         # [confirmed: static/goal-exe/named/seg_1771_01.c f_1771_06F3] DS:7966, 7968 at its end
DEFAULT_CALIBRATION = 0x10B7    # [measured: F033, E039-r0005] DS:A9FF under DOSBox-X at cycles=30000 (host-dependent)
DEFAULT_MEMORY_TOP = 0x7851     # [measured: F040] HeapEnd's segment in E039-r0005; the port never reads it (Amendment 4)


def _put(memory, at, value, size=2):
    memory[at:at + size] = value.to_bytes(size, "little")


def _far(memory, at, seg, off):
    _put(memory, at, off)
    _put(memory, at + 2, seg)


def _normal(linear):
    return linear >> 4, linear & 15


def heap_layout(load):
    """The allocations of the start-up, in order, as (DS offset of the far pointer, linear address, size), and the
    linear HeapPtr after them. [confirmed: F040] 214B's two buffers, 2139's sixteen blocks, then 0791's block."""
    at = (load + SS_PARAGRAPH) * 16 + STACK
    out = []
    for ptr, size in ((0xA96E, BUFFER), (0xA972, BUFFER)) + ALLOCS + ((0x7C1E, BUFFER),):
        out.append((ptr, at, size))
        at += size
    return out, at


def title(tables, *, load, year, tick, calibration=DEFAULT_CALIBRATION, memory_top=DEFAULT_MEMORY_TOP):
    """The memory at the title's first key read. `year` is the DOS year (F033 keeps it as read), `tick` the BIOS
    tick count 0040:006C at `0791:F3F2` (its low word seeds DS:8336). The sound switch DS:A9FC stays 0, the value
    with no command-line argument [measured: F040, E039-r0005]; the value the switch sets is not yet established."""
    if not (0x60 <= load and (load + SS_PARAGRAPH) * 16 + STACK + sum(s for _, s in ALLOCS) + 3 * BUFFER
            <= memory_top * 16 <= 0xA0000):
        raise ValueError(f"load {load:#x} and memory top {memory_top:#x} leave no room for the program")
    memory = bytearray(SIZE)
    module = load * 16
    ds = module + DS_PARAGRAPH * 16
    psp = load - 0x10
    memory[(psp - 1) * 16:(psp - 1) * 16 + 16] = (b"Z" + psp.to_bytes(2, "little")
                                                  + (memory_top - psp).to_bytes(2, "little") + bytes(3) + b"GOAL" + bytes(4))
    memory[psp * 16:psp * 16 + 2] = b"\xcd\x20"
    _put(memory, psp * 16 + 2, memory_top)
    tables.place(memory, load)
    _put(memory, module + SET_DS_IMMEDIATE, load + DS_PARAGRAPH)
    d = lambda off: ds + off
    heap_org = load + SS_PARAGRAPH + STACK // 16
    for off in (0x7B34, 0x7B36, 0x7B38):
        _put(memory, d(off), heap_org)
    _far(memory, d(0x7B40), heap_org, 0)
    blocks, end = heap_layout(load)
    _far(memory, d(0x7B44), *_normal(end))
    _far(memory, d(0x7B48), memory_top, 0)
    _far(memory, d(0x7B52), load + EXIT_PROC[0], EXIT_PROC[1])
    _put(memory, d(0x7B5C), psp)
    memory[d(0x7966)] = TUNE_END[0]
    memory[d(0x7968)] = TUNE_END[1]
    _far(memory, d(0xA96A), SCREEN, 0)
    for ptr, at, _ in blocks:
        _far(memory, d(ptr), *_normal(at))
    _far(memory, d(0xA978), load + DS_PARAGRAPH, 0x7B62)
    _put(memory, d(0xA9FD), year)
    _put(memory, d(0xA9FF), calibration)
    memory[d(0xA943):d(0xA963)] = bytes(a | b for a, b in zip(tables.ds[0x695A:0x697A], tables.ds[0x697A:0x699A]))
    for dst, src in ((0x7C16, 0xA96A), (0x7C26, 0xA96A), (0x7C1A, 0xA96E), (0x7C22, 0xA972)):
        memory[d(dst):d(dst) + 4] = memory[d(src):d(src) + 4]
    _put(memory, d(0x8336), tick & 0xFFFF)
    return memory
