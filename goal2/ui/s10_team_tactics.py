"""S10 Team tactics: the team's eight lines.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S10 and its mockup s10-team-tactics.html; T165] Each
line with its current value, in the original's order: defence system, protection, offside, then
the player defaults positioning, possession, passing, tackling and marking [confirmed: F010, the team tactics
screen 1771:1981 lists element DS:6BBF[row]: 5, 6, 7, 1, 2, 3, 4, 8; the words from goal2.game.country_card,
F008]. ↑↓ choose a line; before a match Enter uses `DesktopModel.set_team_tactic`.
[designed: owner #610] At a match stop Enter submits a team-tactics-only original menu edit; the returned
decision confirms the actual flag before further input. Career state is published only at full time. Esc returns. A click on a line
moves the cursor to it, a click on the highlighted line is Enter [designed: T165].

The formation is counted from the eleven's lines [derived: goal2/game/country_card.py; today's Team tactics]. The
characteristics panel uses the accepted original TEAM reader before a match [confirmed: original1771:1981
calls157D; F038; T202]. Complete live snapshots use the same immutable reader with the accepted XI order
[derived: #641, F038]; legacy clients without current records retain the explicit fallback.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import panels, theme
from goal2.ui.panel_parts import FootNote, PanelPage, PanelStrip, PanelTeamCard, TeamTacticLine
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour, full_name, last_on_the_bar, rich, squad_rows

# [confirmed: F010 element order DS:6BBF; the names of goal2.game.country_card]
LINES = (("defence system", 5), ("protection", 6), ("offside", 7), ("positioning", 1), ("possession", 2),
         ("passing", 3), ("tackling", 4), ("marking", 8))
DEFAULTS = "The last five are every player's defaults, unless his own say otherwise."
FACTS_ROW, NOTE_COLS = 24, panels.STRIP_AT - 1        # under the card, where the original has nothing


def words(state, element, *, memory=None):
    """(the word with the element clear, the word with it set)."""
    from goal2.game.country_card import tactic_word
    from goal2.game.player_card import _Memory
    memory = _Memory(state) if memory is None else memory
    return tactic_word(memory, element, 0), tactic_word(memory, element, 1)


class TeamTacticsScreen(Screen):
    GRID = True   # [designed: owner, #667; T212b]
    preserve_player_edits = True
    title = "team tactics"
    escape_text = "desk"
    waiting_message = "Applying team tactics. Waiting for the game to confirm; the match stays paused."
    shows_title_bar = False   # [designed: owner, 2026-11-28, #673/#674; T250] `Tactics` names the page

    def __init__(self, window, model, *, answer=None, apply=None, back=None):
        # [designed: #799] The caller names the actual parent; held matches keep their default.
        self.escape_text = back if back is not None else "match menu" if answer is not None else "desk"
        super().__init__(window)
        self.name_label.reserve = len(self.title) + 2
        self.model = model
        self.answer, self.apply = answer, apply
        self.pending = False
        self.message = ""
        self._requested = None
        self.line = 0
        self.changed = None
        self._build()
        self.bind((Qt.Key.Key_Up,), "", lambda: self.choose(self.line - 1), captions=("",), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.choose(self.line + 1), captions=("",), shown=False)
        self.bind((), "line", None, captions=("↑", "↓"))
        last_on_the_bar(self, self.escape_text)
        self.enter_text.reserve = len("Change tactic") + 2
        self.set_enter("Change tactic", self.change)
        self.refresh()

    def _build(self):
        """[designed: owner, 2026-12-26, #1241; T414; confirmed: 1771:1981, 1771:157D, t156-033-team-tactics.png] The original's *Tactics*, the team's card with the
        eight lines on it, and the squad; the next opponent and what the screen says under the card."""
        state = getattr(self.model, "state", None)
        count = (len(self.answer.words()) if self.answer is not None else len(self.roster) if hasattr(self, "roster") else
                 20 + sum(word is not None for word in getattr(state, "extra_squad", ())))
        page = self.area = PanelPage(panels.tactics(22 if count > 20 else 20), "tacticsBody")
        self.body_layout.addWidget(page, 1)
        self.card_view = page.put(PanelTeamCard(match_context=self.answer is not None), 0, panels.CARD_ROW, PanelTeamCard.COLS, PanelTeamCard.ROWS)
        self.team_header, self.country = self.card_view, self.card_view.name
        self.skills, self.performance = self.card_view.skills, self.card_view.performance
        self.averages, self.characteristics = self.card_view.averages, self.card_view.characteristics
        self.rows = [TeamTacticLine(self.card_view, i, name) for i, name in enumerate(self.card_view.LINES)]
        for line in self.rows:
            line.chosen.connect(self.click)
        self.facts = page.text("", "sub", 0, FACTS_ROW, NOTE_COLS)
        self.note = FootNote(page, FACTS_ROW + 1, NOTE_COLS, over=(self.facts,))
        self.strip = PanelStrip(page, 22 if count > 20 else 20)

    def refresh(self):
        model, state = self.model, self.model.state
        # One fresh immutable projection per decision/refresh; cursor movement
        # remains presentation-only. Pending position drafts still drive the
        # formation/strip below, while traits use accepted current raw records.
        records = getattr(self.answer, "live_records", None) if self.answer is not None else None
        trait_state = state if self.answer is None else None
        if records:
            from goal2.ui.live_cards import card_state
            trait_state = card_state(state, records, self.answer.team_tactics)
            trait_state.managed_squad = list(self.answer.words()[:20])
            trait_state.starting_eleven = list(self.answer.eleven)
        decoded = trait_state is not None
        from goal2.game.team_card import TeamMemory
        from goal2.game.country_card import card as country_card
        memory = TeamMemory(trait_state if decoded else state)
        context = ... if self.answer is None else getattr(self.answer, 'team_context', None)
        card = country_card(trait_state if decoded else state, state.managed_country,
                            model.goaldat, memory=memory, performance_context=context)
        if self.answer is None:
            rows, eleven = squad_rows(model, include_extra=True)
        else:
            from goal2.game import roles
            table = roles.tables(state)
            rows = []
            for word in self.answer.words():
                code, line = roles.role(state, self.answer.position(word), cache=table)
                rows.append({"id": word, "role": code, "line": line})
            eleven = len(self.answer.eleven)
        lineup = rows[:eleven]
        formation = "-".join(str(sum(1 for r in lineup if r["line"] == line))
                             for line in ("defence", "midfield", "attack"))
        fixture = state.campaign.next_fixture if state.campaign is not None else None
        opponent_name = None
        if fixture is not None:
            opponent = fixture.side_b if fixture.side_a == state.managed_country else fixture.side_a
            opponent_name = model.goaldat.country_names[opponent]
        card = {**card, 'formation':formation, 'eleven':[r['role'] for r in lineup]}
        injured = getattr(self.answer, 'injured', ())
        roster = [(r["role"], r["line"], full_name(model, r["id"])) for r in rows]
        values = []
        byte = state.country_tactics if self.answer is None else self.answer.team_tactics
        for name, element in LINES:
            clear, set_ = words(state, element, memory=memory)
            on = byte >> (element - 1) & 1
            values.append((name, set_ if on else clear, clear if on else set_))
        self._render(card, roster, eleven, values, opponent_name, decoded=decoded,
                     injured=[i for i, r in enumerate(rows) if r['id'] in injured])

    def _render(self, card, roster, eleven, values, opponent_name, *, decoded=True, injured=()):
        self.card_view.set_card({**card, **({} if decoded else {"characteristics": None, "team_skills": None, "performance": None})})
        if not decoded:
            for number in self.averages.values.values():
                number.setText("")
        facts = [] if opponent_name is None else [("next ", None), (opponent_name, theme.TEXT_BRIGHT)]
        if self.answer is not None:
            said = ("SUBSTITUTION OPPORTUNITY" if getattr(self.answer, "opportunity_visible", False)
                    else "SUBSTITUTION REQUESTED" if getattr(self.answer, "substitution_requested", False) else "")
            facts += [(" · " * bool(facts), None), (said, theme.VALUE)] if said else []
        self.facts.setText(rich(facts))
        for i, (value, line) in enumerate(zip(values, self.rows)):
            line.set(value)
            line.set_on(i == self.line)
        words = DEFAULTS
        if self.changed is not None:
            name, before, after = self.changed
            words = f"Changed just now: {name} {before} → {after}." + (" Match remains paused." if self.answer is not None else "")
        if self.pending:
            words = self.waiting_message
        elif self.message:
            words = self.message
        self.note.setText(words)
        colour(self.note, theme.TEXT_NORMAL if words == DEFAULTS else theme.VALUE)
        self.strip.show_rows(card['name'], roster[:len(self.strip.rows)], -1, eleven == 11, injured=injured)
        self._refresh_hint()

    def lines(self):
        """The lines as they read: (line, now, other option)."""
        return [tuple(line.texts()) for line in self.rows]

    # [designed: owner #636] Cursor movement changes presentation only.
    # Mutable roles/formation/flags are decoded afresh on every real refresh.
    def choose(self, index):
        if self.pending: return
        previous = self.line
        self.line = max(0, min(len(LINES) - 1, index))
        self.rows[previous].set_on(False)
        self.rows[self.line].set_on(True)
        self._refresh_hint()

    def click(self, index):
        if index == self.line:
            return self.change()
        return self.choose(index)

    def enter_hint_text(self):
        if getattr(self, "pending", False):
            return "Applying..."
        return super().enter_hint_text()

    def escape(self):
        if self.pending:
            return
        return super().escape()

    def handle_key(self, key):
        if self.pending and key != Qt.Key.Key_F1:
            return True
        return super().handle_key(key)

    def change(self):
        if self.pending: return
        name, element = LINES[self.line]
        _, before, after = self.lines()[self.line]
        self.message = ""
        if self.answer is not None:
            self._requested = (element, not bool(self.answer.team_tactics & (1 << (element - 1))), name, before, after)
            self.pending = True
            self.refresh()
            self.apply(self, self._requested[0], self._requested[1])
        else:
            self.model.set_team_tactic(element)
            self.changed = (name, before, after)
            self.refresh()

    def applied(self, answer, report):
        self.answer = answer
        self.pending = False
        element, wanted, name, before, after = self._requested
        if bool(answer.team_tactics & (1 << (element - 1))) == wanted:
            self.changed = (name, before, after)
        else:
            self.changed = None
            self.message = "The game did not accept that tactic change. The current value is shown."
        self._requested = None
        self.refresh()

    def shown(self):
        self.refresh()


def open_team_tactics(window, model, *, back=None):
    """Push S10 over the current screen; T164 calls it from the desk."""
    return window.push(TeamTacticsScreen(window, model, **({'back': back} if back is not None else {})))
