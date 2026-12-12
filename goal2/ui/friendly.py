"""A standalone friendly between any two countries, outside a career: a GOAL2 ADDITION, from S02.

[designed: owner, §6 item 18 (docs/design/ui-2026-11, 2026-11-03); T177, #557] The original has no friendly outside a
career; today's window has *Other games > New standalone friendly* (docs/desktop-management.md,
`DesktopModel.new_friendly`), and the owner kept it. **F** on S02 opens this screen.

- **The choice.** One list of the 128 countries in groups of 16, in world-ranking order, as S04's list under *world*
  (`s04_country.ordered`): **↑↓** country, **←→** group of 16, **Enter** chooses your country, then the opponent, and
  kicks off; **Esc** steps back (the opponent, then your country, then S02). The same country cannot play itself. A
  click on a country highlights it, a click on the highlighted one is Enter. [designed: T177, S04's keys]
- **The match** [designed: owner, 2026-12-11, #509 gap 3; T332]: a private native new game with your country chosen
  (`native_new_game.new_game`, no template), with the original's suggested captain as the desk's *play next game* sets
  it (`s17_pitch.suggested_captain`, T143's rule); then S17 plays it watched through the native friendly's bridge
  (`native_friendly_jobs.NativeFriendlyJobs`), on S17's controller (`s17_pitch.MatchController`), your country first
  (the home side, light red). The engine's fixture index is the new game's fixture cursor (`Image.fixture_index`), so
  no index is invented (`native_friendly`).
- **The list** [designed: T332]: one native new game, `native_new_game.BROWSE[0]` chosen, made as the screen opens,
  gives the countries and their world ranks (`s04_country.native_countries`); every career and friendly starts at the
  clock of a new game, the PC clock's year as S03's default (`s03_new_game.start_year`).
- **No match day** [designed: T167's merge]: the friendly has no S14, S15, S16 or S20 (no round, no career). Its own
  bridge plays it with S17's controller; at each stop it plays on with the computer's answer (a set piece's taker
  gets no key, so the original's pick stands, F030; half time plays on), and the bridge closes when the match ends.
- **Back to S02** at full time (or on a cancel), with the result line on S02. Nothing is saved: the model is never
  the window's career (`window.career`), so no save question follows, and nothing calls a save.
"""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.desktop.model import DesktopModel
from goal2.ui.s04_country import GROUP, native_countries, ordered
from goal2.ui.screen import Screen, set_para

ADDITION = "GOAL2 ADDITION · STANDALONE FRIENDLY"
NOTE = ("A friendly between any two countries, outside a career; nothing is saved. It plays on the pitch as your own "
        "matches do, and returns to the start screen with the result.")
STEPS = ("Choose your country", "Choose the opponent")


def standalone_fixture(model, opponent):
    """The friendly's fixture for S17's controller: your country first, the opponent, the new game's fixture cursor,
    a friendly (kind 1). [designed: T177, T332]"""
    from goal2.engine.original_match import Image
    index = Image.from_memory_component(model.state.mem).fixture_index()
    return SimpleNamespace(side_a=model.state.managed_country, side_b=opponent, fixture_id=f"original:{index}", kind=1)


def friendly_clock():
    """The clock a friendly's new games start from: the PC clock's year, as S03's default. [designed: T332]"""
    from goal2.game import native_new_game
    from goal2.ui.s03_new_game import clock_year, start_year
    return native_new_game.clock(start_year(clock_year()))


def goal_dat(target):
    from goal2.data.goaldat import load
    return load(target.goal_dat.read_bytes())


def new_friendly(target, country, at):
    """The private model of a standalone friendly for `country`: a native new game at `at` with `country` chosen, its
    records the model's state, with the original's suggested captain, as the desk's *play next game* sets it; the
    engine gets the new game itself (`native_friendly.document`). Its save path is never written. [designed: T332]"""
    from goal2.engine.original_match import Image
    from goal2.game import engine_tables, native_friendly, native_new_game
    from goal2.ui.s17_pitch import suggested_captain
    try:
        state = native_new_game.new_game(target.goal_dat, at, country)
    except RuntimeError as exc:
        raise ValueError(str(exc)) from exc
    view = native_friendly.game_state(Image.from_state(state, engine_tables.load()), country)
    captain = suggested_captain(view) or 0
    model = DesktopModel(goal_dat(target), native_friendly.document(state, country, captain),
                         target.saves / "standalone-friendly")
    model.state = view
    model.mark_saved()
    return model


def friendly_countries(target, at):
    """The list's rows: a native new game at `at`, `BROWSE[0]` chosen, as S04's browser world. [designed: T332]"""
    from goal2.engine.original_match import Image
    from goal2.game import engine_tables, native_new_game
    try:
        state = native_new_game.new_games(target.goal_dat, at, [(native_new_game.BROWSE[0], "")])[0]
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Cannot prepare the countries: {exc}") from exc
    return native_countries(Image.from_state(state, engine_tables.load()))


def friendly_kits(model, yours, opponent):
    """The kits, by the original's rule (`kits.compute`), from the new game's own memory. [designed: T332]"""
    from goal2.engine.original_match import Image
    from goal2.ui.kits import compute
    image = Image.from_memory_component(model.state.mem)
    return compute(lambda off: image.rd(off, 1), yours, opponent)


def result_line(model, outcome):
    """'Albania 0 — 2 Portugal', from the outcome's own score, your country first. [designed: T332]"""
    names = model.goaldat.country_names
    result = outcome.result
    first, second, score = result["first"], result["second"], result["score"]
    return f"{names[first]} {score[0]} — {score[1]} {names[second]}"


class FriendlyScreen(Screen):
    GRID = True   # [designed: owner, #667; T214]
    title = "standalone friendly"
    pre_game = True
    shows_title_bar = False   # [designed: #673, T290] the corner and the addition tag name the page

    def __init__(self, window):
        super().__init__(window)
        self.target = window.target
        self.clock = friendly_clock()
        self.goaldat = goal_dat(self.target)
        self.order = ordered(friendly_countries(self.target, self.clock), False)   # the names and ranks only
        self.index = 0
        self.chosen = []   # your country, then the opponent: country numbers
        self.model = None
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((), "country", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_Left,), "", lambda: self.group(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.group(1), captions=("→",), shown=False)
        self.bind((), "group of 16", None, captions=("←", "→"))
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self._build()
        self.set_enter("", self.choose)
        self._show()

    # The screen.
    def _build(self):
        """[designed: owner, #667; T214] The same two-country choice and sixteen-country paging, laid out by cell."""
        from goal2.ui.cells import Cells,CellPara
        from goal2.ui.cell_parts import CellTableRow,key_values
        from goal2.ui.country_parts import framed
        from goal2.ui import theme
        from goal2.ui.corner_block import CornerBlock
        body=Cells(90,theme.ROWS-self.KEY_ROWS,"friendlyBody")
        self.body_layout.addWidget(body,1)
        # [designed: #673, T290] The corner at the top left, as on every screen; the addition's tag beside it and the
        # left-hand column under it. The country list keeps its place at the right.
        body.put(CornerBlock(),0,0,CornerBlock.COLS,CornerBlock.ROWS)
        body.text(ADDITION,"tagNew",CornerBlock.COLS+1,0,60-CornerBlock.COLS-1)
        frame,inner=framed("the friendly",60,2)
        rows,self.sides=key_values((("yours","your country"),("opponent","opponent")),60,13)
        inner.put(rows,0,0,60,2)
        body.put(frame,0,CornerBlock.ROWS,60,3)
        self.step=body.text("","h1",0,CornerBlock.ROWS+4,60)
        self.note=CellPara(NOTE,"sub")
        body.put(self.note,0,CornerBlock.ROWS+7,60,10)
        frame,inner=framed("countries · world rank",29,18)
        self.rows=[]
        for i in range(GROUP):
            row=CellTableRow(i,(20,8),aligns=(Qt.AlignmentFlag.AlignRight,Qt.AlignmentFlag.AlignRight),gaps=(0,1))
            row.chosen.connect(self.click_row)
            inner.put(row,0,i,29)
            self.rows.append(row)
        self.group_note=CellPara("","sub")
        inner.put(self.group_note,0,16,29,2)
        body.put(frame,61,3,29,19)

    def name(self, number):
        return self.goaldat.country_names[number]

    def _show(self):
        start = self.index // GROUP * GROUP
        for i, row in enumerate(self.rows):
            number, country_name, world, _, _ = self.order[start + i]
            row.set_cells([country_name, str(world)])
            row.set_on(start + i == self.index)
        self.group_note.setText(f"{start + GROUP} of {len(self.order)} · ←→ next group")
        for key, i in (("yours", 0), ("opponent", 1)):
            self.sides[key].setText(self.name(self.chosen[i]) if len(self.chosen) > i else "—")
        highlighted = self.order[self.index][1]
        if len(self.chosen) == 0:
            self.step.setText(STEPS[0])
            self.set_enter(f"Choose {highlighted}", self.choose)
        else:
            self.step.setText(STEPS[1])
            self.set_enter(f"Kick off v {highlighted}", self.choose)
        self.escape_binding().text = "back" if self.chosen else "start screen"
        self._refresh_bar()

    def escape_binding(self):
        return next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)

    def say(self, text):
        set_para(self.note, text)

    def visible_names(self):
        return [row.cells[0].text() for row in self.rows]

    # The keys.
    def move(self, step):
        self.index = max(0, min(self.index + step, len(self.order) - 1))
        self._show()

    def group(self, step):
        groups = len(self.order) // GROUP
        self.index = max(0, min(self.index // GROUP + step, groups - 1)) * GROUP + self.index % GROUP
        self._show()

    def click_row(self, i):
        position = self.index // GROUP * GROUP + i
        if position == self.index:
            return self.choose()
        self.index = position
        self._show()
        return None

    def highlighted_country(self):
        return self.order[self.index][0]

    def choose(self):
        """Enter: your country, then the opponent, which kicks off."""
        number = self.highlighted_country()
        if not self.chosen:
            self.chosen.append(number)
            self.say(NOTE)
            self._show()
            return None
        if number == self.chosen[0]:
            self.say(f"{self.name(number)} cannot play itself: choose another country.")
            return None
        self.chosen.append(number)
        self._show()
        return self.kick_off()

    def kick_off(self):
        """S17 over S02 on the friendly; a friendly that cannot start says why here."""
        from goal2.game.native_friendly_jobs import NativeFriendlyJobs
        from goal2.ui.s17_pitch import MatchController
        yours, opponent = self.chosen
        bridge = None
        try:
            model = new_friendly(self.target, yours, self.clock)
            bridge = NativeFriendlyJobs(model)
            controller = MatchController(model, standalone_fixture(model, opponent), bridge)
            controller.kits = friendly_kits(model, yours, opponent)
            controller.start()
        except (OSError, ValueError) as exc:
            if bridge is not None:
                bridge.close()
            self.chosen.pop()
            self._show()
            self.say(f"The friendly cannot start: {exc}")
            return None
        self.model = model
        window = self.window_
        window.pop()   # back to S02, which S17 returns to at full time
        try:
            screen = friendly_pitch()(window, model, controller, bridge)
        except BaseException:
            controller.cancel()
            bridge.close()
            raise
        return window.push(screen)

    def escape(self):
        """Esc: the opponent's choice, then your country's, then back to S02."""
        if self.chosen:
            self.chosen.pop()
            self.say(NOTE)
            self._show()
            return
        self.window_.pop()


def friendly_pitch():
    """S17 for the standalone friendly: no match day, so each stop plays on and full time returns to S02."""
    from goal2.ui.s17_pitch import PitchScreen

    class FriendlyPitch(PitchScreen):
        def __init__(self, window, model, controller, bridge):
            self.bridge = bridge
            super().__init__(window, model, controller, day=SimpleNamespace(stop=self._play_on, goal=self._goal))

        def _goal(self, pitch, event):
            # [designed: T177] The friendly saves nothing, so a goal asks no replay or save question: play goes on.
            self.controller.dismiss_goal()

        def _play_on(self, pitch, decision):
            # [designed: T167's merge] the computer's answer: no key on a taker (F030), play on at half time
            self.resume({"taker": None} if decision.data.get("context") == "set_piece" else None)

        def end(self):
            self.ended = True
            self.timer.stop()
            self.bridge.close()
            controller = self.controller
            if controller.outcome is not None:
                text = f"Full time: {result_line(self.model, controller.outcome)}."
            elif controller.error is not None:
                text = f"The match stopped: {controller.error}"
            else:
                text = "The match was cancelled; nothing was published."
            window = self.window_
            while len(window.stack) > 1:
                window.pop()
            say = getattr(window.current(), "say", None)
            if say is not None:
                say(text)

        def closing(self):
            super().closing()
            self.bridge.close()

    return FriendlyPitch


def open_friendly(window):
    """F on S02: the friendly's country choice over it."""
    return window.push(FriendlyScreen(window))
