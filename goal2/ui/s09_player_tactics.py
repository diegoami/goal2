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

from goal2.ui.corner_block import CornerBlock
from goal2.ui.s08_squad import SquadStrip
from goal2.ui.screen import Screen
from goal2.ui.squad_card import (CHARACTERISTIC_CELLS, SKILL_CELLS, colour,
                                 full_name, last_on_the_bar, squad_rows, LINE_COLOUR)
from goal2.ui import theme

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
        """[designed: owner, #667; T212b] The editable lines beside all twelve skills and five traits, with the twenty at the right."""
        from goal2.ui.cells import Cells, CellPara, FittedCellLabel
        from goal2.ui.cell_parts import CellTableRow, CellBars
        from goal2.ui.country_parts import framed
        from goal2.game.player_card import SKILLS
        body = Cells(theme.COLS, theme.ROWS - self.KEY_ROWS, "playerTacticsBody")
        self.body_layout.addWidget(body, 1)
        # [designed: T265] The narrower header stacks readiness and position below the selected player.
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        header_at = CornerBlock.COLS + 1
        if during:
            from goal2.ui.stencil import StencilTitle
            # [confirmed: E015-r0007 state 150] The bench editor keeps the Players title.
            # [designed: T286] Keep the selected player's details beside it and give the descender room.
            title_at = header_at
            header_at = 35
            title_cols = header_at - title_at
            subtitle = body.text("tactics & subs", "sub", title_at, 0, title_cols)
            colour(subtitle, theme.HEADING)
            body.put(StencilTitle("Players", rows=3, columns=title_cols),
                     title_at, 1, title_cols, CornerBlock.ROWS - 1)
        header_cols = 69 - header_at
        head, inner = framed("player tactics", header_cols, CornerBlock.ROWS - 1)
        self.code = inner.text("", "roleCode", 0, 0, 2)
        self.name = inner.text("", "h1", 3, 0, header_cols - 3)
        self.facts = CellPara("", "sub", fit_width=during)
        inner.put(self.facts, 0, 1, header_cols, CornerBlock.ROWS - 2)
        body.put(head, header_at, 0, header_cols, CornerBlock.ROWS)
        # [confirmed: mark-named-opponent.png] With a mark line the marked opponent's role sits on its own line below
        # it (`sweeper`), so the frame is one row deeper and the cue and characteristics move down one [T309].
        role_line = 1 if self.marks else 0
        own, inner = framed("his own tactics", 34, 5 + role_line)
        self.rows = []
        for i in range(len(LINES) + (1 if self.marks else 0)):
            line = CellTableRow(i, (10, 23), gaps=(0, 1), plain=True, label_type=FittedCellLabel)
            line.chosen.connect(self.click)
            inner.put(line, 0, i, 34)
            self.rows.append(line)
        self.mark_role = None
        if self.marks:
            self.mark_role = FittedCellLabel("", "sub")
            inner.put(self.mark_role, 11, len(self.rows), 23)
        body.put(own, 35, 5, 34, 6 + role_line)
        # [designed: #679, T280] Put the cue beside the editor while keeping the card and roster intact.
        self.navigation_hint = FittedCellLabel("↑↓←→ select · Enter to alter", "hint")
        colour(self.navigation_hint, theme.KEY_HINT)
        body.put(self.navigation_hint, 36, 11 + role_line, 32)
        self.explain = CellPara(EXPLAIN if self.bench is None else EXPLAIN_MATCH, "sub")
        body.put(self.explain, 0, 19, 69, 6)
        skills, inner = framed("skills", 34, len(SKILLS))
        self.skills = CellBars(SKILLS, 10, 20, 2, segmented=True, label_type=FittedCellLabel)
        inner.put(self.skills, 0, 0, 34, len(SKILLS))
        body.put(skills, 0, 5, 34, 1 + len(SKILLS))
        traits, inner = framed("characteristics", 34, 5)
        self.characteristics = CellBars(("hardness", "fitness", "energy", "morale", "leadership"),
                                        10, 8, 14, segmented=True, label_type=FittedCellLabel)
        inner.put(self.characteristics, 0, 0, 34, 5)
        body.put(traits, 35, 12 + role_line, 34, 6)
        # [designed: #777, #862] Include occupied extra places in the visible tactics context.
        count = (len(self.bench.words()) if self.bench is not None else
                 20 + sum(word is not None for word in getattr(self.model.state, "extra_squad", ())))
        self.strip = SquadStrip(expanded=count > 20)
        body.put(self.strip, 70, 0, 20, 25 if count > 20 else 22)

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
        self.code.setText(card["role"])
        colour(self.code, LINE_COLOUR.get(card["line"], theme.TEXT_NORMAL))
        self.name.setText(card["full_name"])
        self.facts.setText(f"{card['position']} · club position {card['club_position']} · {card['readiness']}")
        for line, (name, word, personal) in zip(self.rows, card["tactics"]):
            line.set((name, word + (" P" if personal else "")))
        if self.marks:
            self.rows[len(LINES)].set((MARK, self.bench.mark_text(self.word)))
            role = getattr(self.bench, "mark_role", None)
            self.mark_role.setText(role(self.word) if role else "")
        for i, line in enumerate(self.rows):
            line.set_on(i == self.line)
        for name, value in card["skills"]:
            self.skills.set(name, value, SKILL_CELLS, "" if value is not None else "—")
        for name, word, bar, _raw in card["characteristics"]:
            self.characteristics.set(name, bar, CHARACTERISTIC_CELLS, word)
        if self.bench is not None:
            from goal2.game import roles
            words, table = self.bench.words(), roles.tables(self.model.state)
            shown = [roles.role(self.model.state, self.bench.position(w), cache=table) + (full_name(self.model, w),)
                     for w in words]
            self.strip.show_rows(self.model.view()["country_name"], shown,
                                 words.index(self.word) if self.word in words else -1,
                                 len(self.bench.eleven) == 11)
            return
        rows, eleven = squad_rows(self.model, include_extra=True)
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
