"""S16 Choose a player: the captain before kick-off, a set-piece taker during play, the penalty order before a
shoot-out.

[designed: owner, 2026-11-03, #526, #523; docs/design/ui-2026-11 S16 and its mockup s16-captain.html; T167, #541]
[confirmed: T156-R1 steps 43-47, 56-58, 265-266, t156-043-captain.png, t156-046-goal-kick-taker.png,
t156-056-corner-taker.png; E031 C38-C38b]

- **The headline** says what the match waits for ("Choose your captain to kick off"), as the design adds it
  [designed: #523, the owner did not know that kick-off waits for a captain].
- **The prompt** [confirmed: goal2-archaeology F030 at 1bd066ca, `0791:CC7B`]: the eleven, the highlight starting
  on the current pick; **↑↓** move it, **Enter** chooses the highlighted player, **C** the computer's pick. With no
  key the current pick stands after the original's wait: 1000 polls of 10 nominal ms, 10.0 s (`WAIT_MS`); ↑↓
  restart the wait, as any key but Enter, Esc and C does. The role's title is the original's (`DS:0A29`: CAPTAIN,
  CORNER, PENALTY, FREE KICK, GOAL KICK).
- **The captain**: the current pick is the computer's (T143's rule, `s17_pitch.suggested_captain`, the original's
  `1F3C`); the chosen captain is confirmed through `DesktopModel.confirm` before kick-off, and the engine plays with
  it (`Match(captain=…)`).
- **A taker**: the decision's `current` (the stored taker if available, else the computer's pick at entry). Enter
  sends the highlighted player, no key sends none (the current pick stands). **C** sends none too [derived: F030:
  the original's C takes `1FDD`'s pick made at entry, which the kit does not expose; it differs from the current
  pick only when a stored taker is available]. The answer reaches the engine as the kit's `Match.answer(taker=…)`.
- **The shoot-out order**: Enter adds the highlighted player to the order, **Esc** undoes the last pick, and the
  order goes to the engine once as many are picked as the original needs (`takers`); **C** sends the picks so far,
  the rest by the original's Enter [confirmed: the kit's `_order_key`, 9B93].
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer

from goal2.ui import panels, theme
from goal2.ui.panel_parts import PanelCard, PanelPage, PanelStrip
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour

WAIT_MS = 10_000   # [confirmed: F030, 0791:CC7B wait_or_key(1000) of 10 nominal ms]
ROLES = {1: "captain", 2: "corner", 3: "penalty", 4: "free kick", 5: "goal kick"}   # [confirmed: F030, DS:0A29]

# [designed: owner, 2026-12-26, #1241; T413; confirmed: 0791:CC7B, 0791:9B93; t156-043-captain.png, m244-shootout-order.png] The original's sheets (goal2/ui/panels.py
# `choose`): the eleven under the match's band, whose frame says what the match waits for; for a shoot-out the eleven over the order of the kicks.
FOOT_ROW = 24


class ChooseScreen(Screen):
    GRID = True   # [designed: T212] laid out on the 16 x 32 grid, no card
    shows_title_bar = False   # [designed: #673, T257] Match context and the decision name the page beside the corner.
    # `mode`: 'captain', 'taker' or 'order'. `eleven`: the player words in the strip's order; `current` where the highlight starts;
    # `available`: who can be chosen; `answer(value)` gets the choice once: a player word (or None for no key / C on a taker), or
    # the order's list.
    escape_text = None

    def __init__(self, window, model, mode, eleven, current, answer, *, available=None, role=1, takers=0,
                 computer=None, match="", decision_data=None, selection=None, substitution_control=False, card_of=None):
        super().__init__(window)
        from goal2.game.player_card import card
        self.model, self.mode, self.answer_to = model, mode, answer
        self.eleven = list(eleven)
        self.available = list(available) if available is not None else list(eleven)
        self.computer = computer
        self.takers = takers
        self.picks = []
        self.done = False
        state = model.state
        if decision_data is not None:
            from goal2.ui.live_cards import player_snapshot, card_state
            records = player_snapshot(decision_data, selection=selection, substitution_control=substitution_control)
            state = card_state(state, records, decision_data.get("tactics"))
        if card_of is None:
            card_of = lambda w: card(state, w, model.goaldat, in_match=True)   # [T380] a match is set up
        # [T388] `card_of`: the caller's card of a player, where it knows whom he marks (the records alone say only that the
        # mark is the manager's own, not whether it is the zone or a man)
        self.cards = [card_of(w) for w in self.eleven]
        self.index = self.eleven.index(current) if current in self.eleven else 0
        what = ROLES.get(role) if role != 1 else None
        taker = f"{what} taker" if what else "taker"
        decision = {"captain": "captain", "taker": taker, "order": "penalty order"}[mode]
        self.title = f"{match} · {decision}" if match else decision
        self.name_label.setText(self.title)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), shown=False)
        self.bind((), "player", None, captions=("↑", "↓"))
        self.bind((Qt.Key.Key_C,), "fill remaining" if mode == "order" else "computer select", self.computer_select)
        if mode == "order":
            self.bind((Qt.Key.Key_Escape,), "undo a pick", self.undo)
        order = mode == "order"
        page = self.area = PanelPage(panels.choose(order, min(takers, len(self.eleven))) if order else panels.choose(), "chooseBody")
        self.body_layout.addWidget(page, 1)
        self.card = page.put(PanelCard(), 0, panels.CARD_ROW, PanelCard.COLS, PanelCard.ROWS)
        self.strip = PanelStrip(page, 11, first=1 if order else panels.ELEVEN_ROW, country=(FOOT_ROW, 0) if order else panels.ELEVEN_COUNTRY)
        self.strip.chosen.connect(self.click)
        self._place_prompt(page, match)
        if mode == "captain":
            self.wait_for("Choose your captain to kick off",
                          "No key for 10 s: kick off with the computer's captain.")
            enter = "Captain: kick off"
        elif mode == "taker":
            self.wait_for(f"Choose your {taker}",
                          "No key for 10 s: play on with the current taker.")
            enter = taker.capitalize()
        else:
            self._place_order(page)
            self.wait_for("Choose your penalty takers", f"Pick {takers} takers in order.")
            enter = "Add to the order"
        self.set_enter(enter, self.choose)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(WAIT_MS)
        self.timer.timeout.connect(self.no_key)
        if mode != "order":
            self.timer.start()
        self._show()

    def _place_prompt(self, page, match):
        """What the match waits for, in the band's own frame [designed: #523]; over a shoot-out's order it stands under the card."""
        self.main_layout.removeWidget(self.wait_box)
        colour(self.wait_detail, theme.TEXT_BRIGHT)
        if self.mode == "order":
            self.wait_head.hide()                   # the title and the original's line say it
            page.put(self.wait_box, 0, FOOT_ROW + 1, page.sheet.cols)
            return
        for row, name in zip(panels.BAND_NAMES, match.split(" v ") if " v " in match else (match, "")):
            page.write(row, panels.BAND_NAME_AT, 15, 15).setText(name.upper())
        page.put(self.wait_box, panels.BAND_EVENTS_AT + 1, 1, 44, 3)
        self.wait_box.layout().addStretch(1)

    def _place_order(self, page):
        """The kicks' names, at the original's numbers."""
        self.order_slots = [(page.write(panels.ORDER_ROW + i, panels.STRIP_AT + 15, 2, right=True), page.write(panels.ORDER_ROW + i, panels.STRIP_NAME, 12))
                            for i in range(min(self.takers, len(self.eleven)))]
        for i, (number, _) in enumerate(self.order_slots):
            number.setText(i + 1)

    def _show(self):
        names = self.model.goaldat.country_names
        rows = [(c["role"], c["line"], c["full_name"]) for c in self.cards]
        # [designed: T212] the frame's rule is the country, as the original's box at the foot of its strip (`Holland--------`,
        # t156-043-captain.png): the longest country, with "'s eleven", is wider than the 20 cells the strip has.
        self.strip.show_rows(names[self.model.state.managed_country], rows, self.index)
        self.card.set_card(self.cards[self.index])
        if self.mode == "order":
            for i, (number, name) in enumerate(self.order_slots):
                chosen = i < len(self.picks)
                number.setText(i + 1, panels.VALUE if chosen else 7)
                selected = self.cards[self.eleven.index(self.picks[i])] if chosen else {"full_name": "", "line": None}
                name.setText(selected["full_name"], panels.LINE_INK.get(selected["line"], 7))

    def highlighted(self):
        return self.eleven[self.index]

    def move(self, step):
        self.index = (self.index + step) % len(self.eleven)
        if self.mode != "order":
            self.timer.start()   # [confirmed: F030] Up/Down restart the wait
        self._show()

    def click(self, index):
        if index == self.index:
            return self.choose()
        self.index = index
        self._show()

    def _give(self, value):
        if self.done:
            return
        self.done = True
        self.timer.stop()
        self.answer_to(value)

    def choose(self):
        word = self.highlighted()
        if self.mode == "order":
            if word in self.picks or word not in self.available:
                return
            self.picks.append(word)
            self._show()
            if len(self.picks) >= self.takers:
                self._give(list(self.picks))
            return
        if word not in self.available:
            return   # [confirmed: F030] an unavailable player is not taken; the prompt waits on
        self._give(word)

    def computer_select(self):
        if self.mode == "captain":
            self._give(self.computer)
        elif self.mode == "taker":
            self._give(None)
        else:
            self._give(list(self.picks))

    def no_key(self):
        """The original's wait ran out: the current pick stands."""
        self._give(self.computer if self.mode == "captain" else None)

    def undo(self):
        if self.picks:
            self.picks.pop()
            self._show()

    def closing(self):
        self.timer.stop()
