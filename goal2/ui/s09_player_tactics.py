"""S09 Player tactics: one player's own tactics.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S09 and its mockup s09-player-tactics.html; T165]
Reached by T from S08. Between matches the original shows four lines here: position, possession, passing and
tackling, each with its value and **P** on a line set for this player [confirmed: F010, `1771:4B61`; F008's tactics
panel]. The fifth line, mark, appears in the original only when a match is set up with an opponent (`1771:49B8`,
F010; goal2-archaeology docs/engine-study/tactics.md). Arrows choose the line, Enter alters it through
`DesktopModel.own_tactic`, Esc returns to the card. A click on a line moves the cursor to it, a click on the
highlighted line is Enter [designed: T165].

[designed: T180, #574] **During a match** (T from the bench S19, reached at a break or a stop, or from S15's *players*
then T) the screen edits the bench's answer (`s19_bench.BenchAnswer`) instead of the model: the match plays the state
it was given, so a change reaches the engine only in that answer, sent once when play goes on. A player of the eleven
then has the fifth line, **mark**, with the opponent's outfield players [confirmed: `1771:49B8` cycles inherited,
none, then the opposing slots 2..11]: the first state is the match's own mark (the automatic man-to-man pick, shown by
name with his role on the line below, as mark-named-opponent.png [T309]; the card's word with none), "Protect zone P" is the protected 0. The mark is the
answer the engine receives (`Match.answer(marking=…)`). After the match the bench's answer is gone, so S09 shows no
mark line again: the original clears the marks after each match [confirmed: F010].

[designed: owner playtest, 2026-12-03; T312] **Over a held pre-match session** (`held_prematch.HeldModel` is the bench)
the mark line starts the same way: at the pre-match stop the engine already holds its own picks (`S.MARKING`; [measured:
T312] they are what its own rebuild gives), and S09 shows the pick by name with his role below. Enter keeps the engine's
cycle: the pick, *Protect zone P*, then each opponent (`<name> P`, a protected choice), then the pick again at inherit.
The S08 card keeps the team's label on its mark line, as the original's pre-match card does
[confirmed: m244-position-next.png].
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import panels
from goal2.ui.cells import CellPara
from goal2.ui.panel_parts import PanelCard, PanelPage, PanelStrip, TacticLine
from goal2.ui.screen import Screen
from goal2.ui.squad_card import full_name, last_on_the_bar, squad_rows

LINES = ("position", "possession", "passing", "tackling")   # [confirmed: F008, F010: own-tactics rows 1..4]
MARK = "mark"   # [confirmed: F010, `1771:49B8`; s09-player-tactics.png] the fifth line, with a match set up
EXPLAIN = "P marks a personal tactic."
EXPLAIN_MATCH = ("P marks a personal tactic. Edits go to the engine when play resumes. "
                 "For marking, choose an opponent, Protect zone, or the match's own mark.")


class PlayerTacticsScreen(Screen):
    GRID = True   # [designed: owner, #667; T212b]
    escape_text = "back to the card"
    shows_title_bar = False   # [designed: #673, T265]

    def __init__(self, window, model, word, bench=None, *, allow_marking=None):
        during = bench is not None and not getattr(bench, 'held_prematch', False)
        self.title = f"{'players' if during else 'select squad'} · {full_name(model, word)} · tactics"
        super().__init__(window)
        self.model, self.word, self.bench = model, word, bench
        # [confirmed: 1771:49B8] the mark line only with a match set up, for a player of the eleven
        self.marks = bench is not None and word in bench.eleven
        if getattr(bench, 'held_prematch', False):
            # [confirmed: archaeology T137/87d92501, 1771:49B8] Available outfield bench too.
            self.marks = bench.can_mark(word)
        if allow_marking is not None:
            self.marks = allow_marking
        self.line = 0
        self._build(during)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.choose(self.line - 1), captions=("",), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.choose(self.line + 1), captions=("",), shown=False)
        self.bind((Qt.Key.Key_Left,), "", lambda: self.choose(self.line - 1), captions=("",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.choose(self.line + 1), captions=("",), shown=False)
        self.bind((), "line", None, captions=("↑", "↓", "←", "→"))
        last_on_the_bar(self, self.escape_text)
        self.enter_text.reserve = len("Alter tactic") + 2
        self.set_enter("Alter tactic", self.alter)
        self.refresh()

    def _build(self, during):
        """[designed: owner, 2026-12-26, #1241; T412; confirmed: 1771:4B61, t156-030-player-tactics.png, squad-substitution-tactic.png] The lines are the
        card's own: the original lights them where they stand, over *select your team* or, in a match, over the bench's *Players*."""
        # [designed: #777, #862] Include occupied extra places in the visible tactics context.
        count = len(self.bench.words()) if self.bench is not None else len(self._squad()[0])
        places = next((places for places in panels.PLACES if places >= count), panels.PLACES[-1])
        page = self.area = PanelPage(panels.bench(places, mode=False) if during else panels.squad(places, assistant=False), "playerTacticsBody")
        self.body_layout.addWidget(page, 1)
        self.player_card = page.put(PanelCard(), 0, panels.CARD_ROW, PanelCard.COLS, PanelCard.ROWS)
        self.rows = []
        for i, name in enumerate((*LINES, MARK) if self.marks else LINES):
            line = TacticLine(self.player_card, i, name)
            line.chosen.connect(self.click)
            self.rows.append(line)
        # [confirmed: mark-named-opponent.png, 1771:3A06] the marked opponent's position on the row under the mark
        self.mark_role = self.player_card.write(panels.CARD_TACTICS + len(LINES) + 1, panels.CARD_TACTIC_AT, panels.CARD_TACTIC_COLS, right=True)
        self.explain = CellPara(EXPLAIN if self.bench is None else EXPLAIN_MATCH, "sub")
        page.put(self.explain, 0, 24, panels.STRIP_AT - 1, 2)
        self.strip = PanelStrip(page, count)

    def _squad(self):
        """(the squad's rows, how many are the eleven): the twenty and the extra places that are filled, on either route."""
        view, (rows, eleven) = self.model.view(), squad_rows(self.model)
        players = {row["id"]: row for row in view["players"]}
        return [*rows[:20], *(players[word] for word in view.get("squad_slots", ())[20:] if word is not None)], eleven

    def card(self):
        from goal2.game.player_card import card
        if self.bench is not None:
            return self.bench.card(self.word)
        return card(self.model.state, self.word, self.model.goaldat, in_match=getattr(self, 'in_match', False))   # [T380]

    def refresh(self):
        if getattr(self.bench, 'held_prematch', False):
            self.explain.setText(self.bench.held_block_reason or
                                'Changes are confirmed as you edit. Play remains separate.')
        card = self.card()
        self.player_card.set_card(card)
        if self.marks:
            self.rows[len(LINES)].set((MARK, self.bench.mark_text(self.word)))
            role = getattr(self.bench, "mark_role", None)
            self.mark_role.setText(role(self.word) if role else "", panels.LINE_INK.get(card["line"], 7))
        for i, line in enumerate(self.rows):
            line.set_on(i == self.line)
        if self.bench is not None:
            from goal2.game import roles
            words, table = self.bench.words(), roles.tables(self.model.state)
            shown = [roles.role(self.model.state, self.bench.position(w), cache=table) + (full_name(self.model, w),)
                     for w in words]
            self.strip.show_rows(self.model.view()["country_name"], shown,
                                 words.index(self.word) if self.word in words else -1,
                                 len(self.bench.eleven) == 11)
            return
        rows, eleven = self._squad()
        current = next((i for i, r in enumerate(rows) if r["id"] == self.word), -1)
        self.strip.show_rows(self.model.view()["country_name"],
                             [(r["role"], r["line"], full_name(self.model, r["id"])) for r in rows], current,
                             eleven == 11)

    def lines(self):
        """The lines as they read: (line, value with P)."""
        return [tuple(line.texts()) for line in self.rows]

    def choose(self, index):
        self.line = max(0, min(len(self.rows) - 1, index))
        self.refresh()

    def click(self, index):
        if index == self.line:
            return self.alter()
        return self.choose(index)

    def alter(self):
        """Enter: the highlighted line one step on, through the model (rows 1..4 are elements 1..4); during a match
        in the bench's answer, the mark line to the next opponent."""
        if getattr(self.bench, 'held_prematch', False):
            try:
                if self.line == len(LINES):self.bench.step_mark(self.word)
                else:self.bench.own_tactic(self.word, self.line + 1)
            except ValueError as exc:
                self.explain.setText(str(exc));return
            return self.refresh()
        if self.bench is None:
            self.model.own_tactic(self.word, self.line + 1)
        elif self.line == len(LINES):
            self.bench.step_mark(self.word)
        else:
            self.bench.own_tactic(self.word, self.line + 1)
        self.refresh()
