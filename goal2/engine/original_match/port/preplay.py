"""T140a-d: the manager menu's Play action pre-step routines, ported (upstream #705).

main_menu_loop 000E:7439's Play branch (000E:772A-77CB) calls 57E5 (managed retirement scan, which calls 56F3
replace_retiree) and 5CF4 (finals squad news) before play_round (T130; route.py). Read named/seg_000E_04.c and
named/seg_1771_*.c before code/seg_000E_07.asm and seg_1771_03/07.asm. Each routine keeps its listing's return address,
near/far frame, partial registers, ordered draws and writes; callees that are already ported run as their ports.
"""
from . import Registry
from .contests import ss8, ss16
from .geometry import cbw, mul
from .mem import s16
from .restarts import _end
from .runtime import Regs
from .setup import farg, guest, member, player_of, rb, rw, w8, w16
from .contests import pop
from .silent import _ds_far, save_ptr

PORTS = Registry('preplay', "the Play action's retirement and finals-news pre-step routines (T140)")
PORTS.variant('pick-wrap-limit-off-by-one', '4CF7 at 4D2F: wrap the first scan one slot late')
PORTS.variant('news-draw-dropped', '544D at 545D: omit the news-choice draw')
PORTS.variant('rank-compare-inclusive-dropped', '1B2E at 1BB0: insert only above an equal entry (jb for jbe)')
PORTS.variant('rank-shift-short', '1B2E at 1C06: move one entry less')
PORTS.variant('replacement-first-draw-dropped', '54F0 at 553D: omit the first of the two rating draws')
PORTS.variant('replacement-pool-count-dropped', '54F0 at 5654: do not count the pool words')
PORTS.variant('replacement-count-limit-off-by-one', '54F0 at 56AC: raise the strength only when fewer than 19 are below')
PORTS.variant('retire-news-age-text-dropped', '50D4 at 5186: leave out the age line')
PORTS.variant('retire-news-draw-dropped', '50D4 at 5142: omit the first of the four choice draws')
PORTS.variant('retire-news-flag-inverted', '50D4 at 534C: store the opposite verdict in the parent flag')
PORTS.variant('retirement-flag-write-dropped', '56F3 at 570D: leave the manager\'s retirement flag clear')
PORTS.variant('retirement-announce-dropped', '56F3 at 5712: never run the retirement news')
PORTS.variant('retiree-record-not-cleared', '56F3 at 57C0: leave the retiree\'s 20 bytes')
PORTS.variant('scan-pool-start-not-decremented', '57E5 at 58BE: start the pool walk one word late')
PORTS.variant('scan-squad-ends-early', '57E5 at 589D: stop the squad scan at the nineteenth word')
PORTS.variant('finals-flag-write-dropped', '5AC5 at 5AFC: leave the finals-news flag clear')
PORTS.variant('finals-heading-draw-dropped', '5AC5 at 5B4F: omit the first heading draw')
PORTS.variant('finals-manager-restore-dropped', '5CF4 at 5D9A: leave the borrowed manager byte')
PORTS.variant('finals-window-test-inverted', '5CF4 at 5D8A: show the page when the kind is not in the set')
PORTS.variant('action-next-manager-dropped', '772A at 77C7: do not move to the next manager')
PORTS.variant('action-finals-before-retirements', '772A: ask the finals news (5CF4) before the retirement scan (57E5)')
PORTS.variant('news-order-swapped', '544D at 548C: exchange the two texts of the first choice')
M16 = 0xFFFF
PLAYERS_FIRST, PLAYERS_LAST = 1, 0xBF3         # [confirmed: code/seg_1771_07.asm 4D2F, 4D6A: the record words wrap at 0xBF4]
POOL_BASE = 0xA00                              # [confirmed: 4D06 add ax, 0xa00; the scan starts one above the draw]


@PORTS.port('1771:4CF7', ret='retf')
def pick_unretired_player(mem, variant):
    """4CF7-4D89: a random player word near the pool's top (0xA00 + rand(0x1F3)); from its successor on, the first
    word whose record's first byte is nonzero (wrapping from 0xBF4 to 0xA01); when the scan comes back to the draw,
    a second scan from rand(0xBF3) with 0xBF4 wrapping to 1. Returns the word in AX."""
    r = Regs(mem)
    r.enter(6)                                                     # 4CF7
    r.ax = 0x1F3
    r = yield from guest(mem, r, '214B:06B1', r.ax, ret='1771:4D06')  # 4CFD-4D01
    base = (r.ax + POOL_BASE) & M16                                # 4D06
    r.ax = base
    r.local16(-4, base)                                            # 4D09
    word = (base + 1) & M16                                        # 4D0C-4D10
    r.local16(-6, word)
    limit = 0xBF4 + (1 if variant == 'pick-wrap-limit-off-by-one' else 0)
    while True:                                                    # 4D13
        player_of(mem, r, word)
        if rb(mem, r, 0) == 0:                                     # 4D21 cmp byte es:[di], 0
            break
        if word == base:                                           # 4D2A
            break
        word = 0xA01 if word >= limit else (word + 1) & M16       # 4D2F-4D3D
        r.local16(-6, word)
    if word == base:                                               # 4D42
        r.ax = 0xBF3
        r = yield from guest(mem, r, '214B:06B1', r.ax, ret='1771:4D53')
        word = r.ax                                                # 4D53
        r.local16(-6, word)
        while True:                                                # 4D56
            player_of(mem, r, word)
            if rb(mem, r, 0) == 0:                                 # 4D64
                break
            word = 1 if word >= 0xBF4 else (word + 1) & M16        # 4D6A-4D78
            r.local16(-6, word)
    r.ax = word                                                    # 4D7D
    r.local16(-2, word)
    return _end(r)


@PORTS.port('000E:544D', ret='ret 2')
def retirement_news_choice(mem, variant):
    """544D-54ED, a nested routine of 56F3 (its caller's BP is [bp + 4]): when the parent's flag [parent - 0xC] is set,
    rand(3) picks one of three news calls 075F: 1 and 2 pair the retiree's name (DS:9B6C + 11 * [parent - 9]) with the
    texts CS:5429 / CS:5438 and CS:5437, 3 the manager's club name (DS:9B68 + 16 * [parent + 4])."""
    r = Regs(mem)
    r.enter(0)                                                     # 544D
    parent = ss16(mem, r, r.bp + 4)                                # 5450
    r.di = parent
    if ss8(mem, r, parent - 0xC) == 0:                             # 5453
        return _end(r)
    r.ax = 3
    if variant != 'news-draw-dropped':
        r = yield from guest(mem, r, '214B:06B1', r.ax, ret='000E:5466')  # 545D-5461
    else:
        r.ax = 1
    choice = r.ax
    cs = mem.seg(0x000E)
    if choice in (1, 2):                                           # 5466 / 548E
        word = ss16(mem, r, parent - 9)
        r.ax, r.dx = word, 0xB
        mul(r, r.dx)
        name = _ds_far(mem, r, 0x9B6C)
        r.di = (r.di + r.ax) & M16
        name = (r.es, r.di)
        a, b = (0x5429, 0x5437) if choice == 1 else (0x5438, 0x5437)
        if variant == 'news-order-swapped' and choice == 1:
            a, b = b, a
        r.di = b
        r = yield from guest(mem, r, '000E:075F', *name, cs, a, cs, b, ret='000E:548C' if choice == 1 else '000E:54B4', far=False)
    elif choice == 3:                                              # 54B6
        club = ss16(mem, r, parent + 4)
        r.ax = (club << 4) & M16
        _ds_far(mem, r, 0x9B68)
        r.di = (r.di + r.ax) & M16
        club_ptr = (r.es, r.di)
        r.di = 0x5447
        word = ss16(mem, r, parent - 9)
        r.ax, r.dx = word, 0xB
        mul(r, r.dx)
        _ds_far(mem, r, 0x9B6C)
        r.di = (r.di + r.ax) & M16
        name = (r.es, r.di)
        r = yield from guest(mem, r, '000E:075F', *club_ptr, cs, 0x5447, *name, ret='000E:54EA', far=False)
    return _end(r)


@PORTS.port('1771:1B2E', ret='retf 6')
def rank_table_insert(mem, variant):
    """1B2E-1C80 (Pascal: the player word [bp + 0xA], the country index [bp + 8], the table flag [bp + 6]): the
    player's value (the word at +0xA of its record when the flag is set, else +8) goes into the country's ten-entry
    table (DS:A93B when the flag is set, else DS:A937; 0x8C bytes a country, 14 an entry, the value word first) at
    the first entry whose value is not above it: the entries from there move up one place (214B:003C), the entry
    takes the player's name (23E4:0644, 10 characters, from DS:9B6C + 11 * word), its byte DS:9B70[word] and the
    value (+0xC)."""
    r = Regs(mem)
    r.enter(0x10)                                                  # 1B2E
    word = ss16(mem, r, r.bp + 0xA)
    player_of(mem, r, word)                                        # 1B34-1B40
    save_ptr(r, -0xC)                                              # 1B42-1B45
    flag = ss8(mem, r, r.bp + 6)
    r.es, r.di = ss16(mem, r, r.bp - 0xA), ss16(mem, r, r.bp - 0xC)
    r.ax = rw(mem, r, 0xA if flag else 8)                          # 1B4C-1B61
    value = r.ax
    r.local16(-4, value)
    _ds_far(mem, r, 0xA93B if flag else 0xA937)                    # 1B64-1B85
    r.ax, r.dx = r.di, r.es
    r.local16(-8, r.ax)
    r.local16(-6, r.dx)
    index = 1
    r.local16(-2, index)                                           # 1B88
    country = ss16(mem, r, r.bp + 8)

    def entry(k, plus):
        """`mov ax, k; mov dx, 0xe; mul dx; mov cx, ax; mov ax, [bp + 8]; mov dx, 0x8c; mul dx; les di, [bp - 8];
        add di, ax; add di, cx; add di, plus`: the entry's address."""
        r.ax, r.dx = k, 0xE
        mul(r, r.dx)
        r.cx = r.ax
        r.ax, r.dx = country, 0x8C
        mul(r, r.dx)
        r.es, r.di = ss16(mem, r, r.bp - 6), ss16(mem, r, r.bp - 8)
        r.di = (r.di + r.ax) & M16
        r.di = (r.di + r.cx) & M16
        r.di = (r.di + plus) & M16
        return r.es, r.di

    while True:
        entry(index, 0)                                            # 1B92-1BA9
        r.ax = mem.u16(mem.addr(r.es, (r.di - 0x8E) & M16))               # 1BAB
        above = r.ax >= value if variant == 'rank-compare-inclusive-dropped' else r.ax > value
        if not above:                                              # 1BB0 jbe 1BB8
            if index < 0xA:                                        # 1BB8
                src = entry(index, 0xFF66)                         # 1BC4-1BD7, pushed at 1BDB
                dst = entry(index + 1, 0xFF66)                     # 1BDD-1BF7, pushed at 1BFB
                r.ax = 0xA - index
                r.cx = 0xE
                mul(r, r.cx)                                       # 1BFD-1C06
                if variant == 'rank-shift-short':
                    r.ax = (r.ax - 0xE) & M16
                r = yield from guest(mem, r, '214B:003C', *src, *dst, r.ax, ret='1771:1C0E')
            ptr = entry(index, 0xFF66)                             # 1C0E-1C27
            r.local16(-0x10, r.di)
            r.local16(-0xE, r.es)
            r.ax, r.dx = word, 0xB                                 # 1C31-1C37
            mul(r, r.dx)
            _ds_far(mem, r, 0x9B6C)
            r.di = (r.di + r.ax) & M16
            name = (r.es, r.di)
            r.es, r.di = ptr[0], (ptr[1] + 1) & M16                # 1C41-1C44
            r.ax = 0xA
            r = yield from guest(mem, r, '23E4:0644', *name, r.es, r.di, r.ax, ret='1771:1C53')
            r.ax = word                                            # 1C53-1C5C
            _ds_far(mem, r, 0x9B70)
            r.di = (r.di + r.ax) & M16
            r.al = mem.u8(mem.addr(r.es, r.di))
            r.es, r.di = ss16(mem, r, r.bp - 0xE), ss16(mem, r, r.bp - 0x10)
            w8(mem, r, 0, r.al, '1771:1C62')
            r.ax = ss16(mem, r, r.bp - 4)                          # 1C65-1C6B
            r.es, r.di = ss16(mem, r, r.bp - 0xE), ss16(mem, r, r.bp - 0x10)
            w16(mem, r, 0xC, r.ax, '1771:1C6B')
            index = 0xA
            r.local16(-2, index)                                   # 1C6F
        if index == 0xA:                                           # 1C74
            break
        index += 1                                                 # 1B8F
        r.local16(-2, index)
    return _end(r)


def _below(mem, r, es, di):
    """55F6-561F (also 5676-569D): a record's rating byte +1 against 4 more than DS:0x76[position byte +7 == 0]; the
    registers the listing leaves (AX the rating, DX the threshold). True when the rating is the lower one (no `jge`)."""
    r.es, r.di = es, di
    r.al = 1 if mem.u8(mem.addr(es, (di + 7) & M16)) == 0 else 0
    cbw(r)
    r.di = r.ax
    r.al = mem.ds8((r.di + 0x76) & M16)
    r.ah = 0
    r.ax = (r.ax + 4) & M16
    r.dx = r.ax
    r.es, r.di = es, di
    r.al = mem.u8(mem.addr(es, (di + 1) & M16))
    r.ah = 0
    return s16(r.ax) < s16(r.dx)


@PORTS.port('000E:54F0', ret='ret 4')
def create_managed_replacement(mem, variant):
    """54F0-56F0, a nested routine of 56F3 (the parent's BP is [bp + 4]; [bp + 6] the retiree's word; the parent's
    [-9] the new record's word, [+4] the country, [-7] the manager): 1771:96D3 makes the record in the retiree's
    position (managed); its rating +1 = DS:0x78[position byte == 0] + b - a for two rand(6) draws a, b; 1771:32EB;
    caps, goals and status zeroed; a new initial from 1771:0000 in DS:9B70[word]; then the squad's twenty and the
    manager's eighty pool words are counted whose rating is below DS:0x76[..] + 4 (the new record included) and,
    below twenty, the rating is set to DS:0x76[..] + rand(3) and 32EB runs again."""
    r = Regs(mem)
    r.enter(0x10)                                                  # 54F0
    parent = ss16(mem, r, r.bp + 4)                                # 54F6
    word = ss16(mem, r, parent - 9)
    player_of(mem, r, word)
    save_ptr(r, -8)                                                # 5508-550B
    mine = (r.es, r.di)
    country = ss16(mem, r, parent + 4)                             # 5511-5534: the four arguments of 96D3
    player_of(mem, r, ss16(mem, r, r.bp + 6))
    r.al = rb(mem, r, 7)
    r.ah = 0
    r = yield from guest(mem, r, '1771:96D3', word, country, r.ax, 1, ret='000E:5539')
    r.ax = 6
    if variant != 'replacement-first-draw-dropped':
        r = yield from guest(mem, r, '214B:06B1', r.ax, ret='000E:5542')
    else:
        r.ax = 1
    r.push(r.ax)                                                   # 5542
    r.ax = 6
    r = yield from guest(mem, r, '214B:06B1', r.ax, ret='000E:554C')
    r.dx = r.ax                                                    # 554C
    r.es, r.di = mine
    r.al = 1 if mem.u8(mem.addr(r.es, (r.di + 7) & M16)) == 0 else 0
    cbw(r)
    r.di = r.ax
    r.al = mem.ds8((r.di + 0x78) & M16)
    r.ah = 0
    r.ax = (r.ax + r.dx) & M16
    r.dx = pop(mem, r)
    r.ax = (r.ax - r.dx) & M16
    r.es, r.di = mine
    w8(mem, r, 1, r.al, '000E:556F')
    r = yield from guest(mem, r, '1771:32EB', ss16(mem, r, parent - 9), ret='000E:557F')
    r.es, r.di = mine
    r.ax = 0
    w16(mem, r, 8, r.ax, '000E:5584')                              # 557F-5591
    r.es, r.di = mine
    r.ax = 0
    w16(mem, r, 0xA, r.ax, '000E:558D')
    r.es, r.di = mine
    w8(mem, r, 0x10, 0, '000E:5594')
    r = yield from guest(mem, r, '1771:0000', ret='000E:559E')
    r.dx = (r.dx & 0xFF00) | r.al                                  # 559E
    r.ax = ss16(mem, r, parent - 9)
    _ds_far(mem, r, 0x9B70)
    r.di = (r.di + r.ax) & M16
    w8(mem, r, 0, r.dx & 255, '000E:55AD')
    r.ax = 0                                                       # 55B0
    r.local16(-2, 0)
    count = 0
    k = 1
    r.local16(-4, k)
    while True:                                                    # 55BF: the squad's twenty
        r.ax = ss16(mem, r, parent + 4)
        r.dx = 0xBF
        mul(r, r.dx)
        _ds_far(mem, r, 0xA917)
        r.di = (r.di + r.ax) & M16
        save_ptr(r, -0xC)
        r.ax = (k << 1) & M16
        r.es, r.di = ss16(mem, r, r.bp - 0xA), ss16(mem, r, r.bp - 0xC)
        r.di = (r.di + r.ax) & M16
        r.ax = mem.u16(mem.addr(r.es, (r.di - 2) & M16))
        r.dx = 0x14
        mul(r, r.dx)
        _ds_far(mem, r, 0xA91B)
        r.di = (r.di + r.ax) & M16
        save_ptr(r, -0x10)
        if _below(mem, r, ss16(mem, r, r.bp - 0xE), ss16(mem, r, r.bp - 0x10)):
            count += 1
            r.local16(-2, count)
        if k == 0x14:
            break
        k += 1
        r.local16(-4, k)
    r.di = ss16(mem, r, parent - 7)                                # 562A
    r.di = (r.di << 1) & M16
    r.ax = (mem.ds16((r.di + 0x6D18) & M16) + 0x4F) & M16
    limit = r.ax
    r.local16(-0xA, limit)
    r.di = ss16(mem, r, parent - 7)
    r.di = (r.di << 1) & M16
    r.ax = mem.ds16((r.di + 0x6D18) & M16)
    if not r.ax > limit:                                           # 564D ja 56AC
        k = r.ax
        r.local16(-4, k)
        while True:                                                # 5657: the manager's pool words
            r.ax = (k << 1) & M16
            _ds_far(mem, r, 0xA927)
            r.di = (r.di + r.ax) & M16
            r.ax = mem.u16(mem.addr(r.es, r.di))
            r.dx = 0x14
            mul(r, r.dx)
            _ds_far(mem, r, 0xA91B)
            r.di = (r.di + r.ax) & M16
            r.local16(-0xE, r.di)
            r.local16(-0xC, r.es)
            if _below(mem, r, ss16(mem, r, r.bp - 0xC), ss16(mem, r, r.bp - 0xE)) and variant != 'replacement-pool-count-dropped':
                count += 1
                r.local16(-2, count)
            r.ax = k
            if k == limit:
                break
            k = (k + 1) & M16
            r.local16(-4, k)
    below_twenty = count < (0x13 if variant == 'replacement-count-limit-off-by-one' else 0x14)
    if below_twenty:                                               # 56AC jb 56B4
        r.ax = 3
        r = yield from guest(mem, r, '214B:06B1', r.ax, ret='000E:56BD')
        r.dx = r.ax
        r.es, r.di = mine
        r.al = 1 if mem.u8(mem.addr(r.es, (r.di + 7) & M16)) == 0 else 0
        cbw(r)
        r.di = r.ax
        r.al = mem.ds8((r.di + 0x76) & M16)
        r.ah = 0
        r.ax = (r.ax + r.dx) & M16
        r.es, r.di = mine
        w8(mem, r, 1, r.al, '000E:56DD')
        r = yield from guest(mem, r, '1771:32EB', ss16(mem, r, parent - 9), ret='000E:56ED')
    return _end(r)


def _callw(mem, r, target, words, ret, far):
    """The listing's call: the callee's `words` argument words are the last pushed; its own ret pops them, so earlier
    pushes (a string result's hidden pointer, the heading number) stay for the next call, as in news.py."""
    values = [pop(mem, r) for _ in range(words)]
    r.store(stack=True)
    from .guest import call
    yield call(target, *reversed(values), ret_to=f'000E:{ret:04X}', far=far)
    return Regs(mem, resumed=True)


@PORTS.port('000E:50D4', ret='ret 4')
def retirement_news(mem, variant):
    """50D4-5426, a nested routine of 56F3 (the parent's BP is [bp + 4], the retiree's word [bp + 6]): the retirement
    news page (news background, the club and position headings, the name, one of three retiring lines, the age, caps
    and goals lines when more than one, a manager quote and a left column), then the parent's flag [-0xC] := the
    player's rating - 0x7F below the country's rating (1771:10E7); with the flag clear a right-column line by caps
    (none, under eight, else a coin: the club or a name line)."""
    r = Regs(mem)
    r.enter(0x204)                                                 # 50D4
    word = ss16(mem, r, r.bp + 6)
    player_of(mem, r, word)
    save_ptr(r, -4)                                                # 50E9-50EC
    rec = (r.es, r.di)
    cs = mem.seg(0x000E)
    a, b = r.bp - 0x104, r.bp - 0x204                              # the two string buffers

    def cs_ptr(off):
        r.di = off
        r.push(cs)
        r.push(off)

    def club_ptr():
        parent = ss16(mem, r, r.bp + 4)
        r.di = parent
        r.ax = ss16(mem, r, parent + 4)
        r.ax = (r.ax << 4) & M16
        _ds_far(mem, r, 0x9B68)
        r.di = (r.di + r.ax) & M16
        r.push(r.es)
        r.push(r.di)

    def name_ptr():
        r.ax = word
        r.dx = 0xB
        mul(r, r.dx)
        _ds_far(mem, r, 0x9B6C)
        r.di = (r.di + r.ax) & M16
        r.push(r.es)
        r.push(r.di)

    def heading_text(n, off, ret):
        r.ax = n
        r.push(r.ax)
        cs_ptr(off)

    r = yield from _callw(mem, r, '000E:038E', 0, 0x50F2, False)
    r.ax = 1                                                       # 50F2
    r.push(r.ax)
    club_ptr()
    r = yield from _callw(mem, r, '000E:070B', 3, 0x510C, False)
    r.ax = 2                                                       # 510C
    r.push(r.ax)
    r.es, r.di = rec
    r.al = mem.u8(mem.addr(r.es, (r.di + 6) & M16))
    r.ah = 0
    r.dx = 0x13
    mul(r, r.dx)
    r.di = (r.ax + 0x69B6) & M16
    r.push(mem.DS)
    r.push(r.di)
    r = yield from _callw(mem, r, '000E:070B', 3, 0x5129, False)
    r.ax = 3                                                       # 5129
    r.push(r.ax)
    r.di = a & M16
    r.push(r.ss)
    r.push(r.di)
    r.push(ss16(mem, r, r.bp + 6))
    r = yield from _callw(mem, r, '1771:2E93', 1, 0x513B, True)
    r = yield from _callw(mem, r, '000E:070B', 3, 0x513E, False)
    r.ax = 3
    r.push(r.ax)
    if variant != 'retire-news-draw-dropped':
        r = yield from _callw(mem, r, '214B:06B1', 1, 0x5147, True)
    else:
        pop(mem, r)
        r.ax = 1
    choice = r.ax
    if choice == 1:                                                # 5147
        heading_text(4, 0x4F99, 0x5158)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x5158, False)
        heading_text(5, 0x4FAA, 0x5164)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x5164, False)
    elif choice == 2:                                              # 5166
        heading_text(4, 0x4FBE, 0x5177)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x5177, False)
        r.ax = 5
        r.push(r.ax)
        r.di = b & M16
        r.push(r.ss)
        r.push(r.di)
        cs_ptr(0x4FCB)
        if variant != 'retire-news-age-text-dropped':
            r = yield from _callw(mem, r, '23E4:062A', 2, 0x518B, True)
        else:
            pop(mem, r); pop(mem, r)
        r.di = a & M16
        r.push(r.ss)
        r.push(r.di)
        r.es, r.di = rec
        r.al = mem.u8(mem.addr(r.es, (r.di + 1) & M16))
        r.ah = 0
        r.dx = 0
        r.push(r.dx)
        r.push(r.ax)
        r = yield from _callw(mem, r, '214B:09DA', 2, 0x51A3, True)
        r = yield from _callw(mem, r, '23E4:06B7', 2, 0x51A8, True)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x51AB, False)
    elif choice == 3:                                              # 51AD
        heading_text(4, 0x4FDA, 0x51BE)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x51BE, False)
        heading_text(5, 0x4FEE, 0x51CA)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x51CA, False)
    for count_at, number, text, tail, rets in ((8, 6, 0x4FF7, 0x4FFD, (0x51E8, 0x51FE, 0x5203, 0x520D, 0x5210)),
                                               (0xA, 7, 0x5003, 0x5008, (0x522E, 0x5244, 0x5249, 0x5253, 0x5256))):
        r.es, r.di = rec                                           # 51CA / 5210
        if mem.u16(mem.addr(r.es, (r.di + count_at) & M16)) <= 1:
            continue
        r.ax = number
        r.push(r.ax)
        r.di = b & M16
        r.push(r.ss)
        r.push(r.di)
        cs_ptr(text)
        r = yield from _callw(mem, r, '23E4:062A', 2, rets[0], True)
        r.di = a & M16
        r.push(r.ss)
        r.push(r.di)
        r.es, r.di = rec
        r.ax = mem.u16(mem.addr(r.es, (r.di + count_at) & M16))
        r.dx = 0
        r.push(r.dx)
        r.push(r.ax)
        r = yield from _callw(mem, r, '214B:09DA', 2, rets[1], True)
        r = yield from _callw(mem, r, '23E4:06B7', 2, rets[2], True)
        cs_ptr(tail)
        r = yield from _callw(mem, r, '23E4:06B7', 2, rets[3], True)
        r = yield from _callw(mem, r, '000E:070B', 3, rets[4], False)
    r.ax = 4                                                       # 5256
    r.push(r.ax)
    r = yield from _callw(mem, r, '214B:06B1', 1, 0x525F, True)
    choice = r.ax
    quotes = {1: (0x500F, 0x5023, 0x5275), 2: (0x5024, 0x5036, 0x528D), 3: (0x503F, 0x5023, 0x52A5),
              4: (0x5050, 0x5023, 0x52BD)}
    if choice in quotes:                                           # 525F-52BA
        first, second, ret = quotes[choice]
        r.ax = 0xA
        r.push(r.ax)
        cs_ptr(first)
        cs_ptr(second)
        r = yield from _callw(mem, r, '000E:0868', 5, ret, False)
    r.ax = 3                                                       # 52BD
    r.push(r.ax)
    r = yield from _callw(mem, r, '214B:06B1', 1, 0x52C6, True)
    choice = r.ax
    columns = {1: (0x5062, 0x52E8), 2: (0x506D, 0x530C), 3: (0x5078, 0x5330)}
    if choice in columns:                                          # 52C6-532D
        text, ret = columns[choice]
        name_ptr()
        cs_ptr(text)
        cs_ptr(0x5023)
        r = yield from _callw(mem, r, '000E:062F', 6, ret, False)
    parent = ss16(mem, r, r.bp + 4)                                # 5330
    r.di = parent
    r.push(ss16(mem, r, parent + 4))
    r = yield from _callw(mem, r, '1771:10E7', 1, 0x533C, True)
    r.dx = r.ax
    r.es, r.di = rec
    r.al = mem.u8(mem.addr(r.es, (r.di + 3) & M16))
    r.ah = 0
    r.ax = (r.ax + 0xFF81) & M16
    flag = 1 if s16(r.ax) < s16(r.dx) else 0
    if variant == 'retire-news-flag-inverted':
        flag ^= 1
    r.al = flag
    r.di = parent
    r._put((parent - 0xC) & M16, bytes([r.al]))                    # 5354
    if flag:                                                       # 535E
        return _end(r)
    r.es, r.di = rec                                               # 5368
    caps = mem.u16(mem.addr(r.es, (r.di + 8) & M16))
    if caps == 0:
        name_ptr()
        cs_ptr(0x5089)
        cs_ptr(0x509A)
        r = yield from _callw(mem, r, '000E:075F', 6, 0x538F, False)
    elif caps < 8:                                                 # 5392
        name_ptr()
        cs_ptr(0x50A1)
        cs_ptr(0x50B1)
        r = yield from _callw(mem, r, '000E:075F', 6, 0x53B9, False)
    else:                                                          # 53BB
        r = yield from _callw(mem, r, '214B:06FA', 0, 0x53C0, True)
        if r.al:
            club_ptr()
            cs_ptr(0x50BB)
            name_ptr()
            r = yield from _callw(mem, r, '000E:075F', 6, 0x53EF, False)
        else:                                                      # 53F1
            cs_ptr(0x50C5)
            r.di = a & M16
            r.push(r.ss)
            r.push(r.di)
            name_ptr()
            r = yield from _callw(mem, r, '23E4:062A', 2, 0x5411, True)
            cs_ptr(0x50D0)
            r = yield from _callw(mem, r, '23E4:06B7', 2, 0x541B, True)
            cs_ptr(0x5023)
            r = yield from _callw(mem, r, '000E:075F', 6, 0x5423, False)
    return _end(r)


@PORTS.port('000E:56F3', ret='ret 6')
def replace_retiree(mem, variant):
    """56F3-57E2, a nested routine of 57E5 (the parent's BP is [bp + 4]; [bp + 6] announced; [bp + 8] the retiree's
    word): the parent's result byte [-1] := announced; the manager's retirement flag [A923] + m + 0x4D (m = [-7]) set;
    the retirement news 50D4 when announced; the two ranking-table inserts 1B2E (flags 1 and 0); a fresh record word
    from 4CF7 into the parent's [-9] and into the retiree's pool slot ([-0xD] set: DS:A927[[-3]]) or squad slot (the
    country's word [-3]); the replacement made by 54F0; the retiree's 20 bytes zeroed (214B:0018); and, when
    announced, the news choice 544D and 05F6 with three zero words."""
    r = Regs(mem)
    r.enter(0)                                                     # 56F3
    parent = ss16(mem, r, r.bp + 4)
    r.al = ss8(mem, r, r.bp + 6)                                   # 56F6-56FC
    r._put((parent - 1) & M16, bytes([r.al]))
    r.di = parent
    r.ax = ss16(mem, r, parent - 7)                                # 5700-5707
    _ds_far(mem, r, 0xA923)
    r.di = (r.di + r.ax) & M16
    if variant != 'retirement-flag-write-dropped':
        w8(mem, r, 0x4D, 1, '000E:570D')
    announced = ss8(mem, r, r.bp + 6)
    if announced and variant != 'retirement-announce-dropped':     # 5712
        r.push(ss16(mem, r, r.bp + 8))
        r.push(ss16(mem, r, r.bp + 4))
        r = yield from _callw(mem, r, '000E:50D4', 2, 0x5721, False)
    r.push(ss16(mem, r, r.bp + 8))                                 # 5721
    r.di = parent
    r.push(ss16(mem, r, parent - 7))
    r.al = 1
    r.push(r.ax)
    r = yield from _callw(mem, r, '1771:1B2E', 3, 0x5733, True)
    r.push(ss16(mem, r, r.bp + 8))                                 # 5733
    r.di = parent
    r.push(ss16(mem, r, parent - 7))
    r.al = 0
    r.push(r.ax)
    r = yield from _callw(mem, r, '1771:1B2E', 3, 0x5745, True)
    r = yield from _callw(mem, r, '1771:4CF7', 0, 0x574A, True)    # 5745
    r.di = parent
    r._put((parent - 9) & M16, (r.ax & M16).to_bytes(2, 'little'))  # 574A-574D
    r.di = parent
    if ss8(mem, r, parent - 0xD):                                  # 5754
        r.dx = ss16(mem, r, parent - 9)
        r.ax = ss16(mem, r, parent - 3)
        r.ax = (r.ax << 1) & M16
        _ds_far(mem, r, 0xA927)
        r.di = (r.di + r.ax) & M16
        mem.w16(mem.addr(r.es, r.di), r.dx, '000E:5771')
    else:                                                          # 5776
        r.bx = ss16(mem, r, parent - 9)
        r.ax = ss16(mem, r, parent - 3)
        r.ax = (r.ax << 1) & M16
        r.cx = r.ax
        r.ax = ss16(mem, r, parent + 4)
        r.dx = 0xBF
        mul(r, r.dx)
        _ds_far(mem, r, 0xA917)
        r.di = (r.di + r.ax) & M16
        r.di = (r.di + r.cx) & M16
        mem.w16(mem.addr(r.es, (r.di - 2) & M16), r.bx, '000E:579C')
    r.push(ss16(mem, r, r.bp + 8))                                 # 57A0
    r.push(ss16(mem, r, r.bp + 4))
    r = yield from _callw(mem, r, '000E:54F0', 2, 0x57A9, False)
    r.ax = ss16(mem, r, r.bp + 8)                                  # 57A9
    r.dx = 0x14
    mul(r, r.dx)
    _ds_far(mem, r, 0xA91B)
    r.di = (r.di + r.ax) & M16
    r.push(r.es)
    r.push(r.di)
    r.ax = 0x14
    r.push(r.ax)
    r.ax = 0
    r.push(r.ax)
    if variant != 'retiree-record-not-cleared':
        r = yield from _callw(mem, r, '214B:0018', 4, 0x57C5, True)
    else:
        for _ in range(4):
            pop(mem, r)
    if announced:                                                  # 57C5
        r.push(ss16(mem, r, r.bp + 4))
        r = yield from _callw(mem, r, '000E:544D', 1, 0x57D3, False)
        r.al = 0
        r.push(r.ax)
        r.al = 0
        r.push(r.ax)
        r.al = 0
        r.push(r.ax)
        r = yield from _callw(mem, r, '000E:05F6', 3, 0x57DF, False)
    return _end(r)


@PORTS.port('000E:57E5', ret='ret 2')
def managed_retirement_scan(mem, variant):
    """57E5-5952 (the country [bp + 4]): returns 0 in year 0 (game +0x38) or when the manager's flag game + m + 0x4D
    is set (m = country +0x2E - 0x80); else, unless game + m + 0x13 or 0791:DB38 is nonzero, the first of the
    squad's twenty words that 1771:7F40 retires is replaced at once by 56F3(word, 1); else the manager's 80 pool
    words (DS:A927) are walked cyclically from DS:6D18[m] - 1 + rand(0x50) and the first retiree is replaced by
    56F3(word, caps > 0); 1 after a replacement, else 0."""
    r = Regs(mem)
    r.enter(0x16)                                                  # 57E5
    r.ax = ss16(mem, r, r.bp + 4)
    r.dx = 0xBF
    mul(r, r.dx)
    _ds_far(mem, r, 0xA917)
    r.di = (r.di + r.ax) & M16
    save_ptr(r, -0x11)                                             # 57F9-57FC
    country = (r.es, r.di)
    _ds_far(mem, r, 0xA923)
    save_ptr(r, -0x15)                                             # 5803-5806
    game = (r.es, r.di)

    def result(value):
        r.local8(-1, value)

    def manager():
        """`mov al, es:[di + 0x2E]; xor ah, ah; sub ax, 0x80` of the country record: m."""
        r.es, r.di = country
        r.al = mem.u8(mem.addr(r.es, (r.di + 0x2E) & M16))
        r.ah = 0
        r.ax = (r.ax - 0x80) & M16
        return r.ax

    def game_byte(k):
        r.es, r.di = game
        r.di = (r.di + r.ax) & M16
        return mem.u8(mem.addr(r.es, (r.di + k) & M16))

    r.es, r.di = game
    year0 = mem.u16(mem.addr(r.es, (r.di + 0x38) & M16)) == 0     # 5809-580C
    blocked = year0
    if not year0:
        manager()
        blocked = game_byte(0x4D) != 0                             # 581F-5824
    if blocked:                                                    # 582B
        result(0)
        return _finish(mem, r)
    m = manager()                                                  # 5832
    r.local16(-7, m)
    result(1)
    r.local8(-0xD, 0)
    r.ax = ss16(mem, r, r.bp - 7)                                  # 5849
    skip_squad = game_byte(0x13) != 0
    if not skip_squad:
        r.push(ss16(mem, r, r.bp + 4))
        r = yield from _callw(mem, r, '0791:DB38', 1, 0x5860, True)  # 5858-585B
        skip_squad = r.al != 0                                     # 5860
    if not skip_squad:
        k = 1
        r.local16(-3, k)                                           # 5864
        while True:
            r.ax = (k << 1) & M16                                  # 586E
            r.es, r.di = ss16(mem, r, r.bp - 0xF), ss16(mem, r, r.bp - 0x11)
            r.di = (r.di + r.ax) & M16
            r.push(mem.u16(mem.addr(r.es, (r.di - 2) & M16)))
            r = yield from _callw(mem, r, '1771:7F40', 1, 0x5881, True)
            if r.al:                                               # 5883
                r.ax = (k << 1) & M16
                r.es, r.di = ss16(mem, r, r.bp - 0xF), ss16(mem, r, r.bp - 0x11)
                r.di = (r.di + r.ax) & M16
                r.push(mem.u16(mem.addr(r.es, (r.di - 2) & M16)))
                r.al = 1
                r.push(r.ax)
                r.push(r.bp)
                r = yield from _callw(mem, r, '000E:56F3', 3, 0x589A, False)
                return _finish(mem, r)
            if k == (0x13 if variant == 'scan-squad-ends-early' else 0x14):   # 589D
                break
            k += 1
            r.local16(-3, k)
    r.local8(-0xD, 1)                                              # 58A3
    r.ax = 0x50
    r.push(r.ax)
    r = yield from _callw(mem, r, '214B:06B1', 1, 0x58B0, True)
    r.dx = 0xFFFF if r.ax & 0x8000 else 0                          # 58B0 cdq
    r.cx, r.bx = r.ax, r.dx
    r.di = (ss16(mem, r, r.bp - 7) << 1) & M16
    r.ax = mem.ds16((r.di + 0x6D18) & M16)
    if variant != 'scan-pool-start-not-decremented':
        r.ax = (r.ax - 1) & M16
    r.dx = 0
    total = r.ax + r.cx
    r.ax = total & M16
    r.dx = (r.dx + r.bx + (total >> 16)) & M16                     # 58C3 adc
    limit = r.ax
    r.local16(-0xB, limit)                                         # 58C5
    r.ax = limit
    k = limit
    r.local16(-3, k)                                               # 58CB
    while True:
        r.ax = (k << 1) & M16                                      # 58CE
        _ds_far(mem, r, 0xA927)
        r.di = (r.di + r.ax) & M16
        word = mem.u16(mem.addr(r.es, r.di))
        r.push(word)
        r = yield from _callw(mem, r, '1771:7F40', 1, 0x58E1, True)
        if r.al:                                                   # 58E3
            r.ax = (k << 1) & M16
            _ds_far(mem, r, 0xA927)
            r.di = (r.di + r.ax) & M16
            r.push(mem.u16(mem.addr(r.es, r.di)))
            r.ax = (k << 1) & M16
            _ds_far(mem, r, 0xA927)
            r.di = (r.di + r.ax) & M16
            r.ax = mem.u16(mem.addr(r.es, r.di))
            r.dx = 0x14
            mul(r, r.dx)
            _ds_far(mem, r, 0xA91B)
            r.di = (r.di + r.ax) & M16
            r.al = 1 if mem.u16(mem.addr(r.es, (r.di + 8) & M16)) > 0 else 0
            r.push(r.ax)
            r.push(r.bp)
            r = yield from _callw(mem, r, '000E:56F3', 3, 0x591E, False)
            return _finish(mem, r)
        k = (k + 1) & M16                                          # 5920
        r.local16(-3, k)
        r.di = (ss16(mem, r, r.bp - 7) << 1) & M16
        r.ax = (mem.ds16((r.di + 0x6D18) & M16) + 0x4F) & M16
        if not r.ax >= k:                                          # 592F jae 5940
            r.di = (ss16(mem, r, r.bp - 7) << 1) & M16
            r.ax = mem.ds16((r.di + 0x6D18) & M16)
            k = r.ax
            r.local16(-3, k)
        r.ax = k                                                   # 5940
        if k == limit:
            break
    result(0)                                                      # 5948
    return _finish(mem, r)


def _finish(mem, r):
    """594C: AL := the result byte [bp - 1]; leave; ret 2."""
    r.al = ss8(mem, r, r.bp - 1)
    return _end(r)


@PORTS.port('000E:5AC5', ret='ret 2')
def finals_squad_page(mem, variant):
    """5AC5-5CD1, a nested routine of 5CF4 (the parent's BP is [bp + 4], its country [parent + 4]): the finals-squad
    news page. Game + [game + 1] + 0x41 := 1; the other finalist (the continent's, or game +0x36 when game +0x40 is set)
    [bp - 4]; the news background, the club heading, one of three lines, the host or a rival line with the other
    club's name, the championship heading 5978, the left column, one of two draws of the 0x14-character text, the
    manager's name (1771:0947) and the right column, then the key wait 05F6."""
    r = Regs(mem)
    r.enter(0x222)                                                 # 5AC5
    _ds_far(mem, r, 0xA923)
    save_ptr(r, -0x1D)                                             # 5ACC-5AD3
    game = (r.es, r.di)
    parent = ss16(mem, r, r.bp + 4)
    r.di = parent
    r.ax = ss16(mem, r, parent + 4)
    r.dx = 0xBF
    mul(r, r.dx)
    _ds_far(mem, r, 0xA917)
    r.di = (r.di + r.ax) & M16
    save_ptr(r, -0x21)                                             # 5AE8-5AEB
    country = (r.es, r.di)
    r.es, r.di = game                                              # 5AEE
    r.al = mem.u8(mem.addr(r.es, (r.di + 1) & M16))
    r.ah = 0
    r.es, r.di = game
    r.di = (r.di + r.ax) & M16
    if variant != 'finals-flag-write-dropped':
        w8(mem, r, 0x41, 1, '000E:5AFC')
    r.es, r.di = game                                              # 5B01
    if mem.u8(mem.addr(r.es, (r.di + 0x40) & M16)):
        r.ax = mem.u16(mem.addr(r.es, (r.di + 0x36) & M16))        # 5B0B-5B12
    else:                                                          # 5B17
        r.es, r.di = country
        r.al = mem.u8(mem.addr(r.es, (r.di + 0x2C) & M16))
        r.ah = 0
        r.ax = (r.ax << 1) & M16
        r.es, r.di = game
        r.di = (r.di + r.ax) & M16
        r.ax = mem.u16(mem.addr(r.es, (r.di + 0x2C) & M16))
    other = r.ax
    r.local16(-4, other)
    cs = mem.seg(0x000E)

    def cs_ptr(off):
        r.di = off
        r.push(cs)
        r.push(off)

    def club(word):
        r.ax = (word << 4) & M16
        _ds_far(mem, r, 0x9B68)
        r.di = (r.di + r.ax) & M16
        r.push(r.es)
        r.push(r.di)

    def heading(n, off, ret):
        r.ax = n
        r.push(r.ax)
        cs_ptr(off)

    r = yield from _callw(mem, r, '000E:038E', 0, 0x5B31, False)   # 5B2E
    r.ax = 1
    r.push(r.ax)
    r.di = parent
    r.ax = ss16(mem, r, parent + 4)
    club(r.ax)
    r = yield from _callw(mem, r, '000E:070B', 3, 0x5B4B, False)
    r.ax = 3
    r.push(r.ax)
    if variant != 'finals-heading-draw-dropped':
        r = yield from _callw(mem, r, '214B:06B1', 1, 0x5B54, True)
    else:
        pop(mem, r)
        r.ax = 1
    for choice, off, ret in ((1, 0x5A1D, 0x5B65), (2, 0x5A28, 0x5B78), (3, 0x5A35, 0x5B8B)):
        if r.ax == choice:                                         # 5B54-5B88
            heading(2, off, ret)
            r = yield from _callw(mem, r, '000E:070B', 3, ret, False)
            break
    r.ax = ss16(mem, r, r.bp - 4)                                  # 5B8B
    r.di = parent
    if r.ax == ss16(mem, r, parent + 4):
        heading(3, 0x5A46, 0x5BA3)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x5BA3, False)
        number = 4
        r.local16(-2, number)                                      # 5BA3
    else:                                                          # 5BAA
        r.ax = 3
        r.push(r.ax)
        r = yield from _callw(mem, r, '214B:06B1', 1, 0x5BB3, True)
        for choice, off, ret in ((1, 0x5A4B, 0x5BC4), (2, 0x5A55, 0x5BD7), (3, 0x5A60, 0x5BEA)):
            if r.ax == choice:
                heading(3, off, ret)
                r = yield from _callw(mem, r, '000E:070B', 3, ret, False)
                break
        r.ax = 4                                                   # 5BEA
        r.push(r.ax)
        r.di = (r.bp - 0x121) & M16
        r.push(r.ss)
        r.push(r.di)
        r.ax = ss16(mem, r, r.bp - 4)
        club(r.ax)
        r = yield from _callw(mem, r, '23E4:062A', 2, 0x5C08, True)
        cs_ptr(0x5A6A)
        r = yield from _callw(mem, r, '23E4:06B7', 2, 0x5C12, True)
        r = yield from _callw(mem, r, '000E:070B', 3, 0x5C15, False)
        number = 5
        r.local16(-2, number)                                      # 5C15
    r.push(ss16(mem, r, r.bp - 2))                                 # 5C1A
    cs_ptr(0x5A6F)
    r = yield from _callw(mem, r, '000E:070B', 3, 0x5C25, False)
    r.ax = (ss16(mem, r, r.bp - 2) + 1) & M16                      # 5C25
    r.push(r.ax)
    r.di = parent
    r.push(ss16(mem, r, parent + 4))
    r = yield from _callw(mem, r, '000E:5978', 2, 0x5C34, False)
    cs_ptr(0x5A7D)                                                 # 5C34
    r.ax = ss16(mem, r, r.bp - 4)
    club(r.ax)
    cs_ptr(0x5A87)
    r = yield from _callw(mem, r, '000E:062F', 6, 0x5C50, False)
    r.ax = 2                                                       # 5C50
    r.push(r.ax)
    r = yield from _callw(mem, r, '214B:06B1', 1, 0x5C59, True)
    for choice, off, ret in ((1, 0x5A97, 0x5C71), (2, 0x5AA9, 0x5C8B)):
        if r.ax == choice:                                         # 5C59-5C86
            cs_ptr(off)
            r.di = (r.bp - 0x19) & M16
            r.push(r.ss)
            r.push(r.di)
            r.ax = 0x14
            r.push(r.ax)
            r = yield from _callw(mem, r, '23E4:0644', 5, ret, True)
            break
    r.di = (r.bp - 0x221) & M16                                    # 5C8B
    r.push(r.ss)
    r.push(r.di)
    cs_ptr(0x5AB8)
    r = yield from _callw(mem, r, '23E4:062A', 2, 0x5C9B, True)
    r.di = (r.bp - 0x121) & M16                                    # 5C9B
    r.push(r.ss)
    r.push(r.di)
    r.es, r.di = country
    r.al = mem.u8(mem.addr(r.es, (r.di + 0x2E) & M16))
    r.ah = 0
    r.push(r.ax)
    r = yield from _callw(mem, r, '1771:0947', 1, 0x5CB0, True)
    r = yield from _callw(mem, r, '23E4:06B7', 2, 0x5CB5, True)
    r.di = (r.bp - 0x19) & M16                                     # 5CB5
    r.push(r.ss)
    r.push(r.di)
    cs_ptr(0x5ABD)
    r = yield from _callw(mem, r, '000E:075F', 6, 0x5CC2, False)
    r.al = 0                                                       # 5CC2
    r.push(r.ax)
    r.al = 0
    r.push(r.ax)
    r.al = 0
    r.push(r.ax)
    r = yield from _callw(mem, r, '000E:05F6', 3, 0x5CCE, False)
    return _end(r)


@PORTS.port('000E:5CF4', ret='ret 2')
def finals_squad_news(mem, variant):
    """5CF4-5DA4 (the country [bp + 4]): borrows the manager byte game + 1 (the country's +0x2E - 0x80) while the
    finals flags game + m + 0x13 and game + m + 0x41 are clear and 1771:55FC finds the next managed fixture whose
    kind (the fixtures table DS:A92B + 8 * DS:9B43, byte -6) is in the set CS:5CD4 (kinds 3 and 7): the finals-squad
    page 5AC5 and 1 (the manager stays on the menu); the borrowed byte is restored; 0 otherwise."""
    r = Regs(mem)
    r.enter(0xC)                                                   # 5CF4
    r.ax = ss16(mem, r, r.bp + 4)
    r.dx = 0xBF
    mul(r, r.dx)
    _ds_far(mem, r, 0xA917)
    r.di = (r.di + r.ax) & M16
    save_ptr(r, -7)                                                # 5D08-5D0B
    country = (r.es, r.di)
    _ds_far(mem, r, 0xA923)
    save_ptr(r, -0xB)                                              # 5D12-5D15
    game = (r.es, r.di)
    r.es, r.di = game
    r.al = mem.u8(mem.addr(r.es, (r.di + 1) & M16))                # 5D18-5D21
    r.ah = 0
    r.local16(-3, r.ax)
    saved = r.al
    r.es, r.di = country
    r.al = mem.u8(mem.addr(r.es, (r.di + 0x2E) & M16))             # 5D24-5D2D
    r.ah = 0
    r.ax = (r.ax - 0x80) & M16
    r.es, r.di = game
    w8(mem, r, 1, r.al, '000E:5D33')
    result = 0
    r.local8(-1, result)                                           # 5D37

    def game_flag(k):
        r.es, r.di = game
        r.al = mem.u8(mem.addr(r.es, (r.di + 1) & M16))
        r.ah = 0
        r.es, r.di = game
        r.di = (r.di + r.ax) & M16
        return mem.u8(mem.addr(r.es, (r.di + k) & M16))

    if not game_flag(0x13) and not game_flag(0x41):                # 5D3B-5D63
        r = yield from _callw(mem, r, '1771:55FC', 0, 0x5D6A, True)
        if r.al:                                                   # 5D6A
            r.ax = mem.ds16(0x9B43)
            r.ax = (r.ax << 3) & M16
            _ds_far(mem, r, 0xA92B)
            r.di = (r.di + r.ax) & M16
            r.al = mem.u8(mem.addr(r.es, (r.di - 6) & M16))
            r.push(r.ax)
            r.di = 0x5CD4
            r.push(mem.seg(0x000E))
            r.push(r.di)
            r = yield from _callw(mem, r, '23E4:08DF', 3, 0x5D8A, True)
            shows = member(mem)
            if variant == 'finals-window-test-inverted':
                shows = not shows
            if shows:                                              # 5D8A je 5D94 not taken
                r.push(r.bp)
                r = yield from _callw(mem, r, '000E:5AC5', 1, 0x5D90, False)
                result = 1
                r.local8(-1, result)
    r.al = ss8(mem, r, r.bp - 3)                                   # 5D94
    r.es, r.di = game
    if variant != 'finals-manager-restore-dropped':
        w8(mem, r, 1, r.al, '000E:5D9A')
    r.al = result                                                  # 5D9E
    return _end(r)


ACTION_RETURN_SLOT = 0x3EEC        # the word the entry's caller left: ACTION_SP - 2 (route.py ACTION_SP)
ACTION_END = 0x77CB                # where every path of the branch ends


@PORTS.port('000E:772A', ret='ret')
def play_action(mem, variant):
    """772A-77CB, main_menu_loop 000E:7439's Enter branch of menu item 6 (the Play action), entered mid-routine: BP is
    7439's, [bp - 6] the game record pointer 7440-7447 load, and the branch's own SP is the caller's plus two (the
    branch pushes no return word: the word at the entry SP is the sealed driver's, so the calls below push where the
    original's do). One press: 7072 (nonzero: the manager moves on, 7731-7751); else, when the manager's flag game +
    m + 0x47 is clear, 57E5 (nonzero ends the press, 7788) and 5CF4 (nonzero ends it, 77AC); then at the last manager
    70B9 play_round (77BF), else m + 1 (77C4). The decisions are the sites ACTION_SITES names (route.py), seen where the
    original's hooks see them: 7788 and 77AC as the calls return, 77BF and 77C4 fired by the port. The word at the entry SP is put back to ACTION_END (the
    original leaves its last call's return word there, below SP)."""
    r = Regs(mem)
    r.sp = r.sp + 2                                                # no call is pushed (see above)

    def game():
        farg(mem, r, -6)                                           # `les di, ptr [bp - 6]`
        return r.es, r.di

    def manager_country():
        """7753-7784 / 778C-77A8: AL := the manager's country byte DS:A91F[3 * (m + 0x80)]; pushed."""
        game()
        r.al = rb(mem, r, 1)
        r.ah = 0
        r.ax = (r.ax + 0x80) & M16
        r.dx = 3
        mul(r, r.dx)
        _ds_far(mem, r, 0xA91F)
        r.di = (r.di + r.ax) & M16
        r.al = mem.u8(mem.addr(r.es, r.di))
        r.ah = 0
        r.push(r.ax)

    def decide(site):
        r.store(stack=True)
        mem.site(site)

    r = yield from _callw(mem, r, '000E:7072', 0, 0x772F, False)   # 772A
    if r.al:                                                       # 772D
        game()                                                     # 7731-7743
        count_less = rb(mem, r, 1)
        game()
        if count_less < rb(mem, r, 0):                             # 773B jae 7749 not taken
            w8(mem, r, 1, (count_less + 1) & 0xFF, '000E:7743')
        else:
            game()
            w8(mem, r, 1, 1, '000E:774C')
        return _action_end(mem, r)
    game()                                                         # 7753
    r.al = rb(mem, r, 1)
    r.ah = 0
    game()
    r.di = (r.di + r.ax) & M16
    if rb(mem, r, 0x47) == 0:                                      # 7761
        steps = (('000E:57E5', 0x7788), ('000E:5CF4', 0x77AC))
        if variant == 'action-finals-before-retirements':
            steps = steps[::-1]
        for target, ret in steps:
            manager_country()
            r = yield from _callw(mem, r, target, 1, ret, False)   # the site 7788 / 77AC fires as the call returns
            if r.al:
                return _action_end(mem, r)
    game()                                                         # 77B0
    r.al = rb(mem, r, 1)
    game()
    if r.al == rb(mem, r, 0):                                      # 77BA jne 77C4 not taken
        decide('000E:77BF')
        r = yield from _callw(mem, r, '000E:70B9', 0, 0x77C2, False)
    else:
        decide('000E:77C4')
        if variant != 'action-next-manager-dropped':
            game()
            w8(mem, r, 1, (rb(mem, r, 1) + 1) & 0xFF, '000E:77C7')
    return _action_end(mem, r)


def _action_end(mem, r):
    """77CB: the branch ends; the return word the frame pops is put back."""
    mem.w16(mem.ss_lin(ACTION_RETURN_SLOT), ACTION_END, '000E:77CB')
    r.store()
