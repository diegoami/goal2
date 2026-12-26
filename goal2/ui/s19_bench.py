"""S19: authoritative squad edits while a match is legally stopped.

[designed: owner playtest2026-11-05, #592/#599; T188b] No substitution queue during play. At half-time or an
original substitution opportunity, two player selections submit one edit-only answer. Until its reply input is
held; the original's new decision alone updates the eleven, bench and counter. Play later continues. Refusals
stay at the usable stopped squad with one correctly directed on/off message. Ordinary in-play pauses permit
supported tactical edits and, with the explicit #636 capability, independent request/cancel through the
original menu. No pair is chosen until a legal stop; the stopped acknowledgement supplies actual request state.

[confirmed: original T156-R1 steps124–137, t156-132-substitution-made.png] The half-time squad changes before Play.
[derived: accepted original injury/player_tactics events] Known match injuries and accepted personal settings
survive a refresh; pending UI values never masquerade as an accepted swap or get resubmitted on Play.
[designed: owner BM-7, #73] A friendly displays unlimited substitutions (the bridge's original byte budget255).
[confirmed: F027 E544; E015-r0013 state790] A zero budget displays no more substitutes.
The engine kit's legacy queue API remains available to reference clients; this player screen does not create it.
"""
from __future__ import annotations

from types import MappingProxyType, SimpleNamespace

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QPushButton

from goal2.ui import cells, theme
from goal2.ui.cell_parts import GridCard, BenchStrip
from goal2.ui.cells import CellLabel, CellPara, Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui.frame import PanelOutline
from goal2.ui.live_cards import player_snapshot, card_state
from goal2.ui.screen import Screen
from goal2.ui.stencil import StencilTitle
from goal2.ui.squad_card import colour, full_name, last_on_the_bar

NO_MORE = "no more substitutes"                 # [confirmed: F027 E544; E015-r0013 state 790]
UNLIMITED = "substitutions: unlimited (friendly)"   # [designed: owner BM-7, #73]
MAKE_NOW = "MAKE SUBSTITUTIONS NOW"             # [confirmed: t156-124-halftime-bench.png, "make substitutions now"]
# [confirmed: original t156-124-halftime-bench.png; owner #608] VGA bright green.
MAKE_NOW_GREEN = "#55ff55"
# [designed: #608] Half-second paint phases; the original cadence has not been measured.
CUE_PHASE_MS = 500
REQUESTED = "SUBSTITUTION REQUESTED"            # [confirmed: t156-074-bench-requested.png]
REQUEST = "REQUEST A SUBSTITUTION"              # [designed: T180] the request mode before a pair is chosen
REFUSED = "SUBSTITUTION NOT MADE"               # [designed: T180] the engine's refusal (squad-substitution-illegal)
VIEW = "NO SUBSTITUTIONS BEFORE EXTRA TIME"     # [derived: watched_match.PROMPT_CONTEXTS; designed: T180]
# [confirmed: the kit's Match._on_notice; designed: #316] Esc at the stoppage after a pause cannot cancel the request.
ESC_KEEPS_REQUESTED = "Esc: the requested substitutions are still made"
OFF, ON, MARKED = " v", " ^", " *"              # [designed: T102] the strip's marks: taken off, put on, first Enter
TIMES = {"half_time": "half time", "substitution": "substitution opportunity", "pause": "during play",
         "extra_time": "before extra time"}
# [designed: T212, T259] The corner and Players title sit beside the mode, budget and match context.
# Below them: the squad's card, three lines of substitution feedback and the roster to its right.
BODY_COLS, BODY_ROWS = theme.COLS, theme.ROWS - Screen.KEY_ROWS
HEAD_ROWS = CornerBlock.ROWS
CARD_AT = HEAD_ROWS
LEFT_COLS = 69
STRIP_COLS = 20
STRIP_AT = BODY_COLS - STRIP_COLS
MODE_COLS = 34          # "NO SUBSTITUTIONS BEFORE EXTRA TIME", the longest of the modes
BUTTON_COLS = 22       # "Request substitution", a cell in from each side
COUNTER_COLS = 35       # "substitutions: unlimited (friendly)", the longest of the budget's words
FEEDBACK_AT = CARD_AT + GridCard.ROWS
FEEDBACK_ROWS = BODY_ROWS - FEEDBACK_AT


def _boxed_readout(label, cols):
    panel = Cells(cols, 1, "benchReadout")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    panel.put(label, 0, 0, cols)

    def edges():
        right, bottom = panel.width() - 1, panel.height() - 1
        return ((0, 0, right, 0), (0, bottom, right, bottom),
                (0, 0, 0, bottom), (right, 0, right, bottom))

    panel.grid.addWidget(PanelOutline(panel, edges))
    return panel


PROTECT_ZONE = "Protect zone P"   # the protected zero of the mark cycle, as the original card says it [T309]

class BenchAnswer:
    """The answer to one bench decision, as S19 and S09 build it: the pairs, positions, marks and own tactics.
    `value()` is what the match day sends, once: the pairs alone, or {'substitutions': pairs, 'positions',
    'marking', 'own_tactics'} when anything else changed (watched_match._drive_match takes either)."""

    @classmethod
    def from_stopped_view(cls, model, view, *, minute, score):
        """[designed: T374] Read the roster already checked against the native stopped image."""
        data = view.snapshot.data
        records = {word: view.record(word) for word in data['eleven'] + data['bench'] if word}
        decision = SimpleNamespace(data=data, minute=minute, score=score)
        return cls(model, decision, _verified_records=MappingProxyType(records))

    def __init__(self, model, decision, opponents=(), friendly=False, *, selection=None, substitution_control=False,
                 _verified_records=None):
        data = decision.data
        self.live_records = (_verified_records if _verified_records is not None else
                             player_snapshot(data, selection=selection, substitution_control=substitution_control))
        # Validated with the record snapshot; copy mutable transport containers.
        # Older waiting decisions omit this authoritative display observation.
        context = data.get('team_context')
        self.team_context = None if context is None else MappingProxyType({
            'match_set_up': context['match_set_up'],
            'in_match_menu_used': context['in_match_menu_used'],
            'sides': tuple(context['sides']),
        })
        self.model = model
        self.context = data.get("context")
        self.minute = decision.minute
        self.score = list(decision.score)
        self.eleven = list(data.get("eleven") or [])
        self.bench = list(data.get("bench") or [])
        self.left = data.get("substitutions_left", 0)
        self.team_tactics = data.get("tactics", model.state.country_tactics)
        self.substitution_requested = data.get("request_substitution")
        self.now = bool(data.get("substitutions_now", self.context != "pause"))
        # Presentation lifecycle, independent of guest legality/request state.
        self.opportunity_visible = self.context == "substitution"
        self.injured = set(data.get("injured") or [])
        self.injured.difference_update(self.live_records)
        self.injured.update(w for w,record in self.live_records.items() if record[14] == 0)
        self.at_kick = {int(w): int(code) for w, code in data.get("positions") or []}
        self.requested = [list(p) for p in data.get("requested") or []] if self.context == "substitution" else []
        # [confirmed: the kit's Match._on_menu] the original refused the eleven of the last answer (two keepers, …):
        # the decision is offered again with its message, and the view says it as it is
        self.refused = data.get("refused")
        self.chosen = []  # [designed: owner #599] earlier requests are not new selections
        self.first = None          # the first Enter of a pair
        self.positions = {}        # word: position code, from R and C
        self.marking = {}          # word: opponent word, or 0 for none, from S09's mark line
        self.own = {}              # word: his own-tactics byte +0xF as S09 left it
        self.live_own = {}         # confirmed player_tactics events, not pending edits
        self.live_marking = {}
        # [confirmed: 1771:3EF8/49B8; T309] the match's own marks at the stop: word -> (opponent word or 0, his position)
        self.default_marks = {int(w): (int(mark), role) for w, mark, role in data.get("marks") or []}
        self.opponents = list(opponents)
        self.friendly = friendly

    # What it holds.
    @property
    def takes_substitutions(self):
        return self.context in ("half_time", "substitution") and self.now

    @property
    def can_request_substitution(self):
        return self.context == "pause" and not self.now and type(self.substitution_requested) is bool

    def words(self):
        return self.eleven + self.bench

    def _base_record(self, word):
        return self.live_records.get(word, self.model.state.players[word])

    def position(self, word):
        current = self._base_record(word)[6] if word in self.live_records else self.at_kick.get(word, self._base_record(word)[6])
        return self.positions.get(word, current)

    def record(self, word):
        """His record as the bench shows it: the position and own tactics changed here."""
        record = bytearray(self._base_record(word))
        record[6] = self.position(word)
        if word in self.own:
            record[15] = self.own[word]
        elif word not in self.live_records and word in self.live_own:
            record[15] = self.live_own[word]
        return bytes(record)

    def state(self, word):
        """The model's state with his record as the bench shows it (a shallow copy; nothing is written back)."""
        state = card_state(self.model.state, self.live_records, self.team_tactics)
        players = list(state.players)
        players[word] = self.record(word)
        state.players = players
        return state

    def card(self, word, *, with_code=True):
        from goal2.game.player_card import card
        state = self.state(word)
        value = card(state, word, self.model.goaldat, in_match=True)   # [T380]
        if word not in self.live_records and word in self.injured:
            value["health"] = "INJURED — live match"
            value["readiness"] = "INJURED — live match"
        if word in self.marking or word in self.live_marking:
            value["mark"] = self.mark_text(word) + (self.mark_code(word) if with_code else "")
        return value

    # The pairs.
    def pair_of(self, word):
        return next((p for p in self.chosen if word in p), None)

    def enter(self, word):
        """Enter on a player: mark him; Enter on one of the other group makes the pair (either order); Enter on him
        again drops the mark; Enter on a player of a chosen pair with nobody marked drops that pair. Returns what
        happened, for the screen's line."""
        if not self.takes_substitutions:
            return "unavailable"
        if self.first is None:
            pair = self.pair_of(word)
            if pair is not None:
                self.chosen.remove(pair)
                return "dropped"
            self.first = word
            return "marked"
        if self.first == word:
            self.first = None
            return "unmarked"
        if (self.first in self.eleven) == (word in self.eleven):
            self.first = word
            return "marked"
        off, on = (self.first, word) if self.first in self.eleven else (word, self.first)
        self.chosen = [p for p in self.chosen if p[0] != off and p[1] != on] + [[off, on]]
        self.first = None
        return "paired"

    # R, C and S09.
    def reposition(self, word, step=1):
        """R: the next of the fourteen positions, Shift+R the previous (as S08's `set_position`), sent with the answer."""
        self.positions[word] = (self.position(word) + step) % 14

    def club_position(self, word):
        """C: his club position +7 (as S08's `club_position`), sent with the answer."""
        self.positions[word] = self._base_record(word)[7]

    def own_tactic(self, word, element):
        """Enter on S09's line `element` 1..4: the original's cycle (DesktopModel.own_tactic, F010 `1771:4B61`):
        the team's -> his own, clear -> his own, set -> the team's."""
        team = self.team_tactics
        bit = self.record(word)[15]
        own, value = 1 << (element + 3), 1 << (element - 1)
        if not bit & own:
            bit = (bit | own) & ~value
        elif not bit & value:
            bit |= value
        else:
            bit = (bit & ~own & ~value) | (team & value)
        self.own[word] = bit & 255

    def mark_choices(self):
        """S09's mark line: unchanged, nobody, or one of their outfield players (slots 2..11, as 1771:49B8 offers
        them; the keeper, slot 1, is not). [confirmed: goal2-archaeology docs/engine-study/tactics.md, 49B8]"""
        return [None, 0] + self.opponents[1:11]

    def step_mark(self, word):
        choices = self.mark_choices()
        now = self.marking.get(word)
        following = choices[(choices.index(now) + 1) % len(choices)] if now in choices else choices[1]
        if following is None:
            self.marking.pop(word, None)
        else:
            self.marking[word] = following

    def mark_text(self, word):
        # Targets live in S.MARKING, not the20-byte record. Retain their event
        # cache, but stale target labels cannot override a fresh keeper/zone state.
        if word in self.live_records and (self.position(word) < 2 or
                (word not in self.marking and self._base_record(word)[16] & 0x40)):
            from goal2.game.player_card import card
            return card(self.state(word), word, self.model.goaldat)["mark"]
        mark = self.marking.get(word, self.live_marking.get(word))
        if mark is None and word in self.default_marks:
            # [confirmed: 49B8's first state shows the match's own pick; owner playtest, 2026-12-03; T309] the opponent
            # the engine marks with (man to man), by name, as mark-named-opponent.png (`J Yusuf`); mark_role has his role
            mark = self.default_marks[word][0]
            if mark:
                return full_name(self.model, mark)
            if word in self.live_records:   # no man: the card's own word for the team's marking (`zonal`)
                from goal2.game.player_card import card
                return card(self.state(word), word, self.model.goaldat, team_tactics=self.team_tactics)["mark"] or "—"
            return "—"
        if mark is None:
            return "—"
        # [confirmed: mark-protect-zone.png, player_card's `Protect zone P`; 49B8's protected zero; T309] not "nobody"
        return PROTECT_ZONE if mark == 0 else full_name(self.model, mark)

    def mark_code(self, word):
        """[designed: owner playtest, 2026-12-20] The marked opponent's role code in brackets, as the squad strip prints
        it (`roles.role`), for the card's mark row; '' where the row names nobody."""
        if word in self.live_records and (self.position(word) < 2 or
                (word not in self.marking and self._base_record(word)[16] & 0x40)):
            return ""   # the row shows the card's own word (a keeper, the protected zone), not an opponent
        mark = self.marking.get(word, self.live_marking.get(word))
        if not mark:
            return ""
        role = next((r for m, r in self.default_marks.values() if m == mark), None)
        players = self.model.state.players
        if role is None and mark < len(players):
            # [derived: the same record byte +6 mark_role reads, as the match began] a chosen opponent's role
            role = players[mark][6]
        if role is None:
            return ""
        from goal2.game import roles
        code = roles.role(self.model.state, role)[0]
        return f" ({code})" if code != "?" else ""

    def mark_role(self, word):
        """[confirmed: mark-named-opponent.png, `sweeper` under the mark line; T309] The marked opponent's role: as the
        stop gave it, else his record's; "" with no named mark."""
        mark = self.marking.get(word, self.live_marking.get(word))
        if mark is None:
            mark = self.default_marks.get(word, (0, None))[0]
        if not mark:
            return ""
        role = next((r for m, r in self.default_marks.values() if m == mark), None)
        players = self.model.state.players
        if role is None and mark < len(players):
            # [derived: the same record byte +6 decision_marks reads, as the match began] a chosen opponent's role
            role = players[mark][6]
        if role is None:
            return ""
        from goal2.game import roles
        names = roles.names(self.model.state)
        return names[role] if 0 <= role < len(names) else ""

    # The answer.
    def own_tactics(self):
        out = {}
        for word, byte in self.own.items():
            before = (self._base_record(word)[15] if word in self.live_records else
                      self.live_own.get(word, self._base_record(word)[15]))
            changes = {}
            for element in (1, 2, 3, 4):
                own, value = 1 << (element + 3), 1 << (element - 1)
                old = bool(before & value) if before & own else None
                new = bool(byte & value) if byte & own else None
                if old != new:
                    changes[element] = new
            if changes:
                out[word] = changes
        return out

    def value(self):
        """What the engine receives: the pairs, with the other changes when there are any. Before extra time,
        nothing (play on)."""
        if self.context not in ("half_time", "substitution", "pause"):
            return []
        pairs = [list(p) for p in self.chosen] if self.takes_substitutions else []
        positions = {w: c for w, c in self.positions.items()
                     if c != (self._base_record(w)[6] if w in self.live_records else self.at_kick.get(w))}
        marking = {w: m for w, m in self.marking.items() if w in self.eleven}
        own = self.own_tactics()
        if not (positions or marking or own):
            return pairs
        return {"substitutions": pairs, "positions": positions, "marking": marking, "own_tactics": own}

    def counter(self, left=None):
        left = self.left if left is None else left
        if self.friendly and left != 0:
            return UNLIMITED
        return NO_MORE if left == 0 else f"substitutions left {left}"


class RequestButton(QPushButton):
    """The explicit request or cancel button: one row of the cells, its text between a cell's edges. [designed: T203; T212 on the cells]"""

    def __init__(self):
        super().__init__()
        # [designed: owner playtest] The bench owns Space and Esc after a mouse request.
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def sizeHint(self):
        return QSize(int(BUTTON_COLS * cells.cell_w(self)), cells.row_px(self))

    def minimumSizeHint(self):
        return self.sizeHint()


def build_bench_layout(screen, count, choose, request):
    """[designed: T259, T241] The approved S19 layout for either bench controller."""
    body = Cells(BODY_COLS, BODY_ROWS, "benchBody")
    screen.body_layout.addWidget(body, 1)
    screen.area = body
    body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
    title_at = CornerBlock.COLS + 1
    status_at = LEFT_COLS - COUNTER_COLS
    title_cols = status_at - title_at
    subtitle = body.text("tactics & subs", "sub", title_at, 0, title_cols)
    colour(subtitle, theme.HEADING)
    body.put(StencilTitle("Players", 3, columns=title_cols), title_at, 1, title_cols, HEAD_ROWS - 1)   # [T403] a row for its tail
    # [confirmed: T156-R1 step 124] Mode and remaining substitutions each have a visible box.
    screen.mode_label = CellLabel("", "h1")
    colour(screen.mode_label, theme.VALUE)
    body.put(_boxed_readout(screen.mode_label, MODE_COLS), status_at, 0, MODE_COLS)
    screen.counter = CellLabel("", "benchCounter")
    body.put(_boxed_readout(screen.counter, COUNTER_COLS), status_at, 1, COUNTER_COLS)
    screen.request_button = RequestButton()
    # [designed: T203] Explicit theme contrast; native buttons otherwise
    # inherit white text while retaining their native near-white background.
    # [designed: T212] no padding: the button is a row of cells and its text is centred in it.
    screen.request_button.setStyleSheet(
        f"QPushButton {{color:{theme.TEXT_BRIGHT};background-color:{theme.GROUND};border:2px solid {theme.FRAME};padding:0px;}}"
        f"QPushButton:disabled {{color:{theme.TEXT_BRIGHT};background-color:{theme.FRAME_DARK};border-color:{theme.FRAME_DARK};}}"
        f"QPushButton:focus,QPushButton:hover {{color:{theme.GROUND};background-color:{theme.HIGHLIGHT};border-color:{theme.VALUE};}}")
    if request is not None:
        screen.request_button.clicked.connect(request)
    else:
        screen.request_button.hide()
    body.put(screen.request_button, status_at - BUTTON_COLS, HEAD_ROWS - 1, BUTTON_COLS)
    screen.context = CellPara("", "benchMetadata")
    body.put(screen.context, status_at, 2, COUNTER_COLS, HEAD_ROWS - 2)
    screen.card = GridCard(segmented_bars=True)
    body.put(screen.card, 0, CARD_AT, GridCard.COLS, GridCard.ROWS)
    # [designed: T259] All three rows under the card carry feedback, including the longest refusal.
    screen.note = CellPara("", "benchFeedbackText")
    colour(screen.note, theme.VALUE)
    body.put(screen.note, 0, FEEDBACK_AT, GridCard.COLS, FEEDBACK_ROWS)
    screen.strip = BenchStrip(STRIP_COLS, count=count)
    screen.strip.chosen.connect(choose)
    body.put(screen.strip, STRIP_AT, 0, STRIP_COLS, BODY_ROWS)


class BenchScreen(Screen):
    shows_title_bar = False   # [designed: #673, #674, T259]
    """S19. `mode`: "now", "request", "view", or "refused" (the engine's report, shown until a key)."""
    GRID = True   # [designed: T212] laid out on the 16 x 32 grid, no card

    def __init__(self, window, model, answer, *, mode=None, names=("", ""), back=None, report=None, apply=None, request=None):
        self.mode = mode or ("refused" if report is not None else "view" if answer.context not in ("half_time", "substitution", "pause")
                             else "now" if answer.now else "request")
        self.escape_text = {"now": "match menu", "request": "match menu", "view": "match menu",
                            "refused": "back to the match"}[self.mode]
        self.title = f"{names[0]} v {names[1]} · players"
        super().__init__(window)
        self.model, self.answer, self.names, self.back, self.report = model, answer, names, back, report
        self.row = 0
        self.message = ""
        self.apply = apply
        self.request = request
        self._request_desired = None
        self.pending = False
        self.editing = False      # the name line is open (F2)
        self.feedback_report = None
        self.cue_timer = QTimer(self)
        self.cue_timer.setInterval(CUE_PHASE_MS)
        self.cue_timer.timeout.connect(self._blink_cue)
        self._cue_lit = True
        self._build()
        if self.mode != "refused":
            self.bind((Qt.Key.Key_Up,), "", lambda: self.move(-1), captions=("",), shown=False)
            self.bind((Qt.Key.Key_Down,), "", lambda: self.move(1), captions=("",), shown=False)
            self.bind((), "player", None, captions=("↑", "↓"))
            # [confirmed: t156-124-halftime-bench.png, T156-R1 step 124] the original's bottom line lists F2-new name first,
            # then R,C-reposition and T-tactics; [designed: owner, 2026-12-05, #1078; T318] the name line is S08's.
            if hasattr(model, "rename_player"):
                self.bind((Qt.Key.Key_F2,), "new name", self.new_name)
            self.bind((Qt.Key.Key_R,), "next position", self.reposition)
            self.bind((), "previous position", None, captions=("Shift+R",))   # [T301] as S08's
            self.bind((Qt.Key.Key_C,), "club position", self.club_position)
            self.bind((Qt.Key.Key_T,), "his tactics", self.his_tactics)
        # [designed: owner, 2026-11-27, #862/T241] Enter's wording sits on the key line, as the original's
        # `◄┘-take off this player` does, not in a hint box under it.
        self.enter_bar = self.bind((), "", None, captions=("Enter",))
        # [designed: owner, 2026-12-03, #1060; T314] The five action keys are wider than a row, and this is the owner's
        # second way: "its rarer actions move to a second row shared with the global keys". [confirmed:
        # t156-124-halftime-bench.png] The original prints Enter's action before Esc on one line. So the Enter action
        # starts the shared row by design, whatever its wording, and the player's keys (F2, R, C, T) keep the row above.
        self.enter_bar.new_row = True
        self.set_enter("Back to the match" if self.mode == "refused" else "", self.escape if self.mode == "refused" else self.press)
        last_on_the_bar(self, self.escape_text)
        if self.mode == "refused":
            self.set_enter("Back to the match", self.escape)
        elif self.answer.requested:
            self.message = ESC_KEEPS_REQUESTED
        self.refresh()

    def _build(self):
        build_bench_layout(self, max(20, len(self.answer.words())), self.click_row, self.toggle_request)

    # What is shown.
    def current(self):
        words = self.answer.words()
        self.row = max(0, min(self.row, len(words) - 1))
        return words[self.row] if words else None

    def refresh(self):
        from goal2.game import roles
        answer = self.answer
        if self.mode == "refused":
            self.mode_label.setText(REFUSED)
        elif self.mode == "view":
            self.mode_label.setText(VIEW)
        elif self.mode == "now":
            self.mode_label.setText(MAKE_NOW if answer.context == "half_time" else
                                    "SUBSTITUTION OPPORTUNITY" if answer.opportunity_visible else
                                    "SUBSTITUTION CONFIRMED")
        elif answer.can_request_substitution:
            self.mode_label.setText("SUBSTITUTION REQUESTED" if answer.substitution_requested else "REQUEST SUBSTITUTION")
        else:
            self.mode_label.setText("SUBSTITUTIONS ONLY AT STOPPAGES")
        self.request_button.setVisible(answer.can_request_substitution)
        self.request_button.setEnabled(answer.can_request_substitution and not self.pending)
        self.request_button.setText("Cancel request" if answer.substitution_requested else "Request substitution")
        left = self.report["substitutions_left"] if self.report is not None else None
        self.counter.setText(answer.counter(left))
        names = self.names
        from goal2.ui.pitch import HOME
        context_text = ("match stopped" if answer.context == "substitution" and not answer.opportunity_visible
                        else TIMES.get(answer.context, answer.context))
        self.context.setText(f"{context_text} · {names[HOME]} {answer.score[HOME]}-"
                             f"{answer.score[1 - HOME]} {names[1 - HOME]} · {answer.minute}′"
                             )
        table = roles.tables(self.model.state)
        off = {p[0] for p in answer.chosen}
        on = {p[1] for p in answer.chosen}
        rows = []
        marks = {}
        for i, word in enumerate(answer.words()):
            code, line = roles.role(self.model.state, answer.position(word), cache=table)
            mark = OFF if word in off else ON if word in on else MARKED if word == answer.first else ""
            marks[i] = mark.strip()
            rows.append((code, line, full_name(self.model, word)))
        heading = self.model.goaldat.country_names[self.model.state.managed_country]
        self.strip.show_rows(heading, rows, self.row, len(answer.eleven) == 11,
                             injured={i for i,w in enumerate(answer.words()) if w in answer.injured},marks=marks)
        word = self.current()
        if word is not None:
            self.card.set_card(answer.card(word))
        self.note.setText(self.line())
        self._refresh_hint()
        self._sync_enter_caption()
        self._sync_cue()

    def _sync_cue(self):
        """Blink only when this visible squad can make another immediate swap."""
        available = (self.mode == "now" and self.answer.takes_substitutions
                     and self.answer.left > 0 and not self.pending
                     and (self.answer.context == "half_time" or self.answer.opportunity_visible))
        if available and self.isVisible():
            if not self.cue_timer.isActive():
                self._cue_lit = True
                self.cue_timer.start()
        else:
            self.cue_timer.stop()
            self._cue_lit = True
        colour(self.mode_label, MAKE_NOW_GREEN if available and self._cue_lit
               else "transparent" if available else theme.VALUE)

    def _blink_cue(self):
        self._cue_lit = not self._cue_lit
        self._sync_cue()

    def showEvent(self, event):
        super().showEvent(event)
        self._sync_cue()

    def hideEvent(self, event):
        self.cue_timer.stop()
        super().hideEvent(event)

    def closeEvent(self, event):
        self.cue_timer.stop()
        super().closeEvent(event)

    def line(self):
        """The line under the mode: the refusal's reason, the pairs chosen, or what the screen waits for."""
        answer = self.answer
        if self.pending and self._request_desired is not None:
            return "Confirming substitution request. The match remains paused; no player is selected."
        if self.pending:
            return "Applying substitution. Waiting for the game to confirm the changed squad."
        if self.mode == "refused":
            return "Not made: " + "; ".join(f"{full_name(self.model, b)} on for {full_name(self.model, a)} off: "
                                            f"{('the change was not confirmed' if why == 'not made by the original' else why)}"
                                            for a, b, why in self.report["refused"]) + "."
        if self.mode == "view":
            return "The route takes no substitution before extra time: play on from the match menu."
        parts = []
        if self.feedback_report:
            report = self.feedback_report
            if report["made"]:
                parts.append("Made: " + "; ".join(f"{full_name(self.model,b)} on for {full_name(self.model,a)} off"
                                               for a,b in report["made"]) + ".")
            if report["refused"]:
                parts.append("Not made: " + "; ".join(f"{full_name(self.model,b)} on for {full_name(self.model,a)} off: "
                    + ("change not confirmed" if why == "not made by the original" else why)
                    for a,b,why in report["refused"]) + ".")
        if self.mode == "request":
            parts.append("Enter cancels the pending request." if answer.can_request_substitution and answer.substitution_requested
                         else "Enter requests the next substitution opportunity; choose players only at that stop."
                         if answer.can_request_substitution else
                         "Substitutions require half-time or an offered stoppage. Tactical changes are available here.")
        if answer.refused:
            parts.append(f"The original refused the eleven: {answer.refused}.")
        if answer.chosen:
            parts.append(("Requested: " if self.mode == "request" else "Chosen: ")
                         + ", ".join(f"{full_name(self.model, a)} off, {full_name(self.model, b)} on"
                                     for a, b in answer.chosen))
        if answer.first is not None:
            other = "a player of the bench" if answer.first in answer.eleven else "a player of the eleven"
            parts.append(f"{full_name(self.model, answer.first)} is marked: Enter on {other} makes the pair.")
        if self.message:
            parts.append(self.message)
        if not parts:
            parts.append("Select both players to make the substitution here, before Play." if self.mode == "now"
                         else "Substitutions require a legal stoppage.")
        return " ".join(parts)

    def enter_hint_text(self):
        if getattr(self, "answer", None) is None:
            return ""             # Screen.__init__ draws the bar before the bench is set
        if self.pending and self._request_desired is not None:
            return "Confirming request"
        if self.pending:
            return "Confirming request..." if self._request_desired is not None else "Applying substitution..."
        if self.editing:
            return "Give this name"
        if self.mode == "refused":
            return "Back to the match"
        if self.mode == "view":
            return ""
        word = self.current()
        answer = self.answer
        if word is None:
            return ""
        if answer.first is None and answer.pair_of(word) is not None:
            return "Cancel substitution request" if self.mode == "request" else "Cancel this substitution"
        if answer.first == word:
            return "Unmark this player"
        if self.mode == "request":
            if answer.can_request_substitution:
                return "Cancel substitution request" if answer.substitution_requested else "Request substitution"
            return "Substitutions only at a stoppage"
        # [confirmed: squad-substitution-take-off.png, -put-on.png] the original's prompt
        return "Take off this player" if word in answer.eleven else "Put on this player"

    def _refresh_hint(self):
        """[designed: owner, 2026-11-27, #862/T241] Enter's wording is on the key line, so the hint item under the
        bar stays hidden; `_sync_enter_caption` keeps the bar's entry in step."""
        hint = getattr(self, "enter_hint", None)
        if hint is not None:
            hint.setVisible(False)
        text = getattr(self, "enter_text", None)
        if text is not None:
            text.setText("")

    def _sync_enter_caption(self):
        """The Enter entry on the key line says what Enter does here, per state."""
        bar = getattr(self, "enter_bar", None)
        if bar is None:
            return
        caption = self.enter_hint_text()
        if bar.text != caption:
            bar.text = caption
            if getattr(bar, "label", None) is not None:
                bar.label.setText(caption)

    # Keys.
    def handle_key(self, key):
        if self.pending and key != Qt.Key.Key_F1:
            return True
        if self.mode == "refused" and key != Qt.Key.Key_F1:
            self.escape()
            return True
        if self.editing:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.give_name()
                return True
            if key == Qt.Key.Key_Escape:
                self.close_name()
                return True
            return super().handle_key(key) if key == Qt.Key.Key_F1 else True
        return super().handle_key(key)

    def move(self, step):
        if self.pending or self.editing: return
        self.row = max(0, min(len(self.answer.words()) - 1, self.row + step))
        self.message = ""
        self.refresh()

    def click_row(self, index):
        if self.pending or self.editing: return
        if index == self.row:
            return self.press()
        self.row = index
        self.refresh()

    def press(self):
        """Enter: take off or put on (a pair once both are chosen), or drop a chosen pair; with the name line open, give the name."""
        if self.pending: return
        if self.editing:
            return self.give_name()
        word = self.current()
        if word is None or self.mode == "view":
            return
        self.message = ""
        if self.answer.can_request_substitution and self.request is not None:
            return self.toggle_request()
        if not self.answer.takes_substitutions:
            self.message = "Substitutions are available only at a legal stoppage."
            self.refresh()
            return
        action = self.answer.enter(word)
        if action == "paired" and self.apply is not None:
            self.pending = True
            self.refresh()
            self.apply(self)
        else:
            self.refresh()

    def toggle_request(self):
        """[designed: T203/#662] Player Enter and explicit button share one latch edit."""
        if self.pending or not self.answer.can_request_substitution or self.request is None:
            return
        self._request_desired = not self.answer.substitution_requested
        self.pending = True
        self.refresh()
        self.request(self, self._request_desired)

    def new_name(self):
        """F2: the card's name line, as S08's. [designed: T318] A rename is the rebuild's own name for the player, not a record of
        the stopped match, so it is allowed at every stop and in every mode the keys are bound in."""
        if self.pending or self.editing:
            return
        word = self.current()
        if word is None:
            return
        self.editing = True
        self.card.edit_name(True, self.model.goaldat.player_names[word])
        self.refresh()

    def give_name(self):
        word = self.current()
        try:
            self.model.rename_player(word, self.card.name_line.edit.text())
        except ValueError as exc:
            self.message = str(exc)
            self.note.setText(self.line())
            return
        self.close_name()

    def close_name(self):
        self.editing = False
        self.card.edit_name(False)
        self.window_.setFocus()
        self.message = ""
        self.refresh()

    def reposition(self):
        if self.pending or self.editing: return
        word = self.current()
        if word is not None and self.mode != "view":
            from goal2.ui.s08_squad import shift_held
            self.answer.reposition(word, -1 if shift_held(self.window_) else 1)
            self.refresh()

    def club_position(self):
        if self.pending or self.editing: return
        word = self.current()
        if word is not None and self.mode != "view":
            self.answer.club_position(word)
            self.refresh()

    def his_tactics(self):
        if self.pending or self.editing: return
        from goal2.ui.s09_player_tactics import PlayerTacticsScreen
        word = self.current()
        if word is not None:
            self.window_.push(PlayerTacticsScreen(self.window_, self.model, word, bench=self.answer))

    def escape(self):
        """Esc: back to S15 at a break; back to the pitch during play (the answer goes with it); after a refusal,
        back to the match; with the name line open, close it."""
        if self.pending: return
        if self.editing:
            return self.close_name()
        if self.back is not None:
            return self.back()
        return self.window_.pop()

    def applied(self, answer, report):
        """[designed: T188b] Only the engine's new stopped decision changes the list/counter."""
        self.answer = answer
        self.pending = False
        self.feedback_report = report
        desired, self._request_desired = self._request_desired, None
        self.message = ""
        if desired is not None:
            self.message = ("SUBSTITUTION REQUESTED" if desired else "Substitution request cancelled.") if answer.substitution_requested is desired else (NO_MORE if answer.left == 0 else "The game did not accept that request; the actual state is shown.")
        self.refresh()

    def shown(self):
        """Back from S09: the card again (his tactics or mark may have changed)."""
        self.refresh()
