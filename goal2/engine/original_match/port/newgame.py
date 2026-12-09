"""T143c1 (#743): a new game from the title's key to the country selection, without GOAL.EXE, DOS or an emulator.

The main program (`0000:0000`, static/goal-exe/code/seg_0000_01.asm) calls the title `1771:080C` at 0024; the title's
first key, when it is not one of its load-game keys, calls `1771:018A` (GOAL.DAT into ten places) and `1771:0021` (the
manager count) and returns 0; the main program then calls `214B:179C` (the screen 7AEC) at 0030 and `1771:9B85`
(init_new_game) at 0035, and reaches `1771:2D15` (the country selection) at 003A [confirmed: F040, E041 Amendment 7].

The routines are translated instruction by instruction from seg_1771_01.asm (0021, 011B, 018A), seg_1771_14.asm
(97CC, 9A40, 9B85) and seg_214B_03.asm (179C), after the named view; the line comments are the listing's offsets and
each write names its instruction. Every call of the listing stays a guest call, so 214B's and 23E4's routines,
country_rating `1771:10E7` (update.py) and make_player `1771:96D3` (ageing.py) run as their own ports.

DOS is the host [designed: T143c1]. GOAL.EXE's file library `214B:1BF5` (open), `1B47` (read) and `1A36` (close)
reaches DOS through `235C:0000` (MsDos) and the interrupt vector 21h, which a sealed engine does not have. These three
are served by the host's file service (`mem.keys.open_file`, `read_file`, `close_file`), in their own registry HOST
that only `through_title` installs (a machine that runs the original keeps its DOS library), and make the DS writes the
listing makes, at its instructions: DS:A965 (the error), DS:A967 (the last read count, as 1B47 leaves it, including
its quirk that a read of 0 bytes leaves the count asked for) and DS:AAA4 (the handle). Their own frames (and those
of 1A5F, 19B3, 19F4 and MsDos below them) are dead stack, which no state compares (F040's exclusions). GOAL.DAT is
the caller's input, never vendored (rule 18 / goal2 rule 14).

`through_title(...)` is the driver: the title's memory (startup.title), the title's key, then the calls above as the
title and the main program make them, on a PortMachine with every real port installed."""
from . import Registry
from .contests import ss16, ss8
from .geometry import cbw, mul
from .mem import PortError
from .restarts import _end
from .runtime import Regs
from .setup import guest, farg, rb, rw, w8, w16
from .silent import save_ptr, _ds_far

PORTS = Registry("newgame", "a new game from the title's key to the country selection: 1771:0021, 011B, 018A, 97CC, "
                            "9A40, 9B85, 214B:179C (T143c1)")
HOST = Registry("newgame-host", "the host's file service in place of 214B's DOS file library: 1BF5, 1B47, 1A36 "
                                "(T143c1); installed only by a sealed new game (through_title), never with 'all', so a "
                                "machine that runs the original's DOS keeps it")
M16 = 0xFFFF

ERROR, COUNT, HANDLE = 0xA965, 0xA967, 0xAAA4     # [confirmed: F040] 214B's DOS error, last read count, handle
GAME_PTR = 0xA923


def _local(mem, r, off):
    """`les di, ptr [bp + off]`."""
    r.di = ss16(mem, r, r.bp + off)
    r.es = ss16(mem, r, r.bp + off + 2)
    return r.es, r.di


def _files(mem):
    files = mem.keys
    if files is None or not hasattr(files, "open_file"):
        raise PortError("214B's file library reached with no host file service (the kit's keys have no open_file)")
    return files


# -- the host's file service (214B's DOS library) ------------------------------------------------------------------
@HOST.port("214B:1BF5", ret="retf 4")
def dos_open_file_rw(mem, variant):
    """1BF5 -> 1A5F(name, 3D02h) -> 19F4: open the Pascal-string file name for reading and writing; AL = 1 if DS:A965
    is 0 after."""
    r = Regs(mem)
    r.enter(0x52)
    seg, off = ss16(mem, r, r.bp + 8), ss16(mem, r, r.bp + 6)
    at = mem.addr(seg, off)
    name = mem.read(at + 1, min(mem.u8(at), 0x50)).decode("latin-1")
    if " " in name:                                   # 1A83 Pos(' ', name) <> 0
        mem.wds16(ERROR, 2, "214B:1A8C")
    else:
        handle = _files(mem).open_file(name)
        if handle is None:                            # 1A10: DOS's carry
            mem.wds16(HANDLE, 0, "214B:1A14")
            mem.wds16(ERROR, 2, "214B:1A1D")          # [designed] DOS's "file not found"
        else:
            mem.wds16(ERROR, 0, "214B:1A24")
            mem.wds16(HANDLE, handle, "214B:1A2D")
    r.al = int(mem.ds16(ERROR) == 0)                  # 1BDC..1BE9
    return _end(r, True)


@HOST.port("214B:1B47", ret="retf 6")
def dos_read_file(mem, variant):
    """1B47: read `count` ([bp+6]) bytes into the far buffer [bp+8] from the handle DS:AAA4."""
    r = Regs(mem)
    r.enter(0x14)
    count = ss16(mem, r, r.bp + 6)
    handle = mem.ds16(HANDLE)
    if count == 0 or handle == 0:                     # 1B4D, 1B53
        return _end(r)
    seg, off = ss16(mem, r, r.bp + 10), ss16(mem, r, r.bp + 8)
    data = bytes(_files(mem).read_file(handle, count))[:count]
    if data:                                          # DOS's write of the buffer, during 1B81's MsDos
        mem._write(mem.addr(seg, off), len(data), int.from_bytes(data, "little"), mem._at("214B:1B81"))
    mem.wds16(COUNT, count, "214B:1B89")
    # 1B8C: no carry from the host (an error is the service's PortError), so DS:A965 is not written
    if data and len(data) < count:                    # 1B9D..1BA9
        mem.wds16(COUNT, len(data), "214B:1BAE")
    return _end(r)


@HOST.port("214B:1A36", ret="retf")
def dos_close_handle(mem, variant):
    """1A36: close the handle DS:AAA4 if it is not 0 (DS:AAA4 keeps it)."""
    r = Regs(mem)
    r.enter(0x14)
    handle = mem.ds16(HANDLE)
    if handle:
        _files(mem).close_file(handle)
    return _end(r)


# -- 214B:179C, the screen 7AEC ------------------------------------------------------------------------------------
@PORTS.port("214B:179C", ret="retf")
def unpack_screen_7aec(mem, variant):
    r = Regs(mem)
    r.enter()
    r.di = 0x7AEC                                     # 179F
    src = r.di
    r.di = 0xA96A                                     # 17A4
    r = yield from guest(mem, r, "214B:0329", mem.DS, src, mem.DS, r.di, ret="214B:17AD")   # 17A9 push cs; call 0329
    return _end(r)


# -- the title's new-game path: GOAL.DAT and the manager count ------------------------------------------------------
@PORTS.port("1771:011B", ret="ret 4")
def open_data_file(mem, variant):
    """011B(name): the message 0C56 on the screen, then open the file; the original halts when it cannot."""
    r = Regs(mem)
    r.enter(0x116)
    es, di = farg(mem, r, 4)
    r.di = (r.bp - 0x15) & M16                        # 0127 lea di, [bp - 0x15]
    r.ax = 0x14
    r = yield from guest(mem, r, "23E4:0644", es, di, r.ss, r.di, r.ax, ret="1771:0135")
    r.di = 0xA96A                                     # 0135..013E
    r = yield from guest(mem, r, "214B:0329", mem.DS, 0x0C56, mem.DS, r.di, ret="1771:0144")
    r.di = (r.bp - 0x15) & M16
    r = yield from guest(mem, r, "214B:1BF5", r.ss, r.di, ret="1771:014E")
    if r.al == 0:                                     # 0150: 'Cannot load file "..." - program terminated - ', 0A10
        raise PortError("1771:011B: the file could not be opened; the original prints 'Cannot load file' and halts "
                        "(214B:0A10)")
    return _end(r)


READS = ((0x9B68, 0x0810, "01A7"), (0x9B6C, 0x8387, "01B6"), (0x9B70, 0x0BF5, "01C5"), (0x9B74, 0x06DB, "01D4"),
         (0x9B78, 0x0087, "01E3"))
DS_READS = ((0x9D80, 0x0183, "01F1"), (0x9B7C, 0x0081, "01FF"), (0x9BFD, 0x0081, "020D"), (0x9C7E, 0x0081, "021B"),
            (0x9F03, 0x0A14, "0229"))


@PORTS.port("1771:018A", ret="retf")
def load_goal_dat(mem, variant):
    """018A: open goal.dat (011B) and read it whole into five heap blocks and five DS tables, then close it."""
    r = Regs(mem)
    r.enter(2)
    r.di = 0x0181                                     # 0190: the Pascal string 'goal.dat' at CS:0181
    r = yield from guest(mem, r, "1771:011B", mem.seg(0x1771), r.di, ret="1771:0198", far=False)
    for ptr, count, ret in READS:
        es, di = _ds_far(mem, r, ptr)
        r.ax = count
        r = yield from guest(mem, r, "214B:1B47", es, di, r.ax, ret=f"1771:{ret}")
    for off, count, ret in DS_READS:
        r.di = off
        r.ax = count
        r = yield from guest(mem, r, "214B:1B47", mem.DS, r.di, r.ax, ret=f"1771:{ret}")
    r = yield from guest(mem, r, "214B:1A36", ret="1771:022E")
    return _end(r)


@PORTS.port("1771:0021", ret="ret")
def manager_count_menu(mem, variant):
    """0021: the manager-count menu until game[0] is set: '1'..'6' sets it, Enter the cursor's DS:0C4E, Esc halts."""
    r = Regs(mem)
    r.enter(4)
    _ds_far(mem, r, GAME_PTR)                         # 0027
    save_ptr(r, -4)
    r.di = 0xA96E                                     # 0031..003A
    r = yield from guest(mem, r, "214B:0329", mem.DS, 0x189C, mem.DS, r.di, ret="1771:0040")
    while True:
        r.di = 0xA96E                                 # 0040..0049
        r = yield from guest(mem, r, "214B:0329", mem.DS, 0x1B0E, mem.DS, r.di, ret="1771:004F")
        r.di = mem.ds16(0x0C4E)                       # 0053
        r.al = mem.ds8((r.di + 0x0C4F) & M16)
        r.ah = 0
        item = r.ax
        r.ax = 1
        r = yield from guest(mem, r, "214B:13C5", 0x0E, item, r.ax, ret="1771:0067")
        src = _ds_far(mem, r, 0xA96E)                 # 0067
        dst = _ds_far(mem, r, 0xA96A)                 # 006D
        r.ax = 0x0FA0
        r = yield from guest(mem, r, "23E4:025D", *src, *dst, r.ax, ret="1771:007C")
        r = yield from guest(mem, r, "214B:08DD", ret="1771:0081")
        key = mem.ds8(0xA976)
        if key == 0xAE:                               # 0081
            mem.wds8(0xA976, 0xAC, "1771:0088")
        elif key == 0xAF:                             # 008F
            mem.wds8(0xA976, 0xB1, "1771:0096")
        r.di = 0x0C4E                                 # 009B
        r.ax = 6
        r = yield from guest(mem, r, "214B:1507", mem.DS, r.di, r.ax, ret="1771:00A9")
        r.al = mem.ds8(0xA976)
        if 0x31 <= r.al <= 0x36:                      # 00AC..00B2
            r.ah = 0
            r.ax = r.ax - 0x30
            _local(mem, r, -4)
            w8(mem, r, 0, r.al, "1771:00BF")
        elif r.al == 0x0D:                            # 00C4
            r.al = mem.ds8(0x0C4E)
            _local(mem, r, -4)
            w8(mem, r, 0, r.al, "1771:00CE")
        elif r.al == 0x1B:                            # 00D3: Halt(0)
            raise PortError("1771:0021: Esc at the manager count; the original halts (23E4:00D8)")
        _local(mem, r, -4)                            # 00DE
        if rb(mem, r, 0):
            break
    return _end(r)


# -- init_new_game and what it reaches -----------------------------------------------------------------------------
@PORTS.port("1771:97CC", ret="retf 2")
def make_squad(mem, variant):
    """97CC(country): the country's group/seed bytes, its rating in [A91F], and its 20 players (make_player)."""
    r = Regs(mem)
    r.enter(6)
    country = ss16(mem, r, r.bp + 6)
    r.ax = country                                    # 97D2
    r.dx = 0xBF
    mul(r, r.dx)
    _ds_far(mem, r, 0xA917)
    r.di = r.di + r.ax
    save_ptr(r, -6)
    r.ax = country                                    # 97E6
    _ds_far(mem, r, 0xA978)
    w16(mem, r, 0, r.ax, "1771:97ED")
    _local(mem, r, -6)
    r.al = rb(mem, r, 0x2B)
    _local(mem, r, -6)
    w8(mem, r, 0x29, r.al, "1771:97FA")
    _local(mem, r, -6)
    r.al = rb(mem, r, 0x2A)
    _local(mem, r, -6)
    w8(mem, r, 0x28, r.al, "1771:9808")
    r = yield from guest(mem, r, "1771:10E7", country, ret="1771:9813")   # 980F push cs; call 110E7 (IP wraps)
    r.cx = (r.cx & 0xFF00) | r.al                     # 9813 mov cl, al
    _local(mem, r, -6)
    r.al = rb(mem, r, 0x2E)
    r.ah = 0
    r.dx = 3
    mul(r, r.dx)
    _ds_far(mem, r, 0xA91F)
    r.di = r.di + r.ax
    w8(mem, r, 1, r.cx, "1771:9829")
    for k in range(1, 0x15):
        r.local16(-2, k)                              # 982D / 9834
        r.ax = k << 1
        _local(mem, r, -6)
        r.di = r.di + r.ax
        word = rw(mem, r, -2)                         # 9841 push word ptr es:[di - 2]
        r.ax = k                                      # 9848
        r.cx = r.ax
        r.ax = country
        r.dx = 0x14
        mul(r, r.dx)
        r.di = r.ax + r.cx
        r.al = mem.ds8((r.di - 0x60FE) & M16)         # 9859: DS:9F02 + 20 * country + k
        r.ah = 0
        position = r.ax
        r.al = 1                                      # 9860 mov al, 1; push ax (AH = 0, from 985D)
        r = yield from guest(mem, r, "1771:96D3", word, country, position, r.ax, ret="1771:9867")
    return _end(r)


@PORTS.port("1771:9A40", ret="ret")
def load_countries(mem, variant):
    """9A40: the 128 countries' order (+2B), group and slot (+2A, +2C), index (+2E, [A91F]), byte +2D and squad
    words, each squad made by 97CC."""
    r = Regs(mem)
    r.enter(0x0A)

    def country_ptr(index):
        r.ax = index
        r.dx = 0xBF
        mul(r, r.dx)
        _ds_far(mem, r, 0xA917)
        r.di = r.di + r.ax
        save_ptr(r, -0x0A)

    r.ax = 0
    r.local16(-6, 0)                                  # 9A48
    for i in range(1, 0x81):                          # 9A4B..9A7E
        r.local16(-4, i)
        r.di = i
        r.al = mem.ds8((r.di - 0x6403) & M16)         # DS:9BFD + i
        r.ah = 0
        country_ptr(r.ax)
        r.al = i
        _local(mem, r, -0x0A)
        w8(mem, r, 0x2B, r.al, "1771:9A75")
    for i in range(1, 0x81):                          # 9A80..9AD0
        r.local16(-4, i)
        r.di = i
        r.al = mem.ds8((r.di - 0x6382) & M16)         # DS:9C7E + i
        r.ah = 0
        country_ptr(r.ax)
        q, rem = divmod(i - 1, 0x20)                  # 9AA4 dec ax; xor dx, dx; mov cx, 0x20; div cx
        r.cx = 0x20
        r.ax, r.dx = rem + 1, q                       # 9AAF xchg dx, ax; inc ax
        _local(mem, r, -0x0A)
        w8(mem, r, 0x2A, r.al, "1771:9AB4")
        r.ax, r.dx = q + 1, rem                       # 9AB8..9AC3
        _local(mem, r, -0x0A)
        w8(mem, r, 0x2C, r.al, "1771:9AC7")
    for i in range(1, 0x81):                          # 9AD2..9B13
        r.local16(-4, i)
        country_ptr(i)
        r.al = i
        _local(mem, r, -0x0A)
        w8(mem, r, 0x2E, r.al, "1771:9AF6")
        r.cx = (r.cx & 0xFF00) | i                    # 9AFA mov cl, [bp - 4]
        r.ax = i
        r.dx = 3
        mul(r, r.dx)
        _ds_far(mem, r, 0xA91F)
        r.di = r.di + r.ax
        w8(mem, r, 0, r.cx, "1771:9B0B")
    for i in range(1, 0x81):                          # 9B15..9B77
        r.local16(-4, i)
        country_ptr(i)
        r.di = i
        r.al = mem.ds8((r.di - 0x6484) & M16)         # DS:9B7C + i
        _local(mem, r, -0x0A)
        w8(mem, r, 0x2D, r.al, "1771:9B3D")
        base = ss16(mem, r, r.bp - 6)
        for k in range(1, 0x15):                      # 9B41..9B65
            r.local16(-2, k)
            r.dx = base + k
            r.ax = k << 1
            _local(mem, r, -0x0A)
            r.di = r.di + r.ax
            w16(mem, r, -2, r.dx, "1771:9B5D")
        r = yield from guest(mem, r, "1771:97CC", i, ret="1771:9B6E")      # 9B6A push cs; call 97CC
        r.local16(-6, (ss16(mem, r, r.bp - 6) + 0x14) & M16)                # 9B6E
    return _end(r)


@PORTS.port("1771:9B85", ret="retf")
def init_new_game(mem, variant):
    """9B85: the countries (9A40), then the game record's season, stage and options, the two save names 'G-0' and
    'S-0', and the three bytes at [A92B] + 4B40."""
    r = Regs(mem)
    r.enter(8)
    _ds_far(mem, r, GAME_PTR)                         # 9B8B
    save_ptr(r, -4)
    r = yield from guest(mem, r, "1771:9A40", ret="1771:9B98", far=False)
    r.ax = (mem.ds16(0xA9FD) + 1) & M16               # 9B98 the DOS year + 1
    _local(mem, r, -4)
    w16(mem, r, 0x3A, r.ax, "1771:9B9F")
    _local(mem, r, -4)
    r.al = rb(mem, r, 0x3A)
    if r.al & 1:                                      # 9BAA shr al, 1; jae
        _local(mem, r, -4)
        w16(mem, r, 0x3A, rw(mem, r, 0x3A) + 1, "1771:9BB1")
    _local(mem, r, -4)
    r.ax = 0
    w16(mem, r, 0x38, r.ax, "1771:9BBA")
    _local(mem, r, -4)
    q, rem = divmod(rw(mem, r, 0x3A), 4)              # 9BC1..9BCC div cx; xchg dx, ax
    r.cx = 4
    r.ax, r.dx = rem, q
    r.al = int(r.ax == 2)                             # 9BCD..9BD6
    _local(mem, r, -4)
    w8(mem, r, 0x40, r.al, "1771:9BDB")
    _local(mem, r, -4)
    r.al = rb(mem, r, 0x40)
    cbw(r)                                            # 9BE6 cwde (16-bit: cbw)
    r.di = r.ax
    r.al = mem.ds8((r.di + 0x118E) & M16)
    _local(mem, r, -4)
    w8(mem, r, 0x3C, r.al, "1771:9BF0")
    for k, value, at in ((0x3D, 1, "9BF7"), (0x3E, 2, "9BFF"), (0x3F, 1, "9C07"), (0x41, 1, "9C0F")):
        _local(mem, r, -4)
        w8(mem, r, k, value, f"1771:{at}")
    for name, k, ret in ((0x9B7D, 0x6C, "9C2B"), (0x9B81, 0xBD, "9C42")):
        r.di = name                                   # 9C14 / 9C2B
        _local(mem, r, -4)
        r.di = r.di + k
        r.ax = 0x50
        r = yield from guest(mem, r, "23E4:0644", mem.seg(0x1771), name, r.es, r.di, r.ax, ret=f"1771:{ret}")
    _ds_far(mem, r, 0xA92B)                           # 9C42
    r.di = r.di + 0x4B40
    save_ptr(r, -8)
    for k, value, at in ((0, 0xFF, "9C53"), (1, 0, "9C5A"), (2, 0, "9C62")):
        _local(mem, r, -8)
        w8(mem, r, k, value, f"1771:{at}")
    return _end(r)


# -- the driver ----------------------------------------------------------------------------------------------------
TITLE_KEY = 0x6E                # [designed: T143c1] 'n': any key outside the title's load set (CS:07EC); E041's 'n'
MANAGER_KEY = 0x0D              # [designed: T143c1] Enter: the menu's cursor DS:0C4E, one manager (E041's run)
DOS_HANDLE = 5                  # [measured: F040] DS:AAA4 = 5 at 0000:003A: DOS's first free handle after the five
                                # standard ones
MAIN_BP = 0x3FFE                # [measured: F040] the main program's frame (001E push bp; mov bp, sp; sub sp, 2)
TITLE_BP = 0x3FF6               # the title's frame below its return address 0000:0029 at 3FF8


class KeysDone(Exception):
    """The kit's key read with no key left: where a new game stops (E038's "keys done", the first manager menu)."""

    def __init__(self, site):
        super().__init__(f"a key read at {site} with no key left")
        self.site = site


class Choose:
    """A key that chooses a country in the country browser (1771:26B9): DOWN (0xB1) until the browser's highlighted
    entry is `country`, then Enter. The highlighted entry is the list at DS:9B56's far pointer, at
    [DS:0DB4] + [DS:0DB6] - 1 (26B9 at 2797..27A7 and 29F7..2A07; DOWN moves 0DB6, then pages 0DB4 by 16 at 294C..296E).
    [confirmed: static/goal-exe/code, 1771:26B9]"""

    LIMIT = 128         # the browser's list has fewer entries (0DB4 stops at 0x71, 0DB6 at 0x10)

    def __init__(self, country):
        self.country = country
        self.downs = 0

    def press(self, m, keys, site):
        ds = m.DS * 16
        word = lambda a: int.from_bytes(m.read(a, 2), "little")
        at = word(ds + 0x0DB4) + m.read(ds + 0x0DB6, 1)[0] - 1
        listed = m.read(word(ds + 0x9B56) + 16 * word(ds + 0x9B58) + at, 1)[0]
        if listed == self.country:
            return 0x0D
        if self.downs >= self.LIMIT:
            raise PortError(f"country {self.country} is not in the country browser")
        self.downs += 1
        keys.insert(0, self)
        return 0xB1


class Pauses:
    """Enter for every 'press a key' pause (000E:05F6, its read at 000E:0629) until another key read: there the keys
    are done (KeysDone). [confirmed: static/goal-exe/code, 000E:05F6..0629]"""

    SITE = "000E:0629"

    def press(self, m, keys, site):
        if site != self.SITE:
            raise KeysDone(site)
        keys.insert(0, self)
        return 0x0D


class Host:
    """The kit's services to the ports of a new game: the keys of the menus (each written as 214B:08DD writes it) and
    the files (GOAL.DAT, served whole and in order)."""

    def __init__(self, machine, files, keys, time=None):
        self.m = machine
        self.time = time            # (hour, minute, second, hundredths): DOS's answer to INT 21h AH=2Ch (Randomize)
        self.files = {name.upper(): bytes(data) for name, data in files.items()}
        self.keys = list(keys)
        self.open = {}
        self.log = []

    def open_file(self, name):
        data = self.files.get(name.upper())
        self.log.append(("open", name, data is not None))
        if data is None:
            return None
        handle = DOS_HANDLE
        while handle in self.open:
            handle += 1
        self.open[handle] = [data, 0]
        return handle

    def read_file(self, handle, count):
        data, at = self.open[handle]
        part = data[at:at + count]
        self.open[handle][1] = at + len(part)
        self.log.append(("read", handle, count, len(part)))
        return part

    def dos_time(self):
        """CX = hour:minute, DX = second:hundredths, as INT 21h AH=2Ch returns them."""
        if self.time is None:
            raise PortError("the new game reads the DOS time (Randomize, 23E4:11D7) and the host has none")
        h, mi, se, hs = self.time
        self.log.append(("time", tuple(self.time)))
        return (h << 8) | mi, (se << 8) | hs

    def close_file(self, handle):
        self.log.append(("close", handle))
        self.open.pop(handle, None)

    def keypressed(self, site):
        return bool(self.keys)

    def key(self, site):
        if not self.keys:
            raise KeysDone(site)
        key = self.keys.pop(0)
        if isinstance(key, (Choose, Pauses)):
            key = key.press(self.m, self.keys, site)
        self.log.append(("key", site, key))
        m = self.m
        m.write_as(m.DS * 16 + 0xA976, 1, key, m.lin("214B:0947"))
        m.write_as(m.DS * 16 + 0xA977, 1, key, m.lin("214B:097C"))
        m.set_reg("ax", (m.reg("ax") & 0xFF00) | key)
        return key


def _machine(memory, load, host_factory):
    from . import install, load as load_ports
    from .engine import PortMachine
    m = PortMachine(memory, load)
    host = host_factory(m)
    loaded = []
    for reg, variant in load_ports(["all"]):
        real = Registry(reg.name, reg.doc)
        for entry in reg.entries.values():
            if entry.stub is None:
                real._add(entry)
        if real.entries:
            loaded.append((real, variant))
    from .newgame_ui import STUBBED
    loaded.append((HOST, None))
    loaded.append((STUBBED, None))
    install(m, loaded, keys=host)
    return m, host


def _call(m, target, ret, far, timeout_s, args=()):
    """The listing's call of `target` with the argument words `args` (pushed in order) from the current SS:SP,
    returning to `ret` ('SSSS:OOOO'); runs it."""
    sp = m.reg("sp")
    rseg, roff = (int(x, 16) for x in ret.split(":"))
    words = list(args) + ([m.seg(rseg)] if far else []) + [roff]
    for w in words:
        sp = (sp - 2) & M16
        m.write(m.reg("ss") * 16 + sp, (w & M16).to_bytes(2, "little"))
    m.set_reg("sp", sp)
    tseg, toff = (int(x, 16) for x in target.split(":"))
    m.set_reg("cs", m.seg(tseg))
    m.set_reg("eip", toff)
    stopped = m.run(m.lin(ret), timeout_s, fresh=True)
    if stopped is not None:
        raise PortError(f"{target} stopped at {stopped} before its return to {ret}")


def through_title(tables, goal_dat, *, load, year, tick, calibration=None, memory_top=None, manager_keys=None,
                  files=None, timeout_s=600, keys=None, time=None):
    """The machine at 0000:003A, the main program's call of the country selection 1771:2D15, after the title's key
    and the manager count; returns (PortMachine, Host). `manager_keys` are the keys of the manager-count menu
    (default Enter); `files` replaces {'GOAL.DAT': goal_dat} (a test of the refusal)."""
    from . import startup
    kw = {}
    if calibration is not None:
        kw["calibration"] = calibration
    if memory_top is not None:
        kw["memory_top"] = memory_top
    memory = startup.title(tables, load=load, year=year, tick=tick, **kw)
    m, host = _machine(memory, load, lambda m: Host(m, {"GOAL.DAT": goal_dat} if files is None else files,
                                                       ([MANAGER_KEY] if manager_keys is None else list(manager_keys))
                                                       + list(keys or ()), time))
    ss = m.seg(startup.SS_PARAGRAPH)
    lin = lambda off: ss * 16 + off
    # The stack the title's key read leaves [measured: F040, E039's title at SP 3FF0]: the main program's frame, the
    # title's return address 0000:0029 and its frame.
    m.write(lin(TITLE_BP), MAIN_BP.to_bytes(2, "little"))
    m.write(lin(TITLE_BP + 2), (0x0029).to_bytes(2, "little") + m.seg(0).to_bytes(2, "little"))
    # 214B:08DD's answer at the title, as it writes it (0947 DS:A976, 097C DS:A977)
    m.write_as(m.DS * 16 + 0xA976, 1, TITLE_KEY, m.lin("214B:0947"))
    m.write_as(m.DS * 16 + 0xA977, 1, TITLE_KEY, m.lin("214B:097C"))
    m.write(lin(TITLE_BP - 2), b"\x00")               # 087B mov [bp - 2], al: not in the load set
    for name, value in (("ss", ss), ("sp", TITLE_BP - 2), ("bp", TITLE_BP), ("ds", m.DS), ("es", m.DS)):
        m.set_reg(name, value)
    _call(m, "1771:018A", "1771:08A5", True, timeout_s)    # 08A1 push cs; call 018A
    _call(m, "1771:0021", "1771:08A8", False, timeout_s)   # 08A5 call 0021
    m.write(lin(TITLE_BP - 1), b"\x00")               # 08AB mov [bp - 1], al
    m.set_reg("ax", m.reg("ax") & 0xFF00)             # 08AE mov al, [bp - 1]: 0, a new game
    m.set_reg("sp", TITLE_BP + 6)                     # 08B1 mov sp, bp; pop bp; retf
    m.set_reg("bp", MAIN_BP)
    _call(m, "214B:179C", "0000:0035", True, timeout_s)    # 0030
    _call(m, "1771:9B85", "0000:003A", True, timeout_s)    # 0035
    return m, host


def to_menu(tables, goal_dat, *, load, year, tick, time, keys, calibration=None, memory_top=None, timeout_s=1200):
    """The machine at the first manager menu: the main program from 0000:003A, after through_title, with `keys` for
    the country selection and the manager's name (after 'n' and the manager count's Enter), until a key read finds no
    key left (000E:7439's). `time` is DOS's (hour, minute, second, hundredths). Returns (PortMachine, Host, site)."""
    m, host = through_title(tables, goal_dat, load=load, year=year, tick=tick, calibration=calibration,
                            memory_top=memory_top, keys=keys, time=time, timeout_s=timeout_s)
    ds = m.DS * 16
    word = lambda a: int.from_bytes(m.read(a, 2), "little")
    far = lambda off: word(ds + off) + 16 * word(ds + off + 2)
    ss = m.reg("ss")
    try:
        _call(m, "1771:2D15", "0000:003F", True, timeout_s)             # 003A
        managers = m.read(far(GAME_PTR), 1)[0]                            # 003F..0048
        m.write(ss * 16 + MAIN_BP - 2, managers.to_bytes(2, "little"))
        for loop, (call, ret, at) in enumerate((("000E:68A4", "0000:0078", 0x0073), ("000E:60CB", "0000:00BE", 0x00B9))):
            if loop:
                _call(m, "1771:76B1", "0000:0085", True, timeout_s)     # 0080
                managers = m.read(far(GAME_PTR), 1)[0]                    # 0085..008E
                m.write(ss * 16 + MAIN_BP - 2, managers.to_bytes(2, "little"))
            for i in range(1, managers + 1):
                at_write = "0000:0053" if i == 1 and not loop else "0000:0099" if i == 1 else \
                    "0000:0058" if not loop else "0000:009E"
                m.write_as(ds + 0x7B68, 2, i, m.lin(at_write))           # DS:7B68, the manager index
                country = m.read(far(0xA91F) + 3 * (i + 0x80), 1)[0]
                m.set_reg("ax", country)
                _call(m, call, ret, True, timeout_s, args=(country,))
        _call(m, "000E:7439", "0000:00CB", True, timeout_s)             # 00C6: the main menu loop
    except KeysDone as done:
        return m, host, done.site
    raise PortError("the main menu loop returned without a key read")
