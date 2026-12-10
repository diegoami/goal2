"""The route harness (T119a, #427): one call of the original's route_fixture 000E:6CA7 on a kit Machine, every write
recorded, its managed match played by Match(tail=False).

    r = Route(image)                  # the default key policy, DEFAULT_KEYS
    record = r.call()                 # one call of 6CA7: it returns after a fixture with a managed side
    r.replay(r.origin) == r.m.read(0, MEM_SIZE)    # the record holds every write the call made

The call [derived: match.py ENTRY_SP/ENTRY_BP, E011-r0001; code/seg_000E_09.asm 6CA7-6CAA, 6F16-6F18 and
seg_000E_05 70B9-70D1]: Match calls 0791:F1F6 with SS = load + 0x3052, SP 0x3EC0 and BP 0x3EDE, route_fixture's BP
then. So the harness near-calls 6CA7 as play_round 000E:70B9 does at 70D1: SS = load + 0x3052, its return word
000E:70D4 at SP 0x3EE0 and BP 0x3EEA (70B9's own: `push bp; mov bp, sp; sub sp, 8` leaves SP = BP - 8 = 0x3EE2 at
the call). 6CA7's `push bp; mov bp, sp` makes BP 0x3EDE, `sub sp, 0x16` and the two pushes of the fixture's far
pointer at 6F16-6F17 leave SP 0x3EC4 at 000E:6F18, its `call far 0791:F1F6`.

At 6F18 the harness stops, snapshots the CPU and plays the match with Match(Image of this memory, the fixture at the
cursor, tail=False) on a machine of Match's own. Match's writes before play (the fixture, the managed side, the delay
calibration) must find their bytes there already (tail=False keeps the fixture's +1, a competitive fixture's round,
and +3 as route_fixture left them: T119c), and its far call's stack must be the one the `call far` would
push (its return address 000E:6F1D, then the fixture pointer already pushed): the harness compares the whole memory
and raises on any other byte. After the match the bytes it changed are written back (kit writes, in the record), the
CPU is the snapshot's at 000E:6F1D with SP + 4 (F1F6's `retf 4`; Match's machine must end there, with BP and SS
unchanged), and route_fixture runs on as guest code: B71C/B6CC, the news 4E0E, the update B7FA, the cursor and
1771:8757, to its return.

The record (Route.record), in order: every write on this machine (("w", pc, linear, size, value) for the guest's,
pc linear; ("k", why, linear, bytes) for the harness's own), every step of the RNG words DS:7B62 (F004) and DS:8336
(0791:94C9's, F006) as ("rng", word, old, new, pc, where) right after the write that makes it (where "route", or
"match" for Match's machine: the match's draws in order), every visit to a key site as ("key", site, kind, key,
source), the stop at 6F18 ("stop", regs), the match ("match", summary) and the resume ("resume", sp). The match's
own 70 million or so writes (one E006 friendly, measured) are on Match's machine; this machine gets their net
effect, the write-back, and the record holds it as ("k", "match", ...) runs.

Keys [designed: owner, 2026-11-03, goal2 4368fac and #509]: the harness answers each read (214B:08DD, at its entry)
and poll (214B:0723) from a key policy, by the call's return address, as Match does (match.py _on_readkey,
_on_keypressed); a site the policy does not name raises GuestError. The default is "a key at the first poll": a
poll of a wait finds a key, which stays waiting (every later poll finds it) until a read takes it; a read with no key
waiting takes the policy's key. So 04F5's tune makes no draw and 0572's crowd animation 045D runs once. A pushed-back
key (DS:79AE) is read by the guest itself, as in Match. No other hook: the machine has no foreign hook, and a
Prover can be installed on it (port/prove.py). A proof with ports runs only with Route(..., record_writes=False):
the write listener reads the pc at the ports' stack writes, which they make as 214B:0000 (port/runtime.py), and the
Prover refuses the first such push; without the listener the Prover compares every byte itself (T119c, #647).

T124t's managed eleven [designed: owner, 2026-11-04, goal2 #509]: Route uses RouteMatch (route_team.py), which
chooses a legal eleven before the match, pressing the original SELECT TEAM screen's keys. The original DEA6 swaps
and sorts the squad, and EA09 validates it. Choices keep the greatest number of existing starters, then take the
first squad-slot tuple; the record's ("team", {fixture, choices, keys}) entry preserves every choice and every
match key (site, byte, menu context). Normal Match callers retain their own team decisions. No status, energy,
position or squad word is assigned by this policy.

play_round (T124a, #427): Route(image, entry="play_round") calls play_round 000E:70B9 instead, as main_menu_loop
000E:7439 does at 77BF [confirmed: code/seg_000E_09.asm 77BF-77C2, 70B9-715D, seg_0000_01.asm 00C6; the BP chain of
the published E011-r0001 state (E011-r0001-halftime.sav): SS:3EDE = 3EEA (route_fixture's saved BP), SS:3EE0 = 70D4,
SS:3EEA = 3FF6 (7439's BP), SS:3EEC = 77C2]: its return word 77C2 at SP 0x3EEC and BP 0x3FF6, 7439's. 70B9's
`push bp; mov bp, sp; sub sp, 8` then makes BP 0x3EEA and SP 0x3EE2 at 70D1, so route_fixture runs in the frame the
route_fixture mode gives it, and the stop at 6F18 is the same. One call is one play_round: [A923]+1 := 1, one
route_fixture, and when the cursor +0x26 has reached the count +0x28 (70DE), the round's end: stage_end 1771:8208
(70E6), shareware_limit_reached 7072 (always 0 in this build, F025), run_stage 1771:76B1 (70F4), and, when the stage
byte +0x3C is in the set CS:7099 = {2, 3, 5, 7}, announce_stage_to_manager 000E:60CB for each manager whose +0x47 byte
is clear; it returns to 77C2 with SP 0x3EEE. The record gets ("round_end", {...}) at 70E6, the game record's cursor,
count, stage and rounds bytes there, and ("return", "000E:77C2"). Route.round() makes play_round calls until one
reaches the round's end (the last managed fixture of the stage's round, then the silent rest), so it stops there.
The stage pages' key reads and polls are answered by the same policy, at sites READS and POLLS name already:
60CB's page waits in the news pages' 05F6 (its call at 000E:6622), which polls at 0515 and 05EC and reads at 0624
[confirmed: code/seg_000E_08.asm 6622, seg_000E_01.asm 05F6-0624]; nothing under stage_end 1771:8208 (80DA's subtree
included) or run_stage 76B1 calls 214B:08DD or 0723 (the closure of calls.tsv's direct calls), and under 60CB only
05F6 does, so a round's end adds no site.

play_action (T130, #705): Route(image, entry="play_action") runs the manager menu's Play action by main_menu_loop
000E:7439's own code: the Enter branch of item 6, from 000E:772A to 000E:77CB, where every path of it ends. It is
neither 57E5 nor 77BF [confirmed: code/seg_000E_09.asm 7722-77CB; routines.tsv 000E:57E5 managed_retirement_scan (F017),
000E:5CF4 finals_squad_news (F031), 000E:7072 shareware_limit_reached (F025), 000E:70B9 play_round (F004)]: 77BF is the
last step, and 57E5 is called at 7785 only by this branch, with 5CF4 behind it. The branch, in its order: 7722 `cmp ax,
6; je 772A`; 772A `call 7072` (always 0 here, F025: a non-zero answer only moves the manager, 7731-7751); at 7753, when
the byte [A923]+0x47+m is clear (m = [A923]+1): `call 57E5(country)`, and a non-zero answer ends the press (7788); then
`call 5CF4(country)`, likewise (77AC); at 77B0, when m equals the count [A923]+0, `call 70B9` (77BF), else m + 1 (77C4).
So one press does one of: replace a retiree (57E5 returns 1 after 56F3: the press ends, no play_round), show the finals
squad news (5CF4 returns 1: no play_round), move to the next manager, or play_round; the original's own order is the
branch's, and a second press follows a first when the first ends early (the retirement flag +0x4D+m, which 56F3 sets
at 570D, makes the next 57E5 return 0 at 5824). The harness makes one press per call() and decides nothing: its
round() repeats presses, as it repeats play_round calls, until one reaches the round's end.

The frame is 7439's [confirmed: the E006-r0001 state, e0afff67..., at the manager menu: SS:3FF0 = word DS:A923,
SS:3FF2 = word DS:A925, the far pointer 7440-7447 keep in [bp-6]; SS:3FF4 = 1, the loop local; SS:3FF6 = the caller's
BP 0x3FFE]. The harness stands in it: SS = load + 0x3052, BP 0x3FF6 (7439's `push bp; mov bp, sp`), SP 0x3EEE (BP -
0x108, 7439's `sub sp, 0x108`), CS:IP 000E:772A, no call pushed, and the one write it owes, [bp-6]'s two words from
DS:A923 (a ("k", ...) entry of the record). 7072's call and the call of 70B9 at 77BF then push their return words at
SP 0x3EEC, the slot play_round's own entry gives its return word, so 70B9 runs in the frame play_round's gives it
(SP 0x3EE2, BP 0x3EEA, SS:3EEA = 3FF6, SS:3EEC = 77C2 at 70D1) and the stop at 6F18 is the same. The call returns at
000E:77CB with SP 0x3EEE and BP 0x3FF6 (checked), and the record gets ("return", "000E:77CB"); the decisions are in
it too, as ("action", name[, AL]) at 7788 ("retirements", AL), 77AC ("finals_news", AL), 77BF ("play_round") and 77C4
("next_manager"). DS:00B0, the menu item 7439 compares, is read nowhere else (datarefs.tsv) and is left alone. The
key sites of the pre-step add none [derived: the closure of calls.tsv's direct calls from 57E5 (119 routines) and from
5CF4 (97) reaches 214B:08DD and 0723 only through 000E:04F5, 0572 and 05F6, whose sites READS and POLLS name]. The sealed API has play_action() (T140e): the branch and those nine routines are ports
(port/preplay.py), proved against this entry (tests/test_play_action_sealed.py)."""
from .image import Image, FIXTURES_PTR, FIXTURE_SIZE, GAME_PTR
from .route_team import RouteMatch
from .news import capture_news_page,news_pages as decode_news_pages
from .machine import Machine, GuestError, MEM_SIZE
from .match import (Match, Fixture, SS_PARAGRAPH, ENTRY_SP, ENTRY_BP, RUN_MATCH_RETURN, DELAY_COUNT,
                    DELAY_COUNT_VALUE, KEYPRESSED, READKEY, PUSHED_BACK, KEY, SEED, SCREEN_PTR, TABLE_READS, TABLE_KEY)

ROUTE_FIXTURE = "000E:6CA7"     # route_fixture (static/goal-exe/annotations/routines.tsv; F010, F030, F039)
CALLER, RETURN_TO = "000E:70D1", "000E:70D4"   # play_round 000E:70B9's call of 6CA7 and its return
CALL_SP = 0x3EE0                # the return word's slot: 70B9's SP at 70D1, its BP - 0xA (see the docstring)
CALLER_BP = 0x3EEA              # 70B9's BP: 6CA7 pushes it, and 6C21 and 6970 read their own frames, not it
MATCH_AT = "000E:6F18"          # route_fixture's `call far 0791:F1F6` (seg_000E_09.asm 6F18)
MATCH_SP = 0x3EC4               # SP at 6F18: BP 0x3EDE - 0x16 - 4
SPEAKER_SEED = 0x8336           # 0791:94C9's seed (F006; routines.tsv 0791:F3F2 sets it from the BIOS tick)
SEEDS = {"7B62": SEED, "8336": SPEAKER_SEED}
PLAY_ROUND = "000E:70B9"        # play_round (routines.tsv; F004)
ROUND_CALLER, ROUND_RETURN = "000E:77BF", "000E:77C2"   # main_menu_loop 7439's call of 70B9 and its return
ROUND_SP = 0x3EEC               # the return word's slot: 7439's SP at 77BF (BP 0x3FF6 - 0x108 - 2)
MENU_BP = 0x3FF6                # 7439's BP (the E011-r0001 state's SS:3EEA), which 70B9 pushes
ROUND_END = "000E:70E6"         # play_round's `call far 1771:8208`, reached when the cursor +0x26 is the count +0x28
ACTION_AT = "000E:772A"         # main_menu_loop 7439's item 6 Enter branch: 7722 `cmp ax, 6; je 772A` (T130, #705)
ACTION_END = "000E:77CB"        # where every path of that branch ends: `jmp 0x781b`, the menu loop's next turn (744A)
ACTION_SP = 0x3EEE              # 7439's SP in the branch: BP 0x3FF6 - 0x108 (7439's `sub sp, 0x108`); no call is pushed
ACTION_LOCAL = MENU_BP - 6      # 7439's [bp-6]: the far pointer to the game record that 7440-7447 load from DS:A923
ENTRIES = ("route_fixture", "play_round", "play_action")
# The decisions of the branch, in its own order: the site of each `or al, al` after a call (or the call itself) and the
# name the record gives it [confirmed: code/seg_000E_09.asm 7785-778A, 77A9-77AE, 77BD-77C7]
ACTION_SITES = {"000E:7788": "retirements", "000E:77AC": "finals_news", "000E:77BF": "play_round",
                "000E:77C4": "next_manager"}
MENU_SITE = "214B:157C"         # 214B:1560 reads at 1578 (push cs; call 08DD): its caller names the screen
ENTER, KEY_N = 0x0D, 0x4E

# The key sites route_fixture's own code reaches (the return address of the call of 214B:08DD or 0723), from the
# listing [confirmed: code/seg_000E_01.asm 0510-0515, 05E7-05EC, 0624-0629; seg_000E_08.asm 6A84, 6B84-6B92,
# 6BF2-6BF7; seg_000E_09.asm 6C4A; seg_0791_23.asm E869 with seg_214B 1578; goal2 goal2/core/screens.py SITES].
READS = {
    "000E:0629": "000E:05F6, the news pages' key wait (its read at 0624)",
    "000E:6C4F": "000E:6C21, the gate: the round's results under DS:14A6 when a fixture was simulated before",
    "000E:6A89": "000E:6970 simulate_fixture: a declined fixture's result",
    "000E:6B92": "000E:6970 simulate_fixture: the key its poll at 6B84 found (0xAE, 0xAF the speed, space a pause)",
    MENU_SITE + "<0791:E86E": "0791:E80D ask_watch_match, through 214B:1560 (called at E869): Y, N, Esc or Enter",
    # 6970's score page for a fixture whose first byte is 0xFE calls show_updated_group_tables 0791:E929 (6A93),
    # whose table screen reads a key: Match's TABLE_READS and TABLE_KEY, where Match answers Enter [confirmed:
    # match.py TABLE_READS, TABLE_KEY; E040-r0009, T119b #646; T119c #647]
    **{MENU_SITE + "<" + s: f"0791:E929's table screen through 214B:1560 (called from {s}): one pass" for s in TABLE_READS},
    TABLE_KEY: "0791:E929's finals' table 1771:9509, 'hit any key' (its 214B:08DD at 9562)",
}
POLLS = {
    "000E:0515": "000E:04F5, the tune: a waiting key ends it before the next note",
    "000E:05EC": "000E:0572, the crowd animation 045D until a key",
    "000E:6B89": "000E:6970 simulate_fixture: a key while the round is shown (its read at 6B8D)",
    "000E:6BF7": "000E:6970 simulate_fixture: its delay loop (a waiting key skips the 50 ms waits)",
}
# [designed: owner, 2026-11-03] a key at the first poll, Enter; the watch prompt is declined (N: E80D marks the
# fixture 0xFE and it is simulated); the table screens are looked at once, Enter, as Match answers them (T119c).
DEFAULT_KEYS = {**{s: ENTER for s in READS}, **{s: ENTER for s in POLLS}, MENU_SITE + "<0791:E86E": KEY_N}


class Keys:
    """The key policy: {site: key, None (a poll: no key) or callable(route, site) -> either}, and the one key that
    waits (a poll found it, no read has taken it yet)."""

    def __init__(self, policy):
        self.policy = dict(policy)
        self.waiting = None

    def _answer(self, route, site):
        if site not in self.policy:
            raise GuestError(f"the key site {site} has no answer in the key policy"
                             + ("" if route is None else "\n" + route.screen_text()))
        ans = self.policy[site]
        return ans(route, site) if callable(ans) else ans

    def poll(self, site, route=None):
        """214B:0723 from `site`: (key waiting?, source)."""
        if self.waiting is not None:
            return True, "waiting"
        key = self._answer(route, site)
        if key is None:
            return False, "policy"
        self.waiting = key
        return True, "policy"

    def read(self, site, route=None):
        """214B:08DD from `site`: (key, source)."""
        if self.waiting is not None:
            key, self.waiting = self.waiting, None
            return key, "waiting"
        key = self._answer(route, site)
        if key is None:
            raise GuestError(f"the key read at {site}: the key policy gives no key")
        return key, "policy"


class Route:
    def __init__(self, image, keys=None, timeout_s=600, record_writes=True, entry="route_fixture", match_entry=False, capture_news=True):
        """match_entry: stop at the real F1F6 entry with its already-pushed far-call
        frame (T121); required when proving a translated route_fixture. Both the
        original and port then stop at that same site. The default keeps 6F18.
        entry: "route_fixture" (one call of 6CA7, as play_round's 70D1 makes it) or "play_round" (one call of 70B9,
        as main_menu_loop's 77BF makes it: the round's end included). record_writes: False drops only the all-memory
        write listener (the record's ("w", pc, ...) entries), so that a Prover can run on the machine: the listener
        reads the pc at stack writes, which ports make as 214B:0000 (port/runtime.py), and the Prover refuses that;
        it then checks every byte itself. The seed watches, the key sites and the 6F18 stop stay; replay() refuses
        such a run (T119c, #647)."""
        problems = image.build_problems()
        if problems:
            raise ValueError("the image does not hold the registered GOAL.EXE: " + "; ".join(problems))
        self.header, self.tail = image.header, bytes(image.memory[MEM_SIZE:])
        self.tables = getattr(image, "tables", None)
        self.origin = bytes(image.memory[:MEM_SIZE])
        self.m = Machine(image.memory, image.load)
        self.keys = Keys(DEFAULT_KEYS if keys is None else keys)
        if entry not in ENTRIES:
            raise ValueError(f"entry {entry!r}: one of {', '.join(ENTRIES)}")
        self.entry = entry
        self.match_entry = bool(match_entry)
        self.timeout_s = timeout_s
        self.record_writes = bool(record_writes)
        self.record = []
        self.capture_news = bool(capture_news)
        self.news_history = []
        self.inputs = []
        self.matches = []
        self._hooks()

    # -- the record ------------------------------------------------------------------------------------------
    def _write(self, why, linear, data):
        """The harness's own write: in the record, then made (Machine.write)."""
        data = bytes(data)
        self.record.append(("k", why, linear, data))
        self.m.write(linear, data)

    def _hooks(self):
        m, rec = self.m, self.record
        if self.record_writes:
            m.on_write(0, MEM_SIZE - 1, lambda a, size, value: rec.append(("w", m.pc(), a, size, value)))
        for name, off in SEEDS.items():
            self._watch_seed(m, name, off, "route")
        m.at(KEYPRESSED, self._on_poll)
        m.at(READKEY, self._on_read)
        if self.capture_news:
            m.at("000E:05F6", self._on_news_page)
        # [derived: T121] A translated 6CA7 calls F1F6 directly via guest.Call;
        # hook its entry in both proof runs so they visit the same real site.
        if self.match_entry:
            # The whole handoff is the answer of this real guest site. A Prover
            # can replay its writes/registers on the original's F1F6 visit.
            m.at("0791:F1F6", lambda replay: None if replay else self._match())
        else:
            m.at(MATCH_AT, lambda replay: replay or m.stop("match"))
        if self.entry in ("play_round", "play_action"):
            m.at(ROUND_END, self._on_round_end)
        if self.entry == "play_action":
            for site, name in ACTION_SITES.items():
                m.at(site, lambda replay, name=name: self._on_action(replay, name))

    def _on_news_page(self, replay):
        """Actual05F6entry: back buffer is complete, front copy/celebration not begun.

        Prover muted replay validates these reads without re-running the handler;
        a resume at the same hook is not a second actual page. Identical content
        on two real entries remains two snapshots. No key-policy method is called.
        """
        m=self.m
        if not self.capture_news or replay or m.muted:
            return
        ret=m.stack_word(0)
        country=side=manager=None
        if ret==0x4F72:
            bp=m.reg("bp")
            country=m.frame_word(bp,8)
            side=m.read(m.reg("ss")*16+((bp-1)&0xFFFF),1)[0]
            manager=m.read(m.far(0xA917)+191*country+0x2E,1)[0]
        snapshot=capture_news_page(m,return_address=f"000E:{ret:04X}",country=country,side=side,manager=manager,
                                   flags_words=tuple(m.stack_word(2+2*i) for i in range(3)),
                                   waiting_key=self.keys.waiting,pushed_back=bool(m.rd(PUSHED_BACK,1)),key_code=m.rd(KEY,1),
                                   seed_words=tuple(m.rd(off,2) for off in SEEDS.values()))
        self.news_history.append(snapshot)

    @property
    def news_pages(self):
        """Ordered exact text pages from retained actual-entry snapshots."""
        return tuple(page for snapshot in self.news_history for page in decode_news_pages(snapshot))

    def _on_round_end(self, replay):
        """At 70E6: the round's end, the game record as stage_end finds it."""
        if replay:
            return
        m = self.m
        game = m.far(GAME_PTR)
        self.record.append(("round_end", {"cursor": m.word_at(game + 0x26), "count": m.word_at(game + 0x28),
                                          "stage": m.read(game + 0x3C, 1)[0], "rounds": m.read(game + 0x3D, 1)[0]}))

    def _on_action(self, replay, name):
        """At one of ACTION_SITES: the branch's decision, in the record (what the original's own code did)."""
        if replay:
            return
        m = self.m
        if name in ("retirements", "finals_news"):
            self.record.append(("action", name, m.reg("ax") & 0xFF))     # the callee's AL: 1 ends the press
        else:
            self.record.append(("action", name))

    def _watch_seed(self, m, name, off, where):
        def step(old, new):
            self.record.append(("rng", name, int.from_bytes(old, "little"), int.from_bytes(new, "little"), m.pc(),
                                where))
        m.watch(m.DS * 16 + off, 2, step)

    def _site(self):
        """The key site: the return address of the call of 214B:08DD or 0723, at its entry; for 214B:1560's read,
        with 1560's caller (its far return at [bp+2], BP still 1560's at 08DD's entry)."""
        m = self.m
        site = m.where(m.stack_word(2), m.stack_word(0))
        if site == MENU_SITE:
            bp = m.reg("bp")
            site += "<" + m.where(m.frame_word(bp, 4), m.frame_word(bp, 2))
        return site

    def _on_poll(self, replay):
        m = self.m
        site = self._site()
        has, source = self.keys.poll(site, self)
        self.record.append(("key", site, "poll", self.keys.waiting if has else None, source))
        m.set_reg("ax", (m.reg("ax") & 0xFF00) | int(has))    # 0723's AL (seg_214B_01.asm 0745-074E), retf
        m.return_from(True, 0)

    def _on_read(self, replay):
        m = self.m
        site = self._site()
        if m.rd(PUSHED_BACK, 1):        # 08E3: a pushed-back key is read by the guest without waiting
            self.record.append(("key", site, "read", m.rd(KEY, 1), "pushed-back"))
            return
        key, source = self.keys.read(site, self)
        self.record.append(("key", site, "read", key, source))
        self._write("08DD's key (0947 DS:A976, 097C DS:A977)", m.DS * 16 + KEY, bytes([key, key]))
        m.set_reg("ax", (m.reg("ax") & 0xFF00) | key)          # 0979: AL, then retf (0982)
        m.return_from(True, 0)

    def replay(self, memory):
        """The memory `memory` (the call's start, Route.origin) with every write of the record made on it, in order."""
        if not self.record_writes:
            raise ValueError("replay: this Route was made with record_writes=False, so its record holds no guest "
                             "writes")
        out = bytearray(memory)
        for e in self.record:
            if e[0] == "w":
                _, _, a, size, value = e
                out[a:a + size] = (value & ((1 << 8 * size) - 1)).to_bytes(size, "little")
            elif e[0] == "k":
                _, _, a, data = e
                out[a:a + len(data)] = data
        return bytes(out)

    def screen_text(self):
        m = self.m
        raw = m.read(m.far(SCREEN_PTR), 4000)
        return "\n".join(bytes(raw[r * 160:(r + 1) * 160:2]).decode("cp437", errors="replace").rstrip()
                         for r in range(25))

    # -- the call ----------------------------------------------------------------------------------------------
    def call(self):
        """One call of route_fixture: from the fixture at the cursor game +0x26, to its return after a fixture with
        a managed side (played, or prepared for kind 0) or at the end of the calendar; with entry="play_round", one
        call of play_round around it (the round's end included when the cursor reaches the count). Returns the
        record."""
        m = self.m
        delay = m.DS * 16 + DELAY_COUNT          # Match's own input, made first so that its write finds it there
        raw = DELAY_COUNT_VALUE.to_bytes(4, "little")
        if m.read(delay, 4) != raw:
            self.inputs.append({"what": "delay calibration dword DS:A9FF (as Match)", "linear": delay,
                                "old": m.read(delay, 4).hex(), "new": raw.hex()})
            self._write("delay calibration DS:A9FF (Match's input)", delay, raw)
        ss = m.seg(SS_PARAGRAPH)
        if self.entry == "play_round":
            target, caller, ret, sp, bp = PLAY_ROUND, ROUND_CALLER, ROUND_RETURN, ROUND_SP, MENU_BP
        elif self.entry == "play_action":
            target, caller, ret, sp, bp = ACTION_AT, "000E:7722", ACTION_END, ACTION_SP, MENU_BP
        else:
            target, caller, ret, sp, bp = ROUTE_FIXTURE, CALLER, RETURN_TO, CALL_SP, CALLER_BP
        name = self.entry
        rseg, roff = ret.split(":")
        if self.entry == "play_action":
            # not a call: the harness stands in 7439's frame, whose one local the branch reads is [bp-6], 7440-7447's
            self._write("main_menu_loop 7439's [bp-6]: the game record pointer, as 7440-7447 load it from DS:A923",
                        ss * 16 + ACTION_LOCAL, m.read(m.DS * 16 + GAME_PTR, 4))
        else:
            self._write(f"the call of {target} at {caller}: its return word", ss * 16 + sp,
                        int(roff, 16).to_bytes(2, "little"))
        tseg, toff = target.split(":")
        for reg, value in (("ss", ss), ("sp", sp), ("bp", bp), ("ds", m.DS), ("es", m.DS),
                           ("cs", m.seg(int(tseg, 16))), ("eip", int(toff, 16))):
            m.set_reg(reg, value)
        end = m.lin(ret)
        if self.match_entry:
            # Unicorn's until address stops before hooks there. Let the prover
            # finish the outer 6CA7 call at its return hook before stopping.
            m.at(ret, lambda replay: m.stop("route-return"))
        fresh = True
        while True:
            stopped = m.run(end + int(self.match_entry), self.timeout_s, fresh=fresh)
            fresh = True
            if stopped is None or stopped == "route-return":
                break
            if stopped != "match":
                raise GuestError(f"{name} stopped: {stopped}")
            self._match()
        done = sp if self.entry == "play_action" else sp + 2
        if m.reg("sp") != done or (self.entry == "play_action" and m.reg("bp") != MENU_BP):
            raise GuestError(f"{name} returned with SP {m.reg('sp'):04X}, not {done:04X}")
        self.record.append(("return", ret))
        return self.record

    def round(self, limit=64):
        """play_round calls until one reaches the round's end (70E6), at most `limit`; returns the record."""
        if self.entry not in ("play_round", "play_action"):
            raise ValueError('round(): a Route made with entry="play_round" or "play_action"')
        for _ in range(limit):
            before = sum(1 for e in self.record if e[0] == "round_end")
            self.call()
            if sum(1 for e in self.record if e[0] == "round_end") > before:
                return self.record
        raise GuestError(f"no round's end in {limit} calls of {PLAY_ROUND}")

    def _match(self):
        """At 6F18: the managed match, by Match(tail=False) on this memory, written back; then on at 6F1D."""
        m = self.m
        regs = {r: m.reg(r) for r in ("eax", "ebx", "ecx", "edx", "esi", "edi", "ebp", "esp", "eflags", "cs",
                                       "ds", "es", "ss", "fs", "gs")}
        self.record.append(("stop", "0791:F1F6" if self.match_entry else MATCH_AT, dict(regs)))
        ss, sp, bp = regs["ss"], regs["esp"] & 0xFFFF, regs["ebp"] & 0xFFFF
        expected_sp = MATCH_SP - 4 if self.match_entry else MATCH_SP
        after_sp = sp + (8 if self.match_entry else 4)
        if (ss, sp, bp) != (m.seg(SS_PARAGRAPH), expected_sp, ENTRY_BP):
            raise GuestError(f"at {MATCH_AT}: SS:SP {ss:04X}:{sp:04X} BP {bp:04X}, not Match's frame "
                             f"{m.seg(SS_PARAGRAPH):04X}:{expected_sp:04X} BP {ENTRY_BP:04X}")
        game = m.far(GAME_PTR)
        index = m.word_at(game + 0x26)
        fx = m.read(m.far(FIXTURES_PTR) + FIXTURE_SIZE * (index - 1), FIXTURE_SIZE)
        fixture = Fixture(first=int.from_bytes(fx[4:6], "little"), second=int.from_bytes(fx[6:8], "little"),
                          index=index, kind=fx[2])
        here = bytearray(m.read(0, MEM_SIZE))
        # what the `call far` at 6F18 pushes: its return address 000E:6F1D (offset, then segment) at SP - 4
        rseg, roff = RUN_MATCH_RETURN.split(":")
        push = ss * 16 + sp - 4
        if not self.match_entry:
            here[push:push + 4] = int(roff, 16).to_bytes(2, "little") + m.seg(int(rseg, 16)).to_bytes(2, "little")
        image = Image(self.header + bytes(m.read(0, MEM_SIZE)) + self.tail)
        image.tables = self.tables
        match = RouteMatch(image, fixture, tail=False)
        for name, off in SEEDS.items():
            self._watch_seed(match.m, name, off, "match")
        before = match.m.read(0, MEM_SIZE)
        if match.inputs or before != bytes(here):
            first = next((i for i in range(MEM_SIZE) if before[i] != here[i]), None)
            raise GuestError(f"Match's set-up wrote what route_fixture had not left there: inputs {match.inputs}"
                             + ("" if first is None else f", first other byte at linear 0x{first:05X}"))
        for _ in match.events():
            pass
        mm = match.m
        if (mm.pc(), mm.reg("sp"), mm.reg("bp"), mm.reg("ss"), mm.reg("ds")) != (
                mm.lin(RUN_MATCH_RETURN), after_sp & 0xFFFF, bp, ss, regs["ds"]):
            raise GuestError(f"Match did not end at {RUN_MATCH_RETURN} with F1F6's retf 4 "
                             f"(SP {after_sp:04X}, BP {bp:04X})")
        after = mm.read(0, MEM_SIZE)
        result = match.result()
        self.matches.append(match)
        self.record.append(("team", {"fixture": index, "choices": match.team_choices, "keys": match.team_keys}))
        self.record.append(("match", {"fixture": index, "first": fixture.first, "second": fixture.second,
                                      "kind": fixture.kind, "managed": result["managed"], "score": result["score"],
                                      "winner": result["winner"]}))
        now = m.read(0, MEM_SIZE)
        for a, b in _runs(now, after):
            self._write("match", a, after[a:b])
        for r, v in regs.items():
            m.set_reg(r, v)
        m.set_reg("cs", m.seg(int(rseg, 16)))
        m.set_reg("eip", int(roff, 16))
        m.set_reg("sp", after_sp & 0xFFFF)
        self.record.append(("resume", RUN_MATCH_RETURN, after_sp & 0xFFFF))


def _runs(a, b, chunk=256):
    """The [start, end) runs of bytes where a and b differ."""
    out, n, i = [], len(a), 0
    start = None
    while i < n:
        j = min(i + chunk, n)
        if start is None and a[i:j] == b[i:j]:
            i = j
            continue
        for k in range(i, j):
            if a[k] != b[k]:
                if start is None:
                    start = k
            elif start is not None:
                out.append((start, k))
                start = None
        i = j
    if start is not None:
        out.append((start, n))
    return out


# -- T123 sealed consumer ---------------------------------------------------
from dataclasses import dataclass
from copy import deepcopy


@dataclass(frozen=True)
class RoundStep:
    """One immutable observation of an in-process sealed round continuation."""
    status: str
    state: dict
    played_fixtures: tuple
    news_pages: tuple
    match: object = None
    continuation: object = None
    record: tuple = ()


def _deferred_image(image):
    """A state at T123's deferred year boundary: the last round of stage 4 or 8 played (cursor = count, rounds 1) and
    stage_end 8208 not yet run. Only a port before T144 left a state there; the original never returns to the menu
    in it, so nothing can continue it faithfully. [designed: T144; fresh careers suffice, the owner, 2026-10-27]"""
    data=image.memory;ds=image.DS*16
    def word(a):return int.from_bytes(data[a:a+2],'little')
    game=word(ds+GAME_PTR)+16*word(ds+GAME_PTR+2)
    return (word(game+0x26)==word(game+0x28) and data[game+0x3D]==1
            and data[game+0x3C] in (4,8))


DEFERRED=('a state saved at the deferred year boundary (a port before T144 stopped there) cannot continue: '
          'the original never returns to the menu between the last round and stage_end 8208')


class _RoundKeys:
    """Existing Route.Keys policy through the real menu ports' key API."""
    def __init__(self,round):self.round=round
    def keypressed(self,site):
        r=self.round;has,source=r.keys.poll(site,r)
        r.record.append(('key',site,'poll',r.keys.waiting if has else None,source))
        return has
    def key(self,site):
        r=self.round
        if site==MENU_SITE:site=r._site()
        key,source=r.keys.read(site,r)
        r.record.append(('key',site,'read',key,source))
        r._write("08DD's key (0947 DS:A976, 097C DS:A977)",r.m.DS*16+KEY,bytes([key,key]))
        r.m.set_reg('ax',(r.m.reg('ax')&0xFF00)|key)
        return key


class _RoundContinuation(Route):
    """Owns one plain dispatcher and its suspended ordinary Match, in process."""
    def __init__(self,image,keys,entry='play_round'):
        from .port.engine import PortMachine
        from . import port
        self.header=image.header;self.tail=bytes(image.memory[MEM_SIZE:]);self.tables=image.tables
        self.origin=bytes(image.memory[:MEM_SIZE]);self.m=PortMachine(image.memory,image.load)
        self.keys=keys if isinstance(keys,Keys) else Keys(DEFAULT_KEYS if keys is None else keys)
        self.record=[];self.inputs=[];self.matches=[];self.news_history=[]
        self.capture_news=True;self.record_writes=False;self.entry=entry;self.match_entry=True;self.timeout_s=600
        self.pending=None;self.pending_context=None;self.completed=[];self.finished=False
        for name,off in SEEDS.items():self._watch_seed(self.m,name,off,'route')
        self.m.at('000E:05F6',self._on_news_page)
        self.m.at(ROUND_END,self._on_round_end)
        self.m.at('0791:F1F6',lambda replay:None if replay else self.m.stop('match'))
        self.m.at(READKEY,self._pushed_key)
        if entry=='play_action':
            # [designed: T140e] the ported branch (port/preplay.py play_action) fires the sites the Unicorn harness hooks
            for site,name in ACTION_SITES.items():self.m.at(site,lambda replay,name=name:self._on_action(replay,name))
        loaded=[]
        for reg,variant in port.load(['all']):
            real=port.Registry(reg.name,reg.doc)
            for entry in reg.entries.values():
                if entry.stub is None:real._add(entry)
            if real.entries:loaded.append((real,variant))
        self.ports=port.install(self.m,loaded,keys=_RoundKeys(self))
        self.m.watch(self.m.far(GAME_PTR)+0x26,2,self._fixture_completed)

    def _fixture_completed(self,old,new):
        previous=int.from_bytes(old,'little');current=int.from_bytes(new,'little')
        if current!=previous+1:return
        game=self.m.far(GAME_PTR)
        if not 1<=previous<self.m.word_at(game+0x28):return
        raw=self.m.read(self.m.far(FIXTURES_PTR)+8*(previous-1),8)
        item={'fixture':previous,'first':int.from_bytes(raw[4:6],'little'),
              'second':int.from_bytes(raw[6:8],'little'),'kind':raw[2],
              'score':tuple(raw[:2]),'winner_flag':raw[3]}
        self.completed.append(item)

    def _pushed_key(self,replay):
        if self.m.rd(PUSHED_BACK,1):
            self.record.append(('key',self._site(),'read',self.m.rd(KEY,1),'pushed-back'))

    def _image(self):
        image=Image.__new__(Image);image.header=self.header;image.memory=bytearray(self.m.read(0,MEM_SIZE)+self.tail)
        image.load=self.m.load;image.DS=self.m.DS;image.tables=self.tables
        return image

    def _step(self,status):
        return RoundStep(status,self._image().state(self.tables),tuple(deepcopy(self.completed)),
                         tuple(self.news_history),self.pending if status=='match' else None,
                         self if status=='match' else None,tuple(deepcopy(self.record)))

    def start(self):
        # The entry refused a state at the old deferred boundary before constructing this controller.
        m=self.m;raw=DELAY_COUNT_VALUE.to_bytes(4,'little')
        if m.read(m.DS*16+DELAY_COUNT,4)!=raw:self._write('delay calibration DS:A9FF (Match input)',m.DS*16+DELAY_COUNT,raw)
        ss=m.seg(SS_PARAGRAPH)
        if self.entry=='play_action':
            # [derived: T130 as the Unicorn harness stands in 7439's frame; T140e] the branch's own local, and the
            # return word of the ported branch at the entry SP (the original's branch pushes none)
            self._write("main_menu_loop 7439's [bp-6]: the game record pointer, as 7440-7447 load it from DS:A923",ss*16+ACTION_LOCAL,m.read(m.DS*16+GAME_PTR,4))
            target,ret,sp=int(ACTION_AT.split(':')[1],16),ACTION_END,ROUND_SP
            self._write(f"the entry of the branch at {ACTION_AT}: its return word",ss*16+sp,int(ret.split(':')[1],16).to_bytes(2,'little'))
        else:
            target,ret,sp=0x70B9,ROUND_RETURN,ROUND_SP
            word=int(ROUND_RETURN.split(':')[1],16)
            self._write(f'the call of {PLAY_ROUND} at {ROUND_CALLER}: its return word',ss*16+ROUND_SP,word.to_bytes(2,'little'))
        for name,value in [('ss',ss),('sp',sp),('bp',MENU_BP),('ds',m.DS),('es',m.DS),('cs',m.seg(0xE)),('eip',target)]:m.set_reg(name,value)
        return self.advance()

    def advance(self):
        from .machine import REGS
        m=self.m;end=ACTION_END if self.entry=='play_action' else ROUND_RETURN
        stopped=m.run(m.lin(end),self.timeout_s,fresh=True)
        if stopped=='match':
            context={name:m.reg(name) for name in REGS}
            game=m.far(GAME_PTR);index=m.word_at(game+0x26);fx=m.read(m.far(FIXTURES_PTR)+8*(index-1),8)
            fixture=Fixture(first=int.from_bytes(fx[4:6],'little'),second=int.from_bytes(fx[6:8],'little'),index=index,kind=fx[2])
            self.pending=Match.from_route_entry(self._image(),fixture,context)
            self.pending_context=context
            for name,off in SEEDS.items():self._watch_seed(self.pending.m,name,off,'match')
            self.record.append(('stop','0791:F1F6',dict(context)))
            return self._step('match')
        if stopped is not None:raise GuestError('sealed round stopped unexpectedly: '+str(stopped))
        if m.reg('sp')!=ROUND_SP+2 or (self.entry=='play_action' and m.reg('bp')!=MENU_BP):raise GuestError(f'sealed {self.entry} returned with wrong SP or BP')
        self.finished=True;self.record.append(('return',end))
        if self.entry=='play_action':
            decisions=[e for e in self.record if e[0]=='action']
            for name in ('retirements','finals_news'):                    # the press the pre-step ended: no round
                if ('action',name,1) in decisions:return self._step(name)
            if ('action','play_round') not in decisions:return self._step('next_manager')
        return self._step('complete')

    def resume(self,match):
        # Every rejected request is checked BEFORE route-visible writes/counters.
        if self.finished or self.pending is None or match is not self.pending:
            raise ValueError('foreign or already consumed round match')
        if not match.over:raise ValueError('round match is incomplete')
        mm=match.m;context=self.pending_context;ss=context['SS']
        if (mm.pc(),mm.reg('sp'),mm.reg('bp'),mm.reg('ss'),mm.reg('ds'))!=(mm.lin(RUN_MATCH_RETURN),MATCH_SP+4,ENTRY_BP,ss,context['DS']):
            raise ValueError('completed route match has the wrong actual return frame')
        result=match.result();after=mm.read(0,MEM_SIZE);now=self.m.read(0,MEM_SIZE)
        self.pending=None;self.pending_context=None
        for start,end in _runs(now,after):self._write('match',start,after[start:end])
        # The caller resumes with the actual completed Match's whole CPU,
        # including scratch registers/flags, after validating its real frame.
        from .machine import REGS
        for name in REGS:self.m.set_reg(name,mm.reg(name))
        item={'fixture':match.opts['index'],'first':match.opts['first'],'second':match.opts['second'],
              'kind':match.opts['kind'],'managed':result['managed'],'score':deepcopy(result['score']),'winner':result['winner']}
        self.matches.append(match)
        self.record.append(('match',deepcopy(item)));self.record.append(('resume',RUN_MATCH_RETURN,MATCH_SP+4))
        return self.advance()


def play_round(state,tables,keys=None):
    """Start one sealed round; return its completed or managed step (a state at the old deferred boundary: DEFERRED).

    A supplied Keys object carries the caller's queue across round calls. A
    mapping follows Route's existing policy. Production chooses no legal eleven.
    """
    image=Image.from_state(state,tables)
    if _deferred_image(image):
        raise ValueError(DEFERRED)
    return _RoundContinuation(image,keys).start()


def play_action(state,tables,keys=None):
    """Start one press of the manager menu's Play action (T140e, #705), the original's own order: the retirement scan,
    the finals-squad news, then play_round for the last manager (else the next manager). Returns the press's step:
    'retirements' (a retiree was replaced, no round), 'finals_news' (the finals-squad page was shown, no round),
    'match' (a managed match is pending: resume_round), 'complete' (the round was played; at the year's end the
    rollover too, T144), or 'next_manager'. A state at the old deferred boundary is refused (DEFERRED), as
    play_round's is: before anything is started."""
    image=Image.from_state(state,tables)
    if _deferred_image(image):
        raise ValueError(DEFERRED)
    return _RoundContinuation(image,keys,'play_action').start()


def resume_round(continuation,match):
    """Resume only the completed pending ordinary Match of this continuation."""
    if not isinstance(continuation,_RoundContinuation):raise ValueError('foreign round continuation')
    return continuation.resume(match)


NEW_GAME_LOAD = 0x823       # [measured: E039-r0005, F040] the load segment of the oracle's DOS start-up; any other works
NAME_LENGTH = 14            # [confirmed: static/goal-exe/code, 1771:09A0 -> 214B:1086 with the field width 0x0E]
TICKS_PER_SECOND = 1193180 / 65536      # the BIOS timer's 18.2065 ticks a second (0040:006C)


def new_game(goal_dat, tables, *, date, time, country, manager_name, load=None, tick=None, calibration=None,
             memory_top=None):
    """A one-manager new game at its first manager menu, as goal2's state (state/2, image.state_of), with no image
    of the original and no Unicorn (T143c2): the start-up (port.startup.title), the title's 'n' and the manager
    count's Enter, the country browser to `country` (its number in GOAL.DAT, Denmark 7), the manager's name, and
    every 'press a key' pause up to the menu's first key read 000E:75D1 (port.newgame.to_menu).

    `date` is DOS's (a datetime.date or 'YYYY-MM-DD'; the game keeps the year: F033), `time` DOS's (hour, minute,
    second, hundredths) or a datetime.time (Randomize, 23E4:11D7, seeds DS:7B62 from it: F032). `manager_name` is
    typed as given, at most 14 characters, printable ASCII; '' keeps the game's own name. [designed: T143c2] Not
    given, `tick` (the BIOS tick at start-up, DS:8336's seed) follows `time`; `load` is the oracle's load segment; the
    delay calibration and the top of DOS memory are startup's defaults. The state's DOSBox-X header, which a native
    start has none of and the sealed engine only carries, is zero bytes."""
    import datetime
    from .image import MEM_BASE, state_of
    from .port import newgame
    from .port.tables import Tables
    if isinstance(date, str):
        date = datetime.date.fromisoformat(date)
    if isinstance(time, datetime.time):
        time = (time.hour, time.minute, time.second, time.microsecond // 10000)
    h, mi, se, hs = time
    if not (0 <= h < 24 and 0 <= mi < 60 and 0 <= se < 60 and 0 <= hs < 100):
        raise ValueError(f"{time!r} is not a DOS time")
    if not (len(manager_name) <= NAME_LENGTH and all(0x20 <= ord(c) < 0x7F for c in manager_name)):
        raise ValueError(f"the manager's name is at most {NAME_LENGTH} printable ASCII characters: {manager_name!r}")
    if not isinstance(tables, Tables):
        raise TypeError("tables is port.tables.load's")
    if tick is None:
        tick = int((h * 3600 + mi * 60 + se + hs / 100) * TICKS_PER_SECOND)
    kw = {k: v for k, v in (("calibration", calibration), ("memory_top", memory_top)) if v is not None}
    keys = [newgame.Choose(country), *map(ord, manager_name), 0x0D, newgame.Pauses()]
    m, host, site = newgame.to_menu(tables, goal_dat, load=NEW_GAME_LOAD if load is None else load, year=date.year,
                                    tick=tick, time=(h, mi, se, hs), keys=keys, **kw)
    if site != "000E:75D1":
        raise newgame.PortError(f"the new game stopped at the key read {site}, not the first manager menu's 000E:75D1")
    image = Image.__new__(Image)
    image.header, image.memory, image.load, image.tables = bytes(MEM_BASE), bytearray(m.read(0, MEM_SIZE)), m.load, tables
    image.DS = m.DS
    return state_of(image, tables)
