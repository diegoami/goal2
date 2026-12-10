"""S04 Country and manager's name, and the country's twenty (read only).

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S04 and its mockup s04-country.html; T163, #537]
- The country card as the mockup draws it, with what today's browse page shows (goal2/desktop/launch.py over
  goal2/game/country_card.py): name, manager, status, skill, world and continental ranking (top not decoded),
  formation and its eleven role codes, strips, team tactics, player defaults, the bars and characteristics, and the
  first match. Fields the Python route has not decoded say so in `country_card.NOT_DECODED`'s words, as today.
- The country list in groups of 16: **↑↓** country, **←→** group of 16, **Ins** world or continental ranking,
  **Space** the country's twenty (`PlayersScreen`, read only). [confirmed: T156-R1 steps 3–5; E031 C13–C15b]
- The list is in the order of the ranking Ins selects (`ordered`): under *continental* each continent's 32 by their
  rank within it, Europe first (Denmark, Germany, Holland, Sweden…), under *world* the world ranks. It opens on
  *continental*, at Denmark. [confirmed: T156-R1 step 3 opens on Denmark, and step 5, two Downs later, shows Holland
  third with *continental* selected: docs/original-game/images/t156-005-country-holland.png; m244-team-info-2030
  shows *world* selected and the world order, Germany, Argentina, Italy…; #559]
- The card (`CountryCard`) is shared with S07 Team info (goal2/ui/s07_team_info.py), which shows it for any
  country of the open career. [designed: docs/design/ui-2026-11, S07 "the S04 card"; T164]
- **Enter** chooses the country and opens the name line on the same screen (14 characters at most, the original's
  name entry, 1771:09A0); **Enter** again starts the career, **Esc** aborts the name, then goes back to S03.
  [confirmed: T156-R1 steps 6–11]

The career is the model's: each previewed country is a private `DesktopModel.new_campaign` as today's Launch makes
it, and Start makes a fresh model with `new_campaign(country, start year)` and `rename_manager(name)`; the screen
copies no career rule. [designed: owner, 2026-11-03, #527, D2]

[designed: T328, #509] In the native window (`MainWindow.start_native`) S04 reads no template: the list, the ranks and
every card come from the vendored native new game (`goal2/game/native_new_game.py`, in an engine worker): two worlds
made as S04 opens, the second for the card of the first's chosen country; on the name's Enter the career is the new
game with the player's country and name at the same date and time, off the UI thread, as a `NativeSaveOwner`.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout

from goal2.desktop import data_setup
from goal2.desktop.model import DesktopModel
from goal2.game.country_card import NOT_DECODED, card as country_card
from goal2.game.identities import MANAGER_MAX
from goal2.ui import saves, theme
from goal2.ui.cell_parts import CellLineField, CellTableRow, key_values
from goal2.ui.cells import CellLabel, CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.country_parts import (CardRule, CellCharacteristics, CellFactsLine, CellLineBars, CellStripGlyphs,
                                     card_lines, decoded, framed)
from goal2.ui.screen import Screen
from goal2.ui.start_look import coloured_codes, refresh

GROUP = 16           # [confirmed: T156-R1 step 3; s04-country.html] the list shows 16 countries at a time
# [designed: T211b; docs/design/ui-2026-11/proposal/README.md] The cells of S04 and S07: 90 columns and the 25 rows between the title row
# and the two key rows. The card is 60 columns (34 and 25 with a cell between), the list at its right 29 (a country's 15 characters,
# or one of 14 and the mark "next opponent", with room for a rank of three digits): 60 + 1 + 29 = 90.
BODY_COLS, BODY_ROWS = theme.COLS, theme.ROWS - 3
# [designed: owner, 2026-11-28, #673; T251] S04 has no title bar: the corner block takes its row and the card starts
# under the block, as the original's country screen does. S07 keeps the bar and the shared 25 rows until its card is
# compressed to fit a block of its own.
COUNTRY_ROWS = theme.ROWS - 2
CARD_AT = 5   # [confirmed: country-select.png] the corner block's rows: the card starts under them
LIST_WIDTH = 390     # [designed: owner #598] the list's width in pixels on the screens not yet on the grid (the standalone friendly's, goal2/ui/friendly.py)
LIST_COLS, RANK_COLS = 29, 4
LIST_AT = BODY_COLS - LIST_COLS
PREVIEW_MS = 120     # [designed: T86, Launch's preview delay] the card follows the highlight after a pause
BROWSE_HINT = "Use ←→↑↓ to browse, then Enter to select"
NAME_NOTE = "Choose a country, then Enter to enter your name."
NAME_ACTIVE = "Type your name.\nEnter: start career\nEsc: choose country"  # [designed: owner playtest, #754]
# [confirmed: F008 DS:699A] a role code's line, by the code itself (goal2/desktop/country_card.py's table)
from goal2.desktop.country_card import CODE_LINE  # noqa: E402


def paths(target):
    """The files a new career starts from (data_setup.TEMPLATE_MANIFEST) and where it would be saved."""
    return (target.data / data_setup.TEMPLATE_NAME, target.goal_dat,
            target.saves / f"new-career{saves.SUFFIX}")


def new_career(target, country, start_year, name):
    """The career S04 starts: the model's own new campaign for the country and start year, under the manager's
    name. [designed: owner, 2026-11-03, #527, D2; T163] [designed: owner, 2026-12-04; T316] It starts with 22 places, the same
    twenty and two empty ones (docs/extended-squads.md); S08's *Size* control gives the ordinary twenty back."""
    template, data, save = paths(target)
    model = DesktopModel.open(template, data, save, country=country)
    model.new_campaign(country, start_year)
    model.resize_squad(22)
    model.rename_manager(name)
    return model


class Job:
    """[designed: T328] One piece of work on a thread of its own; `done(job)` runs on the UI thread once it ends."""
    POLL_MS = 50

    def __init__(self, parent, work, done):
        self.result = self.error = None
        self.finished = self.delivered = False
        self.done = done
        self.thread = threading.Thread(target=self._run, args=(work,), daemon=True)
        self.timer = QTimer(parent)
        self.timer.setInterval(self.POLL_MS)
        self.timer.timeout.connect(self._poll)
        self.timer.start()
        self.thread.start()

    def _run(self, work):
        try:
            self.result = work()
        except BaseException as exc:   # handed to `done` on the UI thread
            self.error = exc
        finally:
            self.finished = True

    def _poll(self):
        if self.finished and not self.delivered:
            self.delivered = True
            self.timer.stop()
            self.done(self)

    def wait(self):
        """End the work now (the UI waits) and deliver it."""
        self.thread.join()
        self._poll()
        return self


def native_countries(image):
    """[confirmed: 000E:715E, T170br `views.ranked_countries`; F023 the continent byte +0x2C] The list's rows from a
    native world, in `DesktopModel.countries()`'s shape: (number, name, world rank, continent, rank within it)."""
    from goal2.core import views
    memory = views.Memory(image)
    return [(row["country"], row["name"], row["world_rank"], memory.country(row["country"], 0x2C),
             row["continent_rank"]) for row in views.ranked_countries(image)]


def native_first_match(image, country):
    """[designed: T328, as `DesktopModel.summary()`'s `campaign: next`] The country's first coming fixture in a native
    world: the season and stage, the opponent and the kind."""
    from goal2.core import views
    from goal2.desktop.model import STAGES
    from goal2.game.native_new_game import season
    year, stage = season(image)
    rows = views.country_fixtures(image, country)
    if not rows:
        return f"{year} {STAGES.get(stage, '')}: Stage complete"
    row = rows[0]
    opponent = row["second_name"] if row["first"] == country else row["first_name"]
    kind = "Friendly" if row["kind"] == 1 else "Qualifier" if row["kind"] in (2, 5) else STAGES.get(stage, "Competitive")
    return f"{year} {STAGES.get(stage, '')}: {opponent} / {kind}"


def native_snapshot(image):
    """A read-only Team info view over a browser world, for the players screen (Space)."""
    from goal2.desktop.native_team_info import NativeTeamInfoView
    managed, = image.managed_countries()
    return NativeTeamInfoView(0, "", managed, None, (), (), image)


def averages(state, words=None):
    """[designed: T163] Legacy twenty-player mean retained for existing callers.

    [confirmed: F038; T198] The TEAM view consumes the delivered XI aggregate,
    including its original seed/divisor and availability rules. Holland's28
    happens to agree with this helper; Denmark's original29 differs from28 here.
    This helper is not an original TEAM-panel oracle and supplies no displayed value.
    """
    words = list(state.managed_squad) if words is None else list(words)
    records = [state.players[word] for word in words]
    values = {"age": [r[1] for r in records], "caps": [r[8] | r[9] << 8 for r in records]}
    return {key: sum(v) // len(v) for key, v in values.items()}


def ordered(countries, continental):
    """The countries in the list's order: under `continental` by continent (Europe, America, Africa, Asia) and their
    rank within it, else by world rank. `countries` are `DesktopModel.countries()` rows (number, name, world,
    continent, rank within it). [confirmed: t156-005-country-holland.png, m244-team-info-2030.png; #559]"""
    key = (lambda c: (c[3], c[4], c[0])) if continental else (lambda c: (c[2], c[0]))
    return sorted(countries, key=key)


class CountryCard(Cells):
    """The country card, S04's and S07's, on the 16 x 32 grid [designed: owner, 2026-11-08, #667; T211b; docs/design/ui-2026-11/
    proposal/README.md]: two columns of frames (a rule with its lowercase label), a cell apart, a row between a column's frames. At
    the left, 34 cells: the team (its name, status, manager, skill, formation and strips), the skills, the performance (only with
    `match_context`) and the team tactics; at the right, 25: the ranking now and top, the eleven's role codes, the characteristics
    with the original XI's average caps and age, and the player defaults. The same names as the card it replaces (`name`, `team`,
    `ranks`, `shape`, `strip_view`, `role_codes`, `skills`, `performance`, `performance_heading`, `tactics`, `defaults`, `averages`,
    `characteristics`, `first`, `set_card`); S04's first match is a line across the page, so its label is the screen's. S04's card is
    never in a match context. S07 has the same 21 rows and closes the gaps between its left panels to fit performance.
    [designed: s04-country.html, s07-team-info.html; T163, T164; T211b; T253]"""
    LEFT, GAP, RIGHT = 34, 1, 25
    COLS = LEFT + GAP + RIGHT
    ROWS = 21                  # the right column's 21 rows, with a row between its frames (the left's are 18)
    RIGHT_AT = LEFT + GAP

    def __init__(self, chooser=False, *, match_context=False, family=None, rows=ROWS, compact=False):
        if type(match_context) is not bool:
            raise ValueError("match_context must be a boolean")
        super().__init__(self.COLS, rows, "countryCard")
        self.match_context = match_context
        self.family = family or theme.FONT_FAMILY
        self.chooser = chooser
        self.first = None   # S04's first match, over the page: its label is the screen's (`CountryScreen.first`)
        left, right = self.LEFT, self.RIGHT
        # The team: its name, then status, manager, skill, formation and the strips. [designed: s04-country.html]
        team, inner = framed("team", left, 6)
        self.name = inner.text("", "h1", 0, 0, left)
        self.team, self.shape = {}, {}
        for row, (store, key) in enumerate((("team", "status"), ("team", "manager"), ("shape", "skill"),
                                            ("shape", "formation"), ("shape", "strips")), 1):
            caption = inner.text(key, "cardLabel", 0, row, 9)
            value = CellStripGlyphs(self.family) if key == "strips" else CellLabel("", "value")
            inner.put(value, 10, row, left - 10)
            value.caption = caption
            getattr(self, store)[key] = value
        self.strip_view = self.shape["strips"]
        self.shape["formation"].setTextFormat(Qt.TextFormat.RichText)
        self.put(team, 0, 0, left, 7)
        panel_gap = 0 if compact else 1
        skills_at = 7 + panel_gap
        self.performance_at = skills_at + 5 + panel_gap
        self.performance_span = 5 + panel_gap
        skills, inner = framed("skills", left, 4)
        self.skills = CellLineBars()
        inner.put(self.skills, 0, 0, left, 4)
        self.put(skills, 0, skills_at, left, 5)
        self.performance_heading, inner = framed("performance", left, 4)
        self.performance = CellLineBars()
        inner.put(self.performance, 0, 0, left, 4)
        self.put(self.performance_heading, 0, self.performance_at, left, 5)
        self.performance_heading.hide()
        self.tactics_frame, inner = framed("team tactics", left, 3)
        tactic_rows, self.tactics = key_values((("defence system", "defence system"), ("protection", "protection"),
                                                ("offside", "offside")), left, 14)
        inner.put(tactic_rows, 0, 0, left, 3)
        self.put(self.tactics_frame, 0, self.performance_at, left, 4)
        # The ranking now and at the top, and the eleven's role codes. [designed: s04-country.html]
        ranking, inner = framed("ranking", right, 3)
        inner.text("now", "sub", 8, 0, 7)
        inner.text("top", "sub", 16, 0, 7)
        self.ranks = {}
        for row, (key, caption) in enumerate((("world", "world"), ("continental", "")), 1):   # the continent's name is set with the card
            caption_label = inner.text(caption, "cardLabel", 0, row, 7)
            for column, name in ((8, key), (16, "top_" + key)):
                value = CellLabel("", "value")
                inner.put(value, column, row, 7)
                value.caption = caption_label
                self.ranks[name] = value
        self.put(ranking, self.RIGHT_AT, 0, right, 4)
        eleven, inner = framed("line-up", right, 1)
        self.role_codes = inner.text("", "value", 0, 0, right)
        self.role_codes.setTextFormat(Qt.TextFormat.RichText)
        self.put(eleven, self.RIGHT_AT, 5, right, 2)
        # The characteristics, with the original XI's caps and age, and the player defaults. [designed: s04-country.html]
        traits, inner = framed("characteristics", right, 5)
        self.averages = CellFactsLine(right)
        inner.put(self.averages, 0, 0, right, 1)
        self.characteristics = CellCharacteristics()
        inner.put(self.characteristics, 0, 1, right, 4)
        self.put(traits, self.RIGHT_AT, 8, right, 6)
        defaults, inner = framed("player defaults", right, 5)
        default_rows, self.defaults = key_values((("positioning", "positioning"), ("possession", "possession"),
                                                  ("passing", "passing"), ("tackling", "tackling"),
                                                  ("marking", "marking")), right, 11)
        inner.put(default_rows, 0, 0, right, 5)
        self.put(defaults, self.RIGHT_AT, 15, right, 6)

    def set_card(self, c, average=None, first=None):
        """Show decoded card fields. `average` remains accepted for existing callers; original numbers take precedence. `first`,
        S04's first match, is written to the `first` label the screen has put across the top of the page (the card has no room for
        it: 62 characters on a row of 60 cells), if there is one."""
        if first is not None and self.first is not None:
            self.first.setText("first: " + first)
        self.name.setText(c["name"])
        # [confirmed: F036–F038; T198] Consume original panels; the old twenty
        # mean is not the TEAM number. Browser context cannot inherit match flags.
        self.skills.set_panel(c["team_skills"])
        performance = c["performance"] if self.match_context else None
        self.performance.set_panel(performance)
        self.performance_heading.setVisible(performance is not None)
        # [designed: T211b, T253] The tactics follow whichever panel is visible above them.
        if self.tactics_frame is not None:
            tactics_at = self.performance_at + (self.performance_span if performance is not None else 0)
            self.move(self.tactics_frame, 0, tactics_at, self.LEFT, 4)
        traits = c["characteristics"]
        self.averages.set({n["field"]: n["text"] for n in traits["numbers"]}, theme.VALUE)
        self.characteristics.set_panel(traits)
        self.team["status"].setText(c.get("status", NOT_DECODED))
        self.team["manager"].setText(c["manager"] or "")
        self.ranks["world"].setText(str(c["world"]))
        self.ranks["continental"].caption.setText(c["continent"])
        self.ranks["continental"].setText(str(c["continental"]))
        self.ranks["top_world"].setText(str(c["top_world"]) if "top_world" in c else NOT_DECODED)
        self.ranks["top_continental"].setText(str(c["top_continental"]) if "top_continental" in c else NOT_DECODED)
        self.shape["formation"].setText(c["formation"])
        self.role_codes.setText(coloured_codes((code, CODE_LINE.get(code, "unknown")) for code in c["eleven"]))
        self.shape["skill"].setText(c.get("skill", NOT_DECODED) or "")
        if "strips" in c:
            self.strip_view.set_strips(c["strips"])
        else:
            self.strip_view.set_unknown()
        for widget in (*self.team.values(), *self.ranks.values(), *self.shape.values()):
            if widget is not self.strip_view:
                decoded(widget, widget.text())
        for values, pairs in ((self.tactics, c["team_tactics"]), (self.defaults, c["player_defaults"])):
            for key, value in pairs:
                values[key].setText(value)
        refresh(self)


class RuledCountryCard(CountryCard):
    """[confirmed: m244-team-info-2030.png, country-select.png] The country card as the original draws it: one ruled
    panel, a fine frame round it and a rule down its middle. The left half has the team (its name, status, manager and
    skill), the ranking now and top beside the formation and strips, the skills and, in a match, the performance; the
    right half has the tactics: the team tactics and the player defaults, then the characteristics with the average caps
    and age. Each section is a rule with its heading on it, at the left on the left half and at the right on the right
    half; a right-hand line joins its label to its value by a rule, and a bar's label to its bar.
    [designed: owner, 2026-12-02, #862; T295] The left half is 33 cells, the rule a cell and the right half 26: the
    original's 34 and 27 less the frame's own cells, so the card keeps S04's and S07's 60 by 21 and the list its cell
    apart. The eleven's role codes (a rebuild's line, T211b) keep their own section under the ranking. The same names
    as `CountryCard`; `tactics_frame` is None, as the tactics never move."""
    LEFT, GAP, RIGHT = 33, 1, 26
    COLS = LEFT + GAP + RIGHT
    RIGHT_AT = LEFT + GAP
    SUB_AT = 16                # the left half's second column: status, skill, formation, strips

    def __init__(self, chooser=False, *, match_context=False, family=None, rows=CountryCard.ROWS, compact=False):
        if type(match_context) is not bool:
            raise ValueError("match_context must be a boolean")
        Cells.__init__(self, self.COLS, rows, "countryCard")
        from goal2.ui.frame import PanelOutline
        self.match_context = match_context
        self.family = family or theme.FONT_FAMILY
        self.chooser = chooser
        self.first = None
        self.tactics_frame = None
        left, right, sub = self.LEFT, self.RIGHT, self.SUB_AT

        def rule(label, row, *, at=0, cols=left, right_side=False):
            widget = CardRule(label, right=right_side)
            self.put(widget, at, row, cols)
            return widget

        # The left half: the team.
        self.headings = {"team": rule("team", 0)}
        self.name = self.text("", "h1", 0, 1, sub - 1)
        self.team, self.shape = {}, {}
        for row, (store, key) in ((1, ("team", "status")), (3, ("shape", "skill"))):
            caption = self.text(key, "cardLabel", sub, row, len(key))
            value = CellLabel("", "value")
            self.put(value, sub + len(key) + 1, row, left - sub - len(key) - 1)
            value.caption = caption
            getattr(self, store)[key] = value
        self.headings["manager"] = rule("manager", 2)
        manager = CellLabel("", "value")
        self.put(manager, 0, 3, sub - 1)
        manager.caption = self.headings["manager"]
        self.team["manager"] = manager
        # The ranking now and top, and beside it, past a rule, the formation and the strips.
        self.headings["ranking"] = rule("ranking now top", 4)
        self.ranks = {}
        for row, (key, caption) in ((5, ("world", "World")), (6, ("continental", ""))):
            caption_label = self.text(caption, "cardLabel", 0, row, 7)
            for column, name in ((7, key), (11, "top_" + key)):
                value = CellLabel("", "value")
                value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.put(value, column, row, 3)
                value.caption = caption_label
                self.ranks[name] = value
        for row, key in ((5, "formation"), (6, "strips")):
            caption = self.text(key, "cardLabel", sub, row, 9)
            value = CellStripGlyphs(self.family) if key == "strips" else CellLabel("", "value")
            self.put(value, sub + 10, row, left - sub - 10)
            value.caption = caption
            self.shape[key] = value
        self.strip_view = self.shape["strips"]
        self.shape["formation"].setTextFormat(Qt.TextFormat.RichText)
        self.headings["line-up"] = rule("line-up", 7)
        self.role_codes = self.text("", "value", 0, 8, left)
        self.role_codes.setTextFormat(Qt.TextFormat.RichText)
        self.headings["skills"] = rule("skills", 9)
        self.skills = CellLineBars(tight=True)
        self.put(self.skills, 0, 10, left, 4)
        self.performance_heading = Cells(left, 5, "performance")
        self.performance_heading.put(CardRule("performance"), 0, 0, left)
        self.performance = CellLineBars(tight=True)
        self.performance_heading.put(self.performance, 0, 1, left, 4)
        self.put(self.performance_heading, 0, 14, left, 5)
        self.performance_heading.hide()
        # The right half: the tactics, the team tactics, the player defaults and the characteristics.
        at = self.RIGHT_AT
        self.headings["tactics"] = rule("tactics", 0, at=at, cols=right, right_side=True)
        self.headings["team tactics"] = rule("team tactics", 1, at=at, cols=right, right_side=True)
        tactic_rows, self.tactics = card_lines((("defence system", "defence system"), ("protection", "protection"),
                                                ("offside", "offside")), right)
        self.put(tactic_rows, at, 2, right, 3)
        self.headings["player defaults"] = rule("player defaults", 5, at=at, cols=right, right_side=True)
        default_rows, self.defaults = card_lines((("positioning", "positioning"), ("possession", "possession"),
                                                  ("passing", "passing"), ("tackling", "tackling"),
                                                  ("marking", "marking")), right)
        self.put(default_rows, at, 6, right, 5)
        self.headings["characteristics"] = rule("characteristics", 11, at=at, cols=right, right_side=True)
        self.averages = CellFactsLine(right)
        self.put(self.averages, at, 12, right, 1)
        self.characteristics = CellCharacteristics()
        self.put(self.characteristics, at, 13, self.characteristics.cols, 4)
        # The frame round the card and the rule down its middle, under the headings' rules.
        def outline():
            width, height = self.width() - 1, self.height() - 1
            middle = self.findChild(CardRule).height() // 2 if self.findChild(CardRule) else 0
            x = round((self.LEFT + 0.5) * width / self.COLS)
            return ((0, middle, 0, height), (width, middle, width, height), (0, height, width, height),
                    (x, middle, x, height))

        self.outline = PanelOutline(self, outline)
        self.grid.addWidget(self.outline)

    def set_card(self, c, average=None, first=None):
        """`CountryCard.set_card`; [designed: T296] a rank the route has not decoded reads `?` in the ranking's
        three-cell columns, where the original always prints a number (`unknown` elsewhere on the card)."""
        super().set_card(c, average, first)
        for value in self.ranks.values():
            if value.text() == "unknown":
                value.setText("?")


class CountryScreen(Screen):
    GRID = True   # [designed: T211b] laid out on the 16 x 32 grid, no card
    title = "new game · step 2 of 3 · country and name"
    pre_game = True
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673; T251] the corner block names the screen

    def __init__(self, window, start_year):
        super().__init__(window)
        self.start_year = start_year
        self.target = window.target
        # [designed: T328] the native window's S04 starts a native career; the old window's, a template one
        self.native = getattr(window, "open_native_save", None) is not None
        self.career_job = None
        if self.native:
            self._open_native()
        else:
            template, data, save = paths(self.target)
            self.browser = DesktopModel.open(template, data, save, country=1)   # private: never published
            self.countries = self.browser.countries()   # (number, name, world, continent, rank within it)
        self.continental = True   # [confirmed: T156-R1 steps 3-5] the browser opens on continental, at Denmark
        self.order = ordered(self.countries, self.continental)
        self.index = 0
        self.naming = False
        self.previewed = None
        self.card = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(PREVIEW_MS)
        self.timer.timeout.connect(self.preview)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((), "country", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_Left,), "", lambda: self.group(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.group(1), captions=("→",), shown=False)
        self.bind((), "group of 16", None, captions=("←", "→"))
        self.bind((Qt.Key.Key_Insert,), "world / continental rank", self.toggle_rank)
        self.bind((Qt.Key.Key_Space,), "players", self.players)
        self.country_keys=[b for b in self.bindings if b.text in ("country","group of 16","world / continental rank","players")]
        self.erase_key=self.bind((Qt.Key.Key_Backspace,),"erase",self.erase_name,captions=("Backspace",),shown=False)
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self._build()
        self.set_enter("", self.press_enter_key)
        self.preview()
        self._show()

    def _open_native(self):
        """[designed: T328] The clock, read once, and the browser's two worlds, made in one engine worker while S03's
        "preparing the 128 countries" line is up, as the template mode's model is."""
        from goal2.game import engine_tables, native_new_game
        self.browser = None
        self.tables = engine_tables.load()
        self.clock = native_new_game.clock(self.start_year)
        try:
            self.worlds = native_new_game.worlds(self.target.goal_dat, self.clock, self.tables)
        except (OSError, RuntimeError) as exc:
            raise ValueError(f"Cannot prepare the countries: {exc}") from exc
        self.countries = native_countries(self.worlds[0])

    def native_world(self, number):
        """The world whose card of `number` is its card before the choice."""
        from goal2.game import native_new_game
        return native_new_game.browser_world(self.worlds, number)

    # The screen.
    def _build(self):
        """[designed: owner, 2026-11-08, #667; T211b; docs/design/ui-2026-11/proposal/README.md] The 90 x 25 cells between the title row
        and the key rows: the prompt, the level of difficulty and the first match across the top; under them the card (60 x 21: its two
        columns of frames) at the left and at the right the sixteen countries in a frame, with the manager's name in a frame under
        them."""
        body = Cells(BODY_COLS, COUNTRY_ROWS, "countryBody")
        self.body_layout.addWidget(body, 1)
        self.area = body
        # [confirmed: country-select.png] the corner block at the page's top left, the prompt and the level beside it,
        # the card under them and the country list down the right-hand side.
        self.corner = CornerBlock()
        body.put(self.corner, 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        # The prompt grows to `Player 1 · type your manager's name` (35 cells) once a country is chosen.
        self.prompt = body.text("Player 1 · choose your country", "sub", 13, 0, 35)
        body.text("level of difficulty", "sub", 48, 0)
        body.put(CellLabel(NOT_DECODED, "undecoded"), 68, 0, len(NOT_DECODED))
        self.first = body.text("", "sub", 13, 1, BODY_COLS - 13)
        # [designed: #679, T271] The browse cue fits above the card without moving the name field or list.
        self.browse_hint = FittedCellLabel(BROWSE_HINT, "hint")
        self.browse_hint.setStyleSheet(f"color: {theme.KEY_HINT};")
        body.put(self.browse_hint, 13, 2, 47)
        # [designed: #679, T275] The compact rank cue leaves the full list and name panel below it.
        self.rank_hint = FittedCellLabel("Ins swaps world/continental", "hint")
        self.rank_hint.setStyleSheet(f"color: {theme.KEY_HINT};")
        self.rank_hint.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter)
        body.put(self.rank_hint, LIST_AT, 2, LIST_COLS)
        # [confirmed: country-select.png; designed: owner, 2026-12-02, #862; T296] the original's ruled card, as S07's
        self.card_view = RuledCountryCard(chooser=True, family=self.window_.family)
        self.card_view.first = self.first
        for name in ("name", "team", "ranks", "shape", "skills", "performance", "tactics", "defaults", "averages",
                     "characteristics"):
            setattr(self, name, getattr(self.card_view, name))
        body.put(self.card_view, 0, CARD_AT, CountryCard.COLS, CountryCard.ROWS)
        self.countries_frame, inner = framed("continental rank", LIST_COLS, GROUP + 1)
        self.list_heading = self.countries_frame.rule
        self.rows = []
        for i in range(GROUP):
            row = CellTableRow(i, (LIST_COLS - RANK_COLS, RANK_COLS), (None, Qt.AlignmentFlag.AlignRight))
            row.chosen.connect(self.click_row)
            inner.put(row, 0, i, LIST_COLS)
            self.rows.append(row)
        self.group_note = CellPara("", "sub")   # "16 of 128 · ←→ next group": 25 characters, a row
        inner.put(self.group_note, 0, GROUP, LIST_COLS)
        list_at, list_rows = 3, GROUP + 2
        body.put(self.countries_frame, LIST_AT, list_at, LIST_COLS, list_rows)
        # The manager's name under the list: the line (open once a country is chosen) and what it says.
        name_frame, inner = framed("manager's name", LIST_COLS, 4)
        self.name_frame = name_frame
        self.field = CellLineField(MANAGER_MAX, count=True, on_click=self.focus_name)
        inner.put(self.field, 0, 0, LIST_COLS)
        self.name_note = CellPara(NAME_NOTE, "sub")
        inner.put(self.name_note, 0, 1, LIST_COLS, 3)
        body.put(name_frame, LIST_AT, list_at + list_rows, LIST_COLS, 5)

    def _show(self):
        number, name, world, continent, within = self.order[self.index]
        start = self.index // GROUP * GROUP
        self.countries_frame.set_label("continental rank" if self.continental else "world rank")
        for i, row in enumerate(self.rows):
            n, country_name, w, _, inside = self.order[start + i]
            row.set_cells([country_name, str(inside if self.continental else w)])
            row.set_on(start + i == self.index)
        self.group_note.setText(f"{start + GROUP} of {len(self.order)} · ←→ next group")
        self._show_card()
        self.prompt.setText("Player 1 · type your manager's name" if self.naming else "Player 1 · choose your country")
        self.browse_hint.setVisible(not self.naming)
        self.rank_hint.setVisible(not self.naming)
        self.name_frame.set_label("type your name" if self.naming else "manager's name")
        for binding in self.country_keys:binding.shown=not self.naming
        self.erase_key.shown=self.naming
        next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys).text="cancel name" if self.naming else "back"
        self.prompt.setStyleSheet("color: "+(theme.VALUE if self.naming else theme.TEXT_NORMAL)+";")
        self._refresh_bar()
        if self.naming:
            self.set_enter("Start the career", self.press_enter_key)
        else:
            self.set_enter(f"Choose {name}", self.press_enter_key)

    def _show_card(self):
        if self.card is not None:
            self.card_view.set_card(self.card, self.average, self.first_match)

    def preview(self):
        """The highlighted country's card, from a private new campaign of the model, as today's Launch."""
        self.timer.stop()
        number = self.order[self.index][0]
        if self.previewed == number:
            return
        if self.native:
            from goal2.desktop.native_team_info import read_card
            image = self.native_world(number)
            self.card = read_card(image, number)
            self.first_match = native_first_match(image, number)
            self.average = None
            self.previewed = number
            self._show_card()
            return
        self.browser.new_campaign(number, self.start_year)
        self.card = country_card(self.browser.state, number, self.browser.goaldat)
        summary = self.browser.summary()
        self.first_match = f"{summary['campaign']}: {summary['next']}"
        self.average = averages(self.browser.state)
        self.previewed = number
        self._show_card()

    def settle(self):
        """The card for the highlighted country now (the preview's pause skipped)."""
        self.preview()

    def chosen(self):
        """(number, name) of the highlighted country."""
        return self.order[self.index][:2]

    def visible_names(self):
        return [row.cells[0].text() for row in self.rows]

    def visible_ranks(self):
        return [row.cells[1].text() for row in self.rows]

    # The keys.
    def move(self, step):
        if not self.naming:
            self.index = max(0, min(self.index + step, len(self.order) - 1))
            self.timer.start()
            self._show()

    def group(self, step):
        if not self.naming:
            groups = len(self.order) // GROUP
            group = max(0, min(self.index // GROUP + step, groups - 1))
            self.index = group * GROUP + self.index % GROUP
            self.timer.start()
            self._show()

    def click_row(self, i):
        """A click on a country highlights it, as ↑↓ do."""
        if not self.naming:
            self.index = self.index // GROUP * GROUP + i
            self.timer.start()
            self._show()

    def toggle_rank(self):
        """Ins: the other ranking; the list takes its order and the highlight stays on the same country."""
        if not self.naming:
            number = self.order[self.index][0]
            self.continental = not self.continental
            self.order = ordered(self.countries, self.continental)
            self.index = next(i for i, c in enumerate(self.order) if c[0] == number)
            self._show()

    def players(self):
        if self.naming:
            return None
        self.settle()
        if self.native:
            number, name = self.order[self.index][:2]
            snapshot = native_snapshot(self.native_world(number))
            return self.window_.push(NativePlayersScreen(self.window_, snapshot, name, country=number))
        return self.window_.push(PlayersScreen(self.window_, self.browser, self.order[self.index][1]))

    def type_text(self, key, text) -> bool:
        """On the name line, printable characters and Backspace edit the name; nothing else moves."""
        if self.career_job is not None:
            return True
        if not self.naming:
            return False
        if key == Qt.Key.Key_Backspace:
            self.erase_name()
            return True
        if text and len(text) == 1 and text.isprintable():
            self.field.type(text)
            self._note(NAME_ACTIVE)
            return True
        return False

    def press_enter_key(self):
        """Enter: choose the country and open the name line; on the name line, start the career."""
        if self.career_job is not None:
            return None
        self.settle()
        if not self.naming:
            self.naming = True
            self.field.set_active(True)
            self._note(NAME_ACTIVE)
            self.window_.setFocus()
            self._show()
            return None
        return self.start()

    def erase_name(self):
        """[designed: owner playtest, #754] Keyboard and clickable key hint erase through one action."""
        if self.naming:
            self.field.backspace()
            self._note(NAME_ACTIVE)

    def focus_name(self):
        """[designed: owner playtest, #754] A field click activates/focuses typing, never submits an active name."""
        if not self.naming:return self.press_enter_key()
        self.window_.setFocus()

    def start(self):
        name = self.field.text.strip()
        if not name:
            self._note("Type the manager's name.\nEnter: start · Esc: cancel\n14 characters maximum", error=True)
            return None
        number = self.order[self.index][0]
        if self.native:
            return self._start_native(number, name)
        try:
            model = new_career(self.target, number, self.start_year, name)
        except ValueError as exc:
            self._note(str(exc), error=True)
            return None
        return self.window_.open_career(model)

    def _start_native(self, number, name):
        """[designed: T328] The native new game with the player's country and name at S04's clock, off the UI thread;
        the desk opens when it is ready."""
        from goal2.game import native_new_game
        self._note("Hang on a tick: starting the career…")
        self.career_job = Job(self, lambda: native_new_game.new_game(self.target.goal_dat, self.clock, number, name),
                              self._career_ready)
        return None

    def _career_ready(self, job):
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season_publication import SeasonCampaign
        self.career_job = None
        if job.error is not None:
            if not isinstance(job.error, (ValueError, OSError, RuntimeError)):
                raise job.error
            self._note(str(job.error), error=True)
            return None
        if self.window_.current() is not self:
            return None
        return self.window_.open_career(NativeSaveOwner(SeasonCampaign(job.result)))

    def wait(self):
        """[designed: T328] Wait for a native career being started (tests and a closing window)."""
        if self.career_job is not None:
            self.career_job.wait()

    def _note(self, text, error=False):
        self.name_note.setText(text)
        self.name_note.setObjectName("error" if error else "sub")
        refresh(self.name_note)

    def escape(self):
        """Esc aborts the name and keeps the country list; Esc again goes back to S03."""
        if self.career_job is not None:
            return
        if self.naming:
            self.naming = False
            self.field.set_text("")
            self.field.set_active(False)
            self._note(NAME_NOTE)
            self._show()
            return
        self.window_.pop()


class PlayersScreen(Screen):
    """The country's twenty, read only: S08's cell card (goal2/ui/cell_parts.py `GridCard`, bars without numbers
    [designed: owner, 2026-10-21, T99], with performance and cards) beside its strip of the twenty.
    [confirmed: T156-R1 step 4, Space in the country browser; designed: S04 "the S08 card, read only"; T163 6a]"""
    GRID = True   # [designed: owner, #667; T214]
    shows_title_bar = False   # [designed: #673, T284] The corner and stencil identify the page.
    title = "new game · step 2 of 3 · players"
    pre_game = True

    def __init__(self, window, browser, country_name, country=None):
        super().__init__(window)
        self.cards, self.eleven = self._read_cards(browser, country)
        self.index = 0
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((), "player", None, captions=("↑", "↓"))
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self.heading = country_name
        self._build_players()
        self._show()

    @staticmethod
    def _read_cards(browser, country):
        from goal2.game.player_card import card
        from goal2.ui.squad_card import squad_rows
        if country is None or country == browser.state.managed_country:
            rows, eleven = squad_rows(browser)
            words = [row["id"] for row in rows]
        else:
            # [confirmed: F008 squad list, F024] another country's twenty from its record, slots 1..11 its eleven
            # [designed: T164, S07's Space]
            words, eleven = country_card(browser.state, country, browser.goaldat)["players"], 11
        return [card(browser.state, word, browser.goaldat) for word in words], eleven

    def _build_players(self):
        """[confirmed: M244-G4C-05 step 4] The Players title and cue sit above the card, beside the roster."""
        from goal2.ui.cell_parts import GridCard, GridStrip
        from goal2.ui.squad_card import colour
        from goal2.ui.stencil import StencilTitle
        body = Cells(BODY_COLS, COUNTRY_ROWS, "playersBody")
        self.body_layout.addWidget(body, 1)
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        title_at = CornerBlock.COLS + 4
        body.put(StencilTitle("Players", rows=3), title_at, 1, GridCard.COLS - title_at, CornerBlock.ROWS - 1)
        hint = FittedCellLabel("Use ↑↓ to find", "hint")
        colour(hint, theme.KEY_HINT)
        body.put(hint, title_at + 7, 0, 20)
        self.card = GridCard()
        body.put(self.card, 0, CornerBlock.ROWS, GridCard.COLS, GridCard.ROWS)
        strip_at = GridCard.COLS + 1
        self.strip = GridStrip(cols=BODY_COLS - strip_at)
        self.strip.chosen.connect(self.pick)
        body.put(self.strip, strip_at, 0, self.strip.cols, 22)

    def _show(self):
        c = self.cards[self.index]
        self.card.set_card(c)
        self.strip.show_rows(self.heading, [(c["role"], c["line"], c["full_name"]) for c in self.cards],
                             self.index, gap=self.eleven == 11)

    @property
    def player_name(self):
        return self.card.name

    def move(self, step):
        self.index = max(0, min(self.index + step, len(self.cards) - 1))
        self._show()

    def pick(self, i):
        self.index = i
        self._show()


class NativePlayersScreen(PlayersScreen):
    """[designed: T328] Space in the native S04: the country's stored twenty from the browser's world, read only."""
    GRID = True   # [designed: owner, #667; T214] as PlayersScreen

    @staticmethod
    def _read_cards(snapshot, country):
        return snapshot.players(country), 11
