"""[designed: owner, 2026-12-26, #1241; T410] The original's own screens as sheets of cells, for the window and the web app.

The original is 80 x 25 characters, goal2's page 90 x 28 [designed: owner, #666]: a sheet is the original's picture at its own rows and columns, with
goal2's extras in the ten columns and three rows that are over. The frames, titles, leaders and rules are the packed panels of GOAL.EXE's data segment,
which goal2 already carries for the engine (goal2/engine/tables, CLAUDE.md rule 14): nothing of the original is copied here.

[confirmed: opengoal2 98663526, src/pascal/utility.pas `unpack_screen`, globals.pas `packed_*`] A panel is a word (its first cell, counted from 1), its rows
and columns, then codes: 255 and an attribute; 0 and a count, which repeats the last cell; or a character. `PANELS` names the ones used by their DS offset.

This module needs no window library: goal2/ui/panel_parts.py paints a sheet in the window, tools/build_web.py writes them for the web app.
"""
from __future__ import annotations

from functools import lru_cache

from goal2.game import engine_tables

PANELS = {"desk": 0x649A, "corner": 0x26F2, "strip": 0x15A4, "world cup": 0x1190, "championship": 0x1230, "player": 0x486E, "select your team": 0x57F0,
          "assistant": 0x58E6, "pool strip": 0x454C, "players": 0x5A1A, "tactics and substitutions": 0x1704, "substitutions left": 0x47CC, "in the match": 0x6192, "clock": 0x613E, "match corner": 0x5796,
          "eleven": 0x1ECC, "shoot-out": 0x245E, "kick order": 0x5FC4, "order keys": 0x4780, "team": 0x4BBE, "tactics": 0x280E, "ranking": 0x17A8, "competitors": 0x18E6, "team history": 0x1D3A, "select your country": 0x14F4, "fixtures": 0x20AC, "latest results": 0x5C0C, "results": 0x142A, "history": 0x3BD8, "group": 0x351E, "displays": 0x2D7A, "continents": 0x2C68, "select group": 0x2D5A,
          "select display": 0x2E36, "championship results": 0x2E0C, "world cup results": 0x2DE4, "top scorers": 0x1766, "winners": 0x2C02, "semi-finals": 0x3308, "last sixteen": 0x2EF4,
          "match statistics": 0x414A, "any key": 0x276E, "quick result": 0x1B58, "man of the match": 0x14C8, "half time": 0x5B10, "match menu": 0x534A, "replays": 0x2598, "watch": 0x3A36, "news": 0x4ED8, "hit any key": 0x14A6, "opponents": 0x23CC}
CONTINENT_BANNER, BANNER_BYTES = 0x1296, 101      # [confirmed: globals.pas `packed_continent`, 1771:5AC4] one a continent, 1 to 4
COLS, ROWS = 90, 26                               # the page's body: the two rows of keys are under it
EMPTY = (32, 7)

# Attributes [confirmed: 1771:0E24, 0F58, 2E3C; globals.pas `continent_colour`, `name_colour`]
RULE, LEADER, MANAGED, VALUE = 8, 9, 15, 14
CONTINENT_COLOUR = {1: 14, 2: 3, 3: 2, 4: 12}

LOW = " ☺☻♥♦♣♠•◘○◙♂♀♪♫☼►◄↕‼¶§▬↨↑↓→←∟↔▲▼"
# The line characters' arms, up down left right: none, one line or two. A screen draws them as lines, so that they join at any size.
ARMS = {179: "1100", 180: "1110", 181: "1120", 182: "2210", 183: "0210", 184: "0120", 185: "2220", 186: "2200", 187: "0220", 188: "2020", 189: "2010",
        190: "1020", 191: "0110", 192: "1001", 193: "1011", 194: "0111", 195: "1101", 196: "0011", 197: "1111", 198: "1102", 199: "2201", 200: "2002",
        201: "0202", 202: "2022", 203: "0222", 204: "2202", 205: "0022", 206: "2222", 207: "1022", 208: "2011", 209: "0122", 210: "0211", 211: "2001",
        212: "1002", 213: "0102", 214: "0201", 215: "2211", 216: "1122", 217: "1010", 218: "0101"}


LOW_CODE = {letter: code for code, letter in enumerate(LOW) if code}


def glyph(code):
    """The character of a code page 437 cell. A name of goal2's own may have a letter the page lacks: its cell holds the letter itself."""
    return code if isinstance(code, str) else LOW[code] if code < 32 else "⌂" if code == 127 else bytes([code]).decode("cp437")


def codes(words):
    """The cells' codes of `words`, as `glyph` reads them."""
    return [LOW_CODE[letter] if letter in LOW_CODE else (letter.encode("cp437", "ignore") or [letter])[0] for letter in words]


class Sheet:
    """`rows` x `cols` cells of (code, attribute), counted from 0."""

    def __init__(self, rows=ROWS, cols=COLS):
        self.rows, self.cols = rows, cols
        self.cells = [[EMPTY] * cols for _ in range(rows)]

    def unpack(self, panel, down=0, right=0):
        """Unpack a panel at its own place, or so many cells from it."""
        data, at = engine_tables.load().ds, PANELS.get(panel, panel)
        first = int.from_bytes(data[at:at + 2], "little") - 1
        rows, cols, i = data[at + 2], data[at + 3], at + 4
        attribute, last = 7, EMPTY
        for row in range(first // 80, first // 80 + rows):
            col = first % 80
            end = col + cols
            while col < end:
                code, i = data[i], i + 1
                if code == 255:
                    attribute, i = data[i], i + 1
                    continue
                count = 1
                if code:
                    last = (code, attribute)
                else:
                    count, i = data[i], i + 1
                for _ in range(count):
                    self.put(row + down, col + right, last)
                    col += 1
        return self

    def put(self, row, col, cell):
        if 0 <= row < self.rows and 0 <= col < self.cols:
            self.cells[row][col] = cell

    def write(self, row, col, codes, attribute):
        for i, code in enumerate(codes):
            self.put(row, col + i, (code, attribute))

    def clear(self, row, col, cols, rows=1):
        for down in range(rows):
            self.write(row + down, col, [32] * cols, 7)

    def box(self, row, col, cols, rows, attribute=7):
        """A box of single lines, `cols` x `rows` with its lines, empty inside."""
        self.clear(row, col, cols, rows)
        for down, (left, across, right) in ((0, (218, 196, 191)), (rows - 1, (192, 196, 217))):
            self.write(row + down, col, [left, *[across] * (cols - 2), right], attribute)
        for down in range(1, rows - 1):
            self.put(row + down, col, (179, attribute))
            self.put(row + down, col + cols - 1, (179, attribute))

    def runs(self):
        """Each row as [text, attribute] runs, for the web app; a row's empty end is left out."""
        out = []
        for cells in self.cells:
            row = []
            for code, attribute in cells:
                if code == 32 and row and not attribute >> 4 and not row[-1][1] >> 4:
                    attribute = row[-1][1]              # on the black ground a space has no colour of its own
                if row and row[-1][1] == attribute:
                    row[-1][0] += glyph(code)
                else:
                    row.append([glyph(code), attribute])
            while row and not row[-1][1] >> 4 and not row[-1][0].strip():
                row.pop()
            if row:
                row[-1][0] = row[-1][0].rstrip()
            out.append(row)
        return out


# -- the players' strip ---------------------------------------------------------------------------------------------------
STRIP_AT = 73             # [confirmed: 1771:4859] the original's column 64, ten to the right: the page's right edge
STRIP_NAME, STRIP_CODE = STRIP_AT + 1, STRIP_AT + 14
PLACES = (20, 22)         # [designed: owner, #777] the original's twenty, or goal2's twenty-two


def strip_row(index):
    """The row of the squad's place `index`, from 0. [confirmed: 1771:4859] A rule parts the eleven from the bench."""
    return index + 2 + (index > 10)


def strip(sheet, places, at=STRIP_AT):
    """The frame of the squad's list, its bench longer by goal2's extra places."""
    source, extra = Sheet(25, 80).unpack("strip"), max(PLACES[0], places) - PLACES[0]
    for row in range(1, 24 + extra):
        take = row if row < 22 else 22 if row < 23 + extra else 23
        for col in range(63, 80):
            sheet.put(row, col - 63 + at, source.cells[take][col])
    return sheet


# -- the competition's banner ---------------------------------------------------------------------------------------------
BANNER_AT, BANNER_COLS, BANNER_ROWS = 13, 43, 6


def banner(kind):
    """The six rows beside the corner: `kind` is a continent, 1 to 4, or "world". [confirmed: 1771:5AC4]"""
    whole = Sheet(BANNER_ROWS, 80)
    if kind == "world":
        whole.unpack("world cup")
    else:
        whole.unpack(CONTINENT_BANNER + BANNER_BYTES * (kind - 1)).unpack("championship")
    year, col = banner_places(kind)[0]
    whole.clear(year, col + BANNER_AT, 4)             # the panel's own year is a placeholder
    sheet = Sheet(BANNER_ROWS, BANNER_COLS)
    sheet.cells = [row[BANNER_AT:BANNER_AT + BANNER_COLS] for row in whole.cells]
    return sheet


def banner_places(kind):
    """(row, column) in the banner of the year, the phase and the host. [confirmed: 1771:5AC4; `stage_name_row` = 4, 6]"""
    world = kind == "world"
    return (1 - world, 48 - 2 * world - BANNER_AT), (5 if world else 3, 29 - BANNER_AT), (0, 18 - BANNER_AT)


# -- S06, the desk ----------------------------------------------------------------------------------------------------------
DESK_OPTIONS = ((7, 9), (10, 12), (13, 10), (16, 7), (19, 25), (22, 14))     # [confirmed: 000E `menu_row`, `menu_width`] row and cells of each option's
DESK_OPTION_AT = 46                                                         # words; *select squad* has room for goal2's *(22, 2 free)*


@lru_cache(maxsize=None)
def desk(places=20):
    """[confirmed: 000E:7439, t156-013-hub.png] The manager's desk: its frames, words and rules, without the options' words, which can be lit."""
    sheet = Sheet().unpack("desk").unpack("corner")
    for row in range(sheet.rows):                     # the rules behind the options go on to the strip in its new place
        ends = [col for col in range(DESK_OPTION_AT, 63) if sheet.cells[row][col] == (196, RULE)]
        if ends:
            sheet.write(row, ends[-1], [196] * (STRIP_AT - 1 - ends[-1]), RULE)
    row, cells = DESK_OPTIONS[4]
    sheet.box(row - 1, DESK_OPTION_AT - 1, cells + 2, 3)
    for row, cells in DESK_OPTIONS:
        sheet.clear(row, DESK_OPTION_AT, cells)
    return strip(sheet, places)


# -- the player's card (S04, S07 to S09, S16, S19) --------------------------------------------------------------------------
CARD_ROW, CARD_COLS, CARD_ROWS = 6, 63, 18        # [confirmed: 1771:42BC, t156-014-squad.png] the card stands under the six rows of the title
# (row, column, cells, at the right) of each value on the card, counted from its own corner
CARD_VALUES = {"name": (1, 1, 14, False), "age": (1, 16, 3, True), "caps": (1, 20, 4, True), "goals": (1, 25, 5, True), "feet": (1, 32, 1, False),
               "inches": (1, 34, 2, True), "foot": (1, 39, 10, False), "performance": (1, 50, 10, True), "position": (3, 1, 18, False),
               "club position": (3, 20, 18, False), "readiness": (3, 45, 16, True)}
CARD_MARKS = {"carried booking": (39, 14), "booked": (41, 14), "sent off": (43, 4)}          # the cards: a block each, its column and colour
CARD_SKILLS, CARD_SKILL_AT = 5, 10                # the first skill's row, and where the bars begin
CARD_TACTICS, CARD_TACTIC_AT, CARD_TACTIC_COLS = 5, 37, 24
CARD_TRAITS, CARD_TRAIT_AT, CARD_TRAIT_COLS = 12, 47, 14
LINE_INK = {"goalkeeper": 2, "defence": 12, "midfield": 3, "attack": 14}                     # [confirmed: `name_colour`]


@lru_cache(maxsize=None)
def player_card():
    whole = Sheet(25, 80).unpack("player")
    sheet = Sheet(CARD_ROWS, CARD_COLS)
    sheet.cells = [row[:CARD_COLS] for row in whole.cells[CARD_ROW:CARD_ROW + CARD_ROWS]]
    return sheet


# -- the team's card (S04, S07, S10) ------------------------------------------------------------------------------------------
# (row, column, cells, at the right) of each value, counted from the card's own corner [confirmed: 1771:157D `draw_team_panel`, t156-033-team-tactics.png]
TEAM_VALUES = {"name": (1, 1, 15, False), "status": (1, 24, 10, False), "manager": (3, 1, 15, False), "skill": (3, 23, 11, False), "world": (5, 9, 3, True),
               "top_world": (5, 13, 3, True), "continent": (6, 1, 9, False), "continental": (6, 9, 3, True), "top_continental": (6, 13, 3, True),
               "formation": (5, 27, 6, True), "caps": (12, 48, 5, False), "age": (12, 58, 3, False)}
TEAM_SHIRTS = (6, (28, 30, 32))
TEAM_TACTIC_ROWS, TEAM_TACTIC_AT, TEAM_TACTIC_COLS = (2, 3, 4, 6, 7, 8, 9, 10), 35, 26     # the eight lines, each as wide as the cursor's bar
TEAM_SKILLS, TEAM_PERFORMANCE, TEAM_BAR_AT, TEAM_BAR_COLS = 8, 13, 9, 25
TEAM_TRAITS, TEAM_TRAIT_AT, TEAM_TRAIT_COLS = 13, 45, 16


@lru_cache(maxsize=None)
def team_card():
    whole = Sheet(25, 80).unpack("team")
    sheet = Sheet(CARD_ROWS, CARD_COLS)
    sheet.cells = [row[:CARD_COLS] for row in whole.cells[CARD_ROW:CARD_ROW + CARD_ROWS]]
    return sheet


@lru_cache(maxsize=None)
def tactics(places=20):
    """[confirmed: 1771:26B9 `T`, 1771:1981] *Tactics* over the team's card, as the original has it from its list of countries (read from the code: no capture shows
    it there), and the squad's list. [designed: T414] goal2 has it in place of the desk's banner and the match's band too, so the page always says what it is."""
    return strip(Sheet().unpack("corner").unpack("tactics"), places)


@lru_cache(maxsize=None)
def tactics_to_look_at(places=20):
    """The same for another country, whose lines have no cursor."""
    sheet = tactics(places)
    looked = Sheet(sheet.rows, sheet.cols)
    looked.cells = [list(row) for row in sheet.cells]
    looked.clear(2, 34, 14)
    return looked


# -- the lists of countries (S04, S07) ---------------------------------------------------------------------------------------
LIST_ROW, LIST_AT, LIST_COLS = 7, STRIP_AT + 1, 15          # [confirmed: 1771:1934 `draw_ranking`] sixteen countries a page, each lit over fifteen cells
LIST_ORDER = {False: (2, STRIP_AT + 3, 7), True: (3, STRIP_AT + 2, 13)}     # [confirmed: 1771:26B9] *world* or *continental*, lit: (row, column, cells)


@lru_cache(maxsize=None)
def countries(head="competitors"):
    """[confirmed: 1771:26B9, m244-team-info-2030.png] The team's card and the ranking's sixteen; `head` is what the list is for."""
    sheet, source = Sheet().unpack("corner").unpack(head), Sheet(25, 80).unpack("ranking")
    for row in range(24):
        for col in range(63, 80):
            if source.cells[row][col] != EMPTY:
                sheet.put(row, col - 63 + STRIP_AT, source.cells[row][col])
    return sheet


SELECT_PLAYER, SELECT_LEVEL = (0, 25, 1), (4, 42, 10)       # [confirmed: 1771:26B9, purpose 2] the manager's number and the level of difficulty, both lit
SELECT_RANK, SELECT_SHIRT = (63, 4), 69                     # goal2's own beside the list, in the columns the original has not: a rank's cells, a shirt's column
SELECT_NAME = (CARD_ROW + 3, 1, 15)                         # [confirmed: 1771:09A0, country-select-name-entry.png] the name is typed in the manager's place


@lru_cache(maxsize=None)
def select():
    """[confirmed: 1771:26B9, t156-005-country-holland.png] *Please select your country*; the words over goal2's two columns are its own."""
    sheet = countries("select your country")
    chosen = Sheet(sheet.rows, sheet.cols)
    chosen.cells = [list(row) for row in sheet.cells]
    chosen.write(CARD_ROW, SELECT_RANK[0], codes("rank"), 6)
    chosen.write(CARD_ROW, SELECT_SHIRT - 1, codes("shirt"), 6)
    return chosen


@lru_cache(maxsize=None)
def players(places=20):
    """[confirmed: 1771:50F1 `view_squad_screen`, m244-team-info-players-2030.png] A country's players, to look at."""
    return strip(Sheet().unpack("corner").unpack("players"), places)


# -- S08 and S09, the squad -------------------------------------------------------------------------------------------------
@lru_cache(maxsize=None)
def squad(places=20, pool=False, assistant=True):
    """[confirmed: 1771:4E22, t156-014-squad.png, t156-016-pool.png] *Select your team*, without the card: its instructions and the list's frame. The
    assistant fills goal2's places too, so his line names as many."""
    sheet = Sheet().unpack("corner").unpack("select your team")
    if assistant:
        sheet.unpack("assistant")
        row = "".join(glyph(code) for code, _ in sheet.cells[4])
        sheet.write(4, row.index("20"), codes(str(places)), 5)
    if not pool:
        return strip(sheet, places)
    source = Sheet(25, 80).unpack("pool strip")
    for row in range(1, 25):
        for col in range(63, 80):
            sheet.put(row, col - 63 + STRIP_AT, source.cells[row][col])
    return sheet


BENCH_MODE, BENCH_LEFT = (1, 37, 24), (4, 58, 3)  # (row, column, cells) of what the bench can do now, in its box, and of the substitutions left


@lru_cache(maxsize=None)
def bench(places=20, mode=True):
    """[confirmed: 1771:4E22, 0791:E44F, t156-124-halftime-bench.png] The players' screen in a match: *Players*, *tactics and substitutions*, the box that says
    what can be done now, and the substitutions left."""
    if mode:
        row, col, cells = BENCH_MODE
        sheet = Sheet().unpack("corner").unpack("players").unpack("tactics and substitutions").unpack("substitutions left")
        sheet.box(row - 1, col - 1, cells + 2, 3)
        return strip(sheet, places)
    return strip(Sheet().unpack("corner").unpack("players").unpack("tactics and substitutions").unpack("substitutions left"), places)


# -- the band over a match (S15 to S18, S20) ----------------------------------------------------------------------------------
BAND_ROWS, BAND_NAMES, BAND_NAME_AT, BAND_SCORE_AT, BAND_KIND_AT, BAND_EVENTS_AT, BAND_EVENT_COLS = 5, (1, 3), 13, 29, 32, 32, 45    # [confirmed: 0791:A841 `draw_setup_screen`]


def band(sheet):
    """[confirmed: 0791:A841, t156-045-kick-off.png] The match's own corner, the two sides over each other with their goals, and the frame of its kind, which goes
    on over goal2's ten columns; the clock's two boxes end the row."""
    source = Sheet(25, 80).unpack("in the match").unpack("clock").unpack("match corner")
    extra = sheet.cols - 80
    for row in range(BAND_ROWS):
        cells = source.cells[row]
        for col, cell in enumerate([*cells[:60], *[cells[60]] * extra, *cells[60:]]):
            sheet.put(row, col, cell)
    return sheet


CLOCK_AT = (78, 84)                                            # the two digits' first cells, ten to the right of the original's 68 and 74
# [confirmed: 0791:054C `draw_big_digits`, its `digit_segment` and `segment_place`] Three segments across, from the top; then the left ones, upper and lower, and the right.
_ACROSS, _DOWN = (0, 2, 4), ((0, 0), (2, 0), (0, 4), (2, 4))
_DIGIT_SEGMENTS = ("1011010111", "0011111011", "1011011010", "1000111011", "1010001010", "1111100111", "1101111111")


def clock(left):
    """[confirmed: 0791:054C] The cells of the minutes left, (row, column, code); none before the first minute."""
    digits, cells = "" if left is None else str(max(0, int(left)))[-2:], {}
    for at, digit in zip(CLOCK_AT[2 - len(digits):], digits):
        for number, shown in enumerate(int(row[int(digit)]) for row in _DIGIT_SEGMENTS):
            if shown and number < 3:
                cells.update({(_ACROSS[number], at + 1 + i): 223 for i in range(4)})
            elif shown:
                row, col = _DOWN[number - 3]
                cells[row, at + col], cells[row + 1, at + col] = 220, 219
    return [(row, col, code) for (row, col), code in cells.items()]


# -- S20, the statistics of a match -------------------------------------------------------------------------------------------
# [confirmed: 0791:0106 `draw_match_summary`, `name_column`, `scorer_column`, `statistic_column`, `statistic_colour`; t156-119-halftime-board.png] The home side first. The
# scorers' boxes keep the page's edges and what is between them its middle.
STATISTICS_NAMES, STATISTICS_COUNTS, STATISTICS_SCORERS = (6, (26, 49)), (8, (41, 61)), (11, (1, 70))    # the row, the first cell; a count's last cell
STATISTICS_INKS, STATISTICS_BARS, STATISTICS_MOTM, HALF_TIME = (2, 2, 2, 7, 7, 7, 4, 4, 4), ((18, 39), (19, 39)), (21, 47), (5, (13, 15))
SCORER_ROWS, SCORER_MINUTE = 11, 18


@lru_cache(maxsize=None)
def statistics(quick=False, motm=False, half=False, keys=True):
    """[confirmed: 0791:0106; t156-119-halftime-board.png, t156-192-fulltime-board.png, t156-270-quick-halftime.png] The match's statistics under its band; `quick`: *Quick result* in
    their place; `motm`: the box of the man of the match in the title's; `half`: the score at half time; `keys`: the original's row of keys."""
    source = Sheet(25, 80).unpack("match statistics")
    if quick:
        source.unpack("quick result")
    elif motm:
        source.unpack("man of the match")
    sheet = band(Sheet())
    for row in range(5, 24):
        left, right = (19, 61) if row < 9 else (21, 59)
        if row == 23:
            left, right = 40, 40
        cells = source.cells[row]
        moved = [*cells[:left], *[cells[left - 1] if cells[left - 1][0] == 196 else EMPTY] * 5, *cells[left:right],
                 *[cells[right] if cells[right][0] == 196 else EMPTY] * 5, *cells[right:]]
        for col, cell in enumerate(moved):
            sheet.put(row, col, cell)
    if half:
        sheet.unpack("half time")
    if keys:
        for col, cell in enumerate(Sheet(25, 80).unpack("any key").cells[24]):
            if cell[0] != 32 or cell[1] >> 4:
                sheet.put(24, col + (10 if col > 60 else 5), cell)
    return sheet


# -- S15, the menu of a match ---------------------------------------------------------------------------------------------------
# [confirmed: 0791:A75D `draw_match_lineups`, 0791:ED8A `in_match_menu`, `line_up_column`, `line_up_player_column`, `menu_item_row`; t156-042-match-menu.png] The elevens keep
# the page's edges, the choices its middle. The home side first.
MENU_NAME_COLS = 12          # [confirmed: 1771:2E93 `player_name`, a string of 12] the frame's rule stands behind the twelfth cell (#1266)
MENU_NAMES, MENU_FORMATIONS, MENU_ELEVENS, MENU_CODE = (7, (10, 65)), (10, (11, 84)), (12, (2, 75)), 13     # the row, the first cell; a formation's last cell
MENU_LOCATION, MENU_REPLAYS = (6, 42), (24, 65)
MENU_TACTICS, MENU_PLAYERS = ((9, 26, 16), (9, 48, 16)), ((11, 29, 11), (11, 50, 11))                    # the boxes: the row of the top, the first cell, the cells
MENU_TOURNAMENT, MENU_STATISTICS, MENU_PLAY = (14, 38, 14), (16, 38, 14), (18, 41, 8)
MENU_YES, MENU_NO = (14, 38, 7), (14, 46, 6)


@lru_cache(maxsize=None)
def match_menu(kind="play", side=None, stats=True):
    """[confirmed: 0791:A75D, 0791:ED8A, 0791:E80D; t156-042-match-menu.png, match-menu-fulltime.png] The two elevens with what can be done, without the words of the choices, which
    can be lit. `kind`: "play"; "watch", the question whether to watch over the choices; "saved" [designed: T181], a saved goal's, whose two choices take the
    middle box. `side`: the web app's page, with the choices of that side alone (0 the home side) and without the tournament; `stats`: with the statistics' box."""
    source = Sheet(25, 80).unpack("match menu").unpack("replays")
    if kind == "watch":
        source.unpack("watch")
    sheet = band(Sheet())
    for row in range(5, 25):
        left, right = (27, 53) if row < 9 else (18, 62) if row < 24 else (20, 64)
        cells, line = source.cells[row], row in (7, 24)                 # the frame round both elevens goes on over the added cells
        moved = [*cells[:left], *[(196, 8) if line else EMPTY] * 5, *cells[left:right], *[(196, 8) if line else EMPTY] * 5, *cells[right:]]
        for col, cell in enumerate(moved):
            sheet.put(row, col, cell)
    boxes = [*MENU_TACTICS, *MENU_PLAYERS] if kind != "watch" else []
    for row, col, cols in [*boxes, *([MENU_TOURNAMENT, MENU_STATISTICS, MENU_PLAY] if boxes else [])]:
        sheet.clear(row + 1, col + 1, cols - 2)
    if side is not None and kind == "play":
        for row in range(9, 14):
            sheet.clear(row, (46, 26)[side], 18)
        for row in range(14, 18):
            sheet.clear(row, 38, 14)
        if stats:
            sheet.write(16, 38, [218, *[196] * 12, 191], 3)
            sheet.put(17, 38, (179, 3))
            sheet.put(17, 51, (179, 3))
        else:
            sheet.write(18, 38, [32, 32, 32, 218, *[196] * 6, 191, 32, 32, 32], 3)
    if kind == "saved" or side is not None and kind == "play":
        sheet.clear(15, 31, 2)                                          # ↑↓ alone choose
    if kind == "saved":
        for row in range(9, 14):
            sheet.clear(row, 26, 18)
            sheet.clear(row, 46, 18)
        sheet.write(18, 41, [196] * 8, 3)
        sheet.clear(6, 33, 9)                                           # no place is saved, and Ins does nothing here
        sheet.write(24, 25, [196] * 44, 8)
        for row in (19, 20):
            sheet.clear(row, 41, 8)
    return sheet


# -- S05, the news --------------------------------------------------------------------------------------------------------------
# [confirmed: 000E:038E `news_background`, 000E:062F, 000E:070B, 000E:075F; bulletin.png, t156-012-bulletin-groups.png] Each paper: its first story row in the original, the
# cells a line is centred in, its colours. goal2 spreads the three over its wider page.
NEWS_PAPERS = {"left": (10, 6, 18, 0x70), "middle": (8, 35, 20, 0x17), "right": (10, 66, 18, 0x20)}
NEWS_SHIFTS = ((2, 24, 2), (28, 52, 5), (56, 78, 8))                         # the first cell, the cell after the last, the cells to the right


@lru_cache(maxsize=None)
def news():
    source, sheet = Sheet(25, 80).unpack("news"), Sheet()
    for row in range(24):
        for col in range(14 if row < 6 else 0, sheet.cols):
            sheet.put(row, col, (196, 8))
        for first, end, shift in NEWS_SHIFTS:
            for col in range(first, end):
                if source.cells[row][col] != (196, 8) and not (row < 6 and col < 24):
                    sheet.put(row, col + shift, source.cells[row][col])
    sheet.unpack("corner")
    for col, cell in enumerate(Sheet(25, 80).unpack("hit any key").cells[24]):
        if cell[0] != 32 or cell[1] >> 4:
            sheet.put(24, col + 5, cell)
    return sheet


def news_line(paper, words):
    """Where a line begins on its paper: centred, the odd space at the left. [confirmed: 000E:03C4]"""
    _, first, width, _ = NEWS_PAPERS[paper]
    return first + max(0, width - len(words) + 1) // 2 - (len(words) > width)


# -- S16, a player chosen -------------------------------------------------------------------------------------------------------
ELEVEN_ROW, ORDER_ROW, ELEVEN_COUNTRY = 7, 13, (22, 74)       # the first man's row; the first kick's; the country's box under the eleven


@lru_cache(maxsize=None)
def choose(order=False, kicks=11):
    """[confirmed: 0791:CC7B, t156-043-captain.png, m244-shootout-order.png] The eleven under the match's band, or for a shoot-out the eleven over the order."""
    if order:
        sheet, source = Sheet().unpack("order keys").unpack("match corner").unpack("shoot-out"), Sheet(25, 80).unpack("kick order")
        for row, cells in enumerate(band(Sheet()).cells[:BAND_ROWS]):
            sheet.put(row, 12, cells[12])                       # the band's left side stays beside the title [confirmed: m244-shootout-order.png]
        rows, first = range(24), 0
    else:
        sheet, source = band(Sheet()), Sheet(25, 80).unpack("eleven")
        rows, first = range(5, 24), 0
    for row in rows:
        for col in range(63, 80):
            if source.cells[row][col] != EMPTY and not (order and row >= ORDER_ROW + kicks):       # `kicks`: the men who can take one
                sheet.put(row + first, col - 63 + STRIP_AT, source.cells[row][col])
    return sheet


# -- S11 and S14, the fixtures and the results ------------------------------------------------------------------------------
LIST_FIRST, MATCH_LIT_AT, MATCH_HOME, MATCH_V, MATCH_AWAY, MATCH_KIND, MATCH_SAID = 7, 13, (14, 15), 32, (36, 15), (54, 11), 66
# the first match's row; where the cursor's bar begins; the first side (column, cells), ending beside the v; the v; the second side; the kind; goal2's own word
FIXTURES_WIDER, RESULTS_WIDER = 12, 17                      # goal2's word stands in the columns that these lists have more than the original's
MATCH_TICK, MATCH_LIT_COLS = 67 + FIXTURES_WIDER, 53 + FIXTURES_WIDER
FIXTURES_HINT, FIXTURES_HEAD = (3, 48), (5, 17)             # what Enter does, on two rows; *and results*, and what goal2 says after it
RESULTS_BANNER, RESULTS_TITLE_AT, RESULTS_SPEED = 13, 66, (24, 51)


def _wider(sheet, name, more, title_rows=6):
    """A list's panel over goal2's page: its frame `more` columns wider, the rules on both sides kept."""
    source = Sheet(25, 80).unpack(name)
    for row in range(25):
        cells = source.cells[row]
        middle = more if row >= title_rows else sheet.cols - 80
        at = 60 if row >= title_rows else 79
        for col, cell in enumerate([*cells[:at], *[cells[at]] * middle, *cells[at:]][:sheet.cols]):
            sheet.put(row, col, cell)
        for col in range(80 + middle, sheet.cols):
            sheet.put(row, col, cells[79])
    return sheet


@lru_cache(maxsize=None)
def fixtures():
    """[confirmed: 1771:7BA2, t156-224-fixture-list.png] *Fixtures and results*, its list and the mark's column."""
    return _wider(Sheet(), "fixtures", FIXTURES_WIDER).unpack("corner")


@lru_cache(maxsize=None)
def results(banner=True, rolling=True):
    """[confirmed: 000E:6970, t156-041-round1-results.png, round-playing.png] The round's results under the competition's banner, or under the original's *latest results* where
    no competition is known; its row of keys is there while results arrive."""
    sheet = _wider(Sheet(), "latest results", RESULTS_WIDER)
    if banner:
        for row in range(6):
            sheet.clear(row, 13, sheet.cols - 13)
        title = Sheet(25, 80).unpack("results")
        for row in range(6):
            for col in range(56, 80):
                sheet.put(row, col - 56 + RESULTS_TITLE_AT, title.cells[row][col])
    if not rolling:
        sheet.clear(24, 0, sheet.cols)
    return sheet.unpack("corner")


# -- S13, a country's history -------------------------------------------------------------------------------------------------
HISTORY_WIDER = ((7, 60), (19, 39), (25, 63))               # up to each row, the column from which the original's boxes stand ten to the right: they keep the page's edge
# [confirmed: 1771:1D5C `country_record_screen`; its tables `run_column`, `run_shift`, `reached_row`, `reached_column`, `best_row`, `best_column`]
HISTORY_RUNS = (2, (45, 49, 37, 41, 53, 57))                # the first of the four rows; the last cell of home now, top, away, all
HISTORY_REACHED = ((3, 5), (75, 79, 83, 87))                # the World Cup's row and the championship's; the four places' cells
HISTORY_SEASON = (8, 1, 9, (13, 16, 19, 22, 25), (26, 12))  # the first row; season; competition; W, D, L, F, A; the best place
HISTORY_SCORERS, HISTORY_CAPS = (8, 50, 68), (8, 70, 88)    # the first row; the name; the last cell of the count
HISTORY_RECORDS = ((20, 21, 22), (14, 41))                  # home, away and neutral; the `v` of the wins and of the defeats
HISTORY_COUNTRY = (19, 74)


@lru_cache(maxsize=None)
def history():
    """[confirmed: 1771:1D5C, m244-history.png] Statistics, successes, ten seasons, the best scorers, the most caps and the records."""
    sheet, source = Sheet(), Sheet(25, 80).unpack("history")
    for row in range(24):
        split = next(col for until, col in HISTORY_WIDER if row < until)
        for col in range(80):
            sheet.put(row, col + 10 * (col >= split), source.cells[row][col])
    return sheet.unpack("corner")


# -- S12, the tournament ----------------------------------------------------------------------------------------------------
# [confirmed: 1771:958D `competition_table_view` and its tables `view_column`, `continent_row`, `finals_row`, `knockout_row` ...] What the original has at the right stands
# ten columns further, at the page's edge.
GROUP_LETTER, GROUP_ROWS, GROUP_COUNTS = (8, 10), 10, ((19, 1), (21, 1), (23, 1), (25, 1), (28, 2), (31, 2), (34, 2))     # a team's name is at column 3; the last cell of each count
GROUP_MATCHES, GROUP_HOME, GROUP_V, GROUP_AWAY = (7, 1), 49, 67, 71          # qualifying: the first match's row and the step to the next; the finals': FINALS_MATCHES
FINALS_MATCHES = (8, 2)
DISPLAY_TABS = ((22, 49, 12), (22, 64, 8), (22, 75, 14))                    # *Qualifying*, *Finals*, *Championship*, as they are lit: (row, column, cells)
CONTINENT_TABS = {1: (18, 3, 8), 2: (21, 3, 10), 3: (18, 14, 8), 4: (21, 16, 6)}
SCORERS = (2, 71, 86)                                                      # the first row, the name, the last cell of the goals
WINNERS = {False: ((9, 59), (11, 59), (13, 59)), True: ((1, 74), (3, 74), (5, 74))}


@lru_cache(maxsize=None)
def tournament(display, *, world=False, places=False, tabs=True, continents=True, other=None):
    """[confirmed: 1771:958D; t156-227-tournament-europe.png, t156-229-tournament-finals.png, t156-230-tournament-championship.png, m244-world-finals-bracket.png] `display`: 0 the
    qualifying groups, 1 the finals' groups, 2 the bracket. `tabs`: with the page's choices, or the page shown after a match. `other`: the results that Ins shows."""
    left, right = Sheet(25, 80), Sheet(25, 80)
    left.unpack("group" if display < 2 else "last sixteen" if world else "semi-finals")
    right.unpack("results" if display == 0 else "top scorers")
    if places:
        right.unpack("winners")
    if tabs:
        right.unpack("displays").unpack("select display")
        if display < 2:
            left.unpack("select group")
        if continents:
            left.unpack("continents")
        if other:
            left.unpack(f"{other} results")
    sheet = Sheet()
    for part, shift in ((left, 0), (right, 10)):
        for row in range(25):
            for col in range(80):
                if part.cells[row][col][0] != 32:
                    sheet.put(row, col + shift, part.cells[row][col])
    return sheet.unpack("corner")


def country_ink(number, managed=False):
    """[confirmed: 1771:0E24 `country_colour`; F007: the 128 countries are numbered by continent, 32 each] White for a manager's own, else its continent's colour."""
    return 15 if managed else CONTINENT_COLOUR[(number - 1) // 32 + 1]


def web():
    """Every sheet the web app draws, by name (tools/build_web.py)."""
    return {**{f"desk{places}": desk(places).runs() for places in PLACES}, **{f"banner{kind}": banner(kind).runs() for kind in (1, 2, 3, 4, "world")},
            "card": player_card().runs(), "pool": squad(22, pool=True).runs(), "pool held": squad(22, pool=True, assistant=False).runs(),
            **{f"squad{places}": squad(places).runs() for places in PLACES}, **{f"squad{places} held": squad(places, assistant=False).runs() for places in PLACES},
            **{f"bench{places}": bench(places).runs() for places in PLACES},
            "choose": choose().runs(), **{f"order{kicks}": choose(True, kicks).runs() for kicks in range(1, 12)},
            "team": team_card().runs(), "select": select().runs(), **{f"tactics{places}": tactics(places).runs() for places in PLACES},
            "fixtures": fixtures().runs(), **{f"results{int(banner)}{int(rolling)}": results(banner, rolling).runs() for banner in (False, True) for rolling in (False, True)},
            "opponents": countries("opponents").runs(), "news": news().runs(), "band": band(Sheet()).runs()[:BAND_ROWS],
            **{f"statistics{int(quick)}{int(motm)}{int(half)}": statistics(quick, motm, half, False).runs() for quick, motm in ((False, False), (False, True), (True, False))
               for half in (False, True)},
            **{f"menu {name}": match_menu(kind, side, stats).runs() for name, kind, side, stats in (("watch", "watch", 0, True), ("saved", "saved", None, True),
               *((f"{side}{int(stats)}", "play", side, stats) for side in (0, 1) for stats in (False, True)))},
            "places": {"news": NEWS_PAPERS, "menu": [MENU_NAMES, MENU_FORMATIONS, MENU_ELEVENS, MENU_CODE, MENU_LOCATION, MENU_REPLAYS],
                       "menu boxes": {"tactics": MENU_TACTICS, "players": MENU_PLAYERS, "tournament": MENU_TOURNAMENT, "stats": MENU_STATISTICS, "play": MENU_PLAY, "yes": MENU_YES, "no": MENU_NO},
                       "clock": {digit: [[row, col, glyph(code)] for row, col, code in clock(digit)] for digit in range(100)},
                       "statistics": [STATISTICS_NAMES, STATISTICS_COUNTS, STATISTICS_SCORERS, STATISTICS_INKS, STATISTICS_BARS, STATISTICS_MOTM, HALF_TIME, SCORER_ROWS, SCORER_MINUTE],
                       "matches": [LIST_FIRST, [MATCH_LIT_AT, MATCH_LIT_COLS], MATCH_HOME, MATCH_V, MATCH_AWAY, MATCH_KIND, MATCH_SAID, MATCH_TICK],
                       "fixtures": [FIXTURES_HINT, FIXTURES_HEAD], "results": [RESULTS_TITLE_AT, RESULTS_SPEED], "countries": [LIST_ROW, LIST_AT, LIST_COLS, [LIST_ORDER[False], LIST_ORDER[True]]], "select": [SELECT_PLAYER, SELECT_LEVEL, SELECT_RANK, SELECT_SHIRT, SELECT_NAME],
                       "team": [TEAM_VALUES, TEAM_SHIRTS, [TEAM_TACTIC_ROWS, TEAM_TACTIC_AT, TEAM_TACTIC_COLS], [TEAM_SKILLS, TEAM_BAR_AT, TEAM_BAR_COLS],
                                [TEAM_TRAITS, TEAM_TRAIT_AT, TEAM_TRAIT_COLS]], "bench": [BENCH_MODE, BENCH_LEFT], "choose": [ELEVEN_ROW, ORDER_ROW, ELEVEN_COUNTRY], "band": [BAND_NAMES, BAND_NAME_AT, BAND_SCORE_AT, BAND_KIND_AT, BAND_EVENTS_AT, BAND_EVENT_COLS], "card": [CARD_ROW, CARD_VALUES, CARD_MARKS, [CARD_SKILLS, CARD_SKILL_AT], [CARD_TACTICS, CARD_TACTIC_AT, CARD_TACTIC_COLS],
                                [CARD_TRAITS, CARD_TRAIT_AT, CARD_TRAIT_COLS]],
                       "strip": [STRIP_AT, STRIP_NAME, STRIP_CODE], "options": [DESK_OPTION_AT, DESK_OPTIONS], "banner": BANNER_AT,
                       **{f"banner{kind}": banner_places(kind) for kind in (1, "world")}}}
