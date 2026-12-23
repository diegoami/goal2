"""S17 Pitch: your own friendly, watched in the main window, with the commentary always beside it.

[designed: owner, 2026-11-03, #526 decision 2; docs/design/ui-2026-11 S17 and its mockup s17-pitch.html; T166, #540]
The screen shows the engine's pitch samples and events, in order, paced by its own acknowledgements, and the match the
player watched is the match the engine published. It drives nothing: `MatchController` reads the bridge
(`goal2.game.watched_jobs.WatchedJobs`, docs/watched-jobs.md) on the window's thread and never waits on the engine.

- **Shows** [confirmed: T156-R1 steps 45-192, t156-045-kick-off.png, t156-066-injury-and-booking.png, match-commentary.png;
  designed: owner, 2026-11-25, #862] the original's top band: the score box (the home side over `versus` over the away side,
  each name run out with dashes and its goals boxed on its row), the frame of the kind of match with the last three events,
  and the big clock, the minutes left in large blocky digits at the right (`Clock`, line-art, #675). Under it the pitch (goal2/ui/pitch.py) down to
  the key line, and the commentary beside it (owner decision 2), with what the bench or a key said and your side's colour at
  its foot.
- **Keys** [confirmed: E031 C39-C40, C08; T156-R1 steps 45, 267; the capture's bottom line, `↑↓-display ↔-speed»»»»»»
  R-result spacebar-commentary F9-♫ Esc,↵-bench`]: **←→** the speed, the six `SPEEDS` of goal2/desktop/match_view.py, its
  chevrons in the key's caption as the original prints them; **↑↓** the display (the original's five marks); **Space** pauses
  and enlarges the commentary (Space/Enter resumes, owner #597); **R** quick result; **F9** sound (♫); **Esc** / **Enter**
  the bench.
- **Pacing** [designed: T102, kept by the bridge]: a sample is acknowledged once the pitch has painted it, so the
  engine never runs more than `LEAD` samples ahead of what was drawn. **R** stops the pacing: every sample is
  acknowledged as it arrives and the screen says *HANG ON A TICK* where *R result* was, as the original does
  [confirmed: t156-267-quick-hang-on.png]; the pitch keeps the last sample it drew. On the native route R also gives the
  engine the original's quick result (`native_pitch.NativePitchScreen.quick_result`, T378).
- **F9** [designed: T166]: goal2 has no sound; the key says so and does nothing else.
- **The stops** [designed: T167, #541; docs/design/ui-2026-11 §1, the match day]: the controller holds a stop once every
  sample before it is shown, and the match day (goal2/ui/match_day.py) shows it: half time and the menu before extra
  time on S20 then S15, a set-piece taker and the shoot-out order on S16, a substitution opportunity on S18 then
  S15, the pause Esc or Enter asks for on the bench S19 [designed: T180, #574]. Its answer is the one the engine
  receives, sent once through the bridge; no stop keeps a default answer.
- **The notices** [designed: T180; confirmed: t156-149-opponent-substitution.png]: the other side's substitution
  stops the display on S18 (on the key line, owner 2026-11-27) until a key, as the original's notice, while the engine waits
  within its pacing; a quick result shows none. A bench answer's report (`WatchedJobs.reports`) that refuses a pair
  holds the display the same way and shows S19 with the engine's reason until a key; made and requested pairs are
  noted under the commentary.
- **Goals** [designed: T181, #575; confirmed: T156-R1 175–178]: after the goal's sample is painted, S18 asks for
  replay and saving. Playback redraws only recorded painted samples, with the live display held; automatic replay
  skips the first question. Quick result asks neither. The recording's bound and format are in `replays.py`.
- **Full time** publishes through the bridge, then the match day shows S20 and S15. Closing the window during a match
  cancels it through the bridge (`Window.closeEvent` calls `closing`): nothing is published.

[designed: owner #636] Standalone requests have their own authoritative pending badge. Timed opportunity
notices are distinct from legal substitution menus; UI Esc accepts, and deadline expiry sends no key.
No player pair is chosen or queued by a request or notice. Only a returned legal stop enables S19.

The bridge is the match day's, one for the window's life (D3, #527): the controller starts its match on it and never
closes it [designed: T167, replacing T166's bridge per match].
"""
from __future__ import annotations

import copy
import time

from PySide6.QtCore import QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from goal2.desktop.match_view import MAX_BACKLOG, PLAYBACK_RATE, Display
from goal2.desktop.pygame_viewer import MARKS
from goal2.ui import cells, theme
from goal2.ui.cells import CellLabel, CellPara, Cells, FittedCellLabel
from goal2.ui.corner_block import CornerBlock
from goal2.ui.frame import Frame, PanelOutline
from goal2.ui.kits import for_fixture
from goal2.ui.pitch import HOME, PitchWidget, side_colour
from goal2.ui.readable_text import Excerpt, recent_cells
from goal2.ui.screen import Clickable, Screen
from goal2.ui.squad_card import colour

TICK_MS = 4            # the controller's poll; the fastest speed shows 240 samples a second [designed: T166]
COMMENTARY_ROWS = 15   # the lines the commentary box shows [designed: s17-pitch.png, the box's height]
# [designed: T212; owner, 2026-11-25, #862; confirmed: t156-045-kick-off.png] S17 on the 16 x 32 grid, in cells (90 columns, the 25 rows
# between the title row and the two key rows). The original's top band, four rows: the score box at the left (a rule, then the home side,
# `versus` and the away side, each side's goals boxed on its row), the frame of the kind of match (its rule and the last three events),
# the clock at the right. The pitch under it down to the key line (64 x 21 cells; the field keeps the size it had in 18 rows, 1024 x 576,
# the mockup's 1000 x 560 to the cell, and the three rows it gains are surround: no dead band above the key line), and the commentary in
# a frame at its right (25 columns, a cell apart, a row lower), what the bench or a key said and your side's colour at its foot. The
# reading pause's banner takes the band's rows.
BODY_COLS, BODY_ROWS = theme.COLS, theme.ROWS - Screen.KEY_ROWS
HEAD_ROWS = 4             # the rule, then the home side, `versus`, the away side beside the last three events; the clock's height
EVENT_ROWS = HEAD_ROWS - 1
SIDE_COLS = 15            # a country's name: the longest is 15 characters, run out with dashes to 15 (`NORWAY---------`)
DIGIT_COLS = 3
SCORE_COLS = SIDE_COLS + 1 + DIGIT_COLS + 1   # the name, a cell, the goals' box, a cell for the frame's side
SCORE_AT = CornerBlock.COLS + 1
CLOCK_COLS = 7            # two digits of three cells a cell apart (t156-045-kick-off.png: the two boxes)
KIND_AT = SCORE_COLS      # the frame of the kind of match touches the score box, as the original's (t156-045-kick-off.png)
KIND_COLS = BODY_COLS - SCORE_AT - SCORE_COLS - CLOCK_COLS
PITCH_AT = CornerBlock.ROWS
PITCH_COLS, PITCH_ROWS = 64, BODY_ROWS - PITCH_AT
FIELD_ROWS = 18           # the rows the field's drawing takes, centred in the pitch's (T212's size, T179/#573 own the drawing)
COMMENTARY_AT = PITCH_COLS + 1
COMMENTARY_COLS = BODY_COLS - COMMENTARY_AT
READING_AT = 49   # [derived: match-commentary.png] The reading panel starts just beyond midfield.
COMMENTARY_FRAME_ROWS = PITCH_ROWS - 1   # a row under the pitch's top, down to the key line
INNER_ROWS = COMMENTARY_FRAME_ROWS - 1   # under the frame's rule: the commentary, what was said, your side
HANG_ON = "HANG ON A TICK"   # [confirmed: t156-267-quick-hang-on.png, "HANG ON"; T156-R1 step 2's full words]
NO_SOUND = "F9: goal2 has no sound, so the key does nothing."
REQUESTED = "Bench requested: the bench opens when the original stops for it."
# The stops' words. [confirmed: E031 C40-C41, C44-C46b; goal2/desktop/match_view.py `Display.board`]
STOPS = {"half_time": "HALF TIME", "substitution": "SUBSTITUTION OPPORTUNITY", "pause": "PAUSE",
         "substitution_opportunity": "SUBSTITUTION OPPORTUNITY", "extra_time": "EXTRA TIME", "shootout_order": "PENALTY SHOOT-OUT",
         # [T381] every stop the native route answers has its words: a context's identifier never reaches the commentary
         "set_piece": "SET PIECE TAKER", "post_match": "MATCH REVIEW", "pre_match": "BEFORE KICK-OFF"}
# Every decision the match day answers is held for its screens [designed: T167; T180]: S20/S15, S16, S18 and S19.
STOPS_SHOWN = ("half_time", "extra_time", "set_piece", "shootout_order", "substitution", "pause")
BENCH = ("half_time", "pause", "substitution")   # [confirmed: watched_match.BENCH_CONTEXTS]


def suggested_captain(state):
    """The original's best leader in the eleven, as T143 picks it (`best_leader`), on the Python route's records; None
    when nobody is available: the original then picks at kick-off [designed: T143]."""
    eleven = set(state.starting_eleven or state.managed_squad[:11])
    return best_leader(state.players, [w for w in state.managed_squad if w in eleven])


def best_leader(players, eleven):
    """T143's rule over player records: the eleven in squad order, the available players (positive signed energy,
    status elements 8, 6 and 3 clear), leadership the Pascal remainder of (rating - profile) / 8 as a word, halved
    below 21, the first of equals [derived: F029, archaeology 2ec0fff4; 0791:1F3C, 1771:3216; goal2/core/views.py
    `_captain_recommendation`, which reads the same records from the Core's memory and needs Unicorn to import]."""
    best_word, best = None, 0xFFFF
    for word in eleven[:11]:
        player = players[word]
        energy = player[0x0E] - 256 if player[0x0E] > 127 else player[0x0E]
        if energy <= 0 or any(player[0x10] >> (element - 1) & 1 for element in (8, 6, 3)):
            continue
        difference = player[3] - player[5]
        leadership = (difference - int(difference / 8) * 8) & 0xFFFF
        if player[1] < 21:
            leadership //= 2
        if (best - 0x10000 if best > 0x7FFF else best) < 0 or best < leadership:
            best_word, best = word, leadership
    return best_word


def engine_fixture(pending):
    """The engine's fixture of a scheduled one, as today's WatchedController makes it (its kind kept)."""
    from goal2.engine.original_match import Fixture
    return Fixture(pending.side_a, pending.side_b, int(pending.fixture_id.split(":")[1]), pending.kind)


class MatchController:
    """One watched match over the match day's bridge: what the screen shows, and the acknowledgements and answers it
    sends.

    `tick(now)` polls the bridge's events and samples, acknowledges what the pitch drew (`drawn`), holds a stop once
    every sample before it has been shown (`stop`, answered by `answer_stop`), and selects the next sample when it is
    due. It never blocks: every call is the bridge's bounded poll."""

    def __init__(self, model, pending, bridge, *, quick=False, live_players=False, substitution_control=False):
        if type(live_players) is not bool:
            raise ValueError("live_players must be boolean")
        self.live_players = live_players
        if type(substitution_control) is not bool: raise ValueError("substitution_control must be boolean")
        self.substitution_control = substitution_control
        self.selected_bench = None
        self.substitution_requested = False
        self.model = model
        self.pending = pending
        self.display = Display("s17")
        self.events = []          # every event the bridge returned, in order
        self.released = 0         # how many of them the screen shows
        self.drawn = -1           # the last sample the pitch painted
        self.acked = -1           # the last sample acknowledged to the bridge
        self.quick = bool(quick)
        self.commentary_paused = False   # [designed: owner #597] reading holds polling and frame acknowledgements
        self.answered = []        # the stops answered, by context
        self.choices = []         # (context, the answer sent) of every stop answered, in order
        self._bench_requested = False
        self.requests = 0         # the bench requests sent (Esc, Enter)
        self.note = HANG_ON if quick else ""
        self.given = bridge       # the match day's bridge: kept open after the match (D3)
        self.bridge = None
        self.token = None
        self.outcome = None
        self.error = None
        self.finished = False
        self.stop = None          # the decision the match waits on, once every sample before it is shown
        self.notice = None        # the other side's substitution shown on S18, the display held until a key
        self.refusal = None       # an answer's report that refused a pair, shown on S19 until a key
        self._dropped_pauses = 0
        self.edit_pending = False
        self.edit_report = None
        self._editing = False
        self.reports = []         # the engine's reports of the bench answers, in order
        self._expected = None     # the report the last bench answer waits for (its index in the bridge's reports)
        self._scanned = 0         # the shown events already looked at for a notice
        self.lineup = None        # the latest pitch sample's players (the opponents' eleven for S09's mark line)
        self.lineup_at = 0        # its watermark: the events before it
        from goal2.ui.replays import GoalWindow
        self.goal_window = GoalWindow()
        self.goal = None          # [designed: T181] a goal once its sample has actually been painted
        self._goal_scanned = 0
    def _send(self, kind, value):
        self.display.accept(["s17", self.display.sequence, kind, value])

    def start(self):
        """Kick-off: the bridge plays the fixture with the pitch samples, the bench and the player prompts."""
        from goal2.desktop.watched import pitch_identity
        self._send("start", pitch_identity(self.model, self.pending))
        self._send("pitch", {"rate": PLAYBACK_RATE})
        options = dict(delay_byte=0, record_draws=True, frames=True, bench=True, prompts=True)
        if self.live_players:
            options["live_players"] = True
        if self.substitution_control:
            options["substitution_control"] = True
        if self.pending.kind == 1:
            self.token = self.given.start(engine_fixture(self.pending), **options)
        else:
            # [designed: T176] a qualifier is the competitive match on the owner's CompetitiveJobs
            self.token = self.given.start(**options)
        self.bridge = self.given

    @property
    def running(self):
        return self.bridge is not None and not self.finished

    # The poll.
    def tick(self, now):
        """One bounded step; True when the pitch has a new sample to paint."""
        if not self.running or self.commentary_paused:
            return False
        try:
            return self._tick(now)
        except Exception as exc:
            self.error = str(exc)
            self.cancel()
            return False

    def _tick(self, now):
        # [designed: T181] painted() can discover a goal on the last sample. Hold that acknowledgement as well
        # as polling until its questions finish, so publication cannot overtake the replay/save flow.
        if self.goal is not None and not self.quick:
            return False
        bridge, token, display = self.bridge, self.token, self.display
        if self.drawn > self.acked and not self.quick:
            bridge.ack_frames(token, self.drawn)
            self.acked = self.drawn
        events = bridge.poll(token)
        selection = getattr(bridge, "selected_bench", None)
        if selection is not None:
            self.selected_bench = selection
        for event in events:
            value = {"kind": event.kind, "minute": event.minute, "score": list(event.score),
                     "data": copy.deepcopy(event.data)}
            self._send("event", value)
            self.events.append(value)
        self._read_report()
        dropped = getattr(bridge, "dropped_pauses", 0)
        if dropped > self._dropped_pauses and self.note == REQUESTED:
            self.note = ""
        if dropped > self._dropped_pauses:
            self._bench_requested = False
        self._dropped_pauses = dropped
        if not bridge.busy:
            return self._full_time()
        if self.held:
            return False          # S18 or S19 shows a notice: the display waits, so the engine waits (LEAD)
        if len(display.frames) <= MAX_BACKLOG - 32:
            for frame in bridge.poll_frames(token):
                self._send("frame", frame)
                self.lineup, self.lineup_at = frame["players"], frame["watermark"]
            if not bridge.busy:
                return self._full_time()
        if self.quick and display.frames:
            # R: every sample is taken as it arrives; the pitch keeps the last one it drew.
            last = display.frames[-1]
            display.frames.clear()
            bridge.ack_frames(token, last["sequence"])
            self.acked = last["sequence"]
            self.released = max(self.released, last["watermark"])
        waiting = bridge.waiting
        if (waiting is not None and self.stop is None and bridge.frames_drained() and not display.frames
                and self.acked == display.frame_sequence):
            context = waiting.data.get("context")
            if self.quick:
                self.released = len(self.events)
            if context == "set_piece" and self.quick:
                # [designed: T167; docs/design S17 "R ... still stops at half time, injuries, extra time and the
                # shoot-out"] a quick result shows no taker card: no key, the current pick stands (F030)
                self._answer(context, {"taker": None})
            else:
                self.released = len(self.events)
                self.stop = waiting
                if "request_substitution" in waiting.data:
                    self.substitution_requested = waiting.data["request_substitution"]
                # [designed: owner #612] Arrival consumes the outstanding request.
                if context in BENCH or context == "extra_time":
                    self._bench_requested = False
                    if self.note == REQUESTED:
                        self.note = ""
        changed = False
        if not self.quick and (display.frame is None or self.drawn >= display.frame["sequence"]):
            changed = display.advance(now)
            if changed:
                self.released = max(self.released, display.frame["watermark"])
        self._look_for_notice()
        return changed

    @property
    def held(self):
        return self.notice is not None or self.refusal is not None or self.goal is not None

    def _look_for_notice(self):
        """[confirmed: t156-149] The other side's substitution, once shown, stops the display for its notice
        (not in a quick result, which shows none)."""
        managed = self.display.managed
        while self._scanned < self.released and self.notice is None:
            event = self.events[self._scanned]
            self._scanned += 1
            if (not self.quick and managed is not None and event["kind"] == "substitution"
                    and event["data"].get("team") == 1 - managed):
                self.notice = event

    def _read_report(self):
        """The engine's report of the last bench answer (made, requested, refused with the reason)."""
        if self._expected is None or len(self.bridge.reports) <= self._expected:
            return
        report = copy.deepcopy(self.bridge.reports[self._expected])
        self._expected = None
        self.reports.append(report)
        from goal2.ui.squad_card import full_name
        name = lambda w: full_name(self.model, w)
        said = []
        if report["made"]:
            said.append("Made: " + ", ".join(f"{name(b)} on for {name(a)}" for a, b in report["made"]) + ".")
        if report["requested"]:
            said.append("Requested: made at the next stoppage.")
        if report["refused"]:
            said.append("Not made: " + ", ".join(f"{name(b)} for {name(a)}" for a, b, _ in report["refused"]) + ".")
            if not self._editing: self.refusal = report
        if self._editing: self.edit_report = report
        self.note = " ".join(said)

    def dismiss(self):
        """A key on S18's notice or on S19's refusal: the display plays on."""
        self.notice = None
        self.refusal = None

    def opponents(self):
        """The other side's eleven as the engine has it now, keeper first: the latest pitch sample's players
        (watched_pitch.snapshot: each slot's current player word, substitutions included [derived: T81]), with the
        other side's substitutions shown since. [designed: T180] The decision does not carry them."""
        managed = self.display.managed
        if self.lineup is None or managed is None:
            return []
        words = [p[3] for p in sorted((p for p in self.lineup if p[1] == 1 - managed), key=lambda p: p[2])]
        for event in self.events[self.lineup_at:]:
            if event["kind"] == "substitution" and event["data"].get("team") == 1 - managed:
                words = [event["data"]["on"] if w == event["data"]["off"] else w for w in words]
        return words

    def _full_time(self):
        """The bridge has published the match (or failed it): every event is shown; the bridge stays open (D3)."""
        self.outcome = self.bridge.outcome
        if self.outcome is None:
            raise ValueError("the match ended without its publication")
        self.released = len(self.events)
        self.finished = True
        self.substitution_requested = False
        self.bridge = None
        return False

    def _answer(self, context, value, requested=()):
        if context == "substitution_opportunity":
            if not isinstance(value, dict) or set(value) != {"opportunity"}:
                raise ValueError("an opportunity needs its own accept/dismiss/timeout answer")
            self.bridge.answer(self.token, [], value)
        elif context in ("set_piece", "shootout_order"):
            self.bridge.choose(self.token, value)
        elif context in BENCH or context == "extra_time":
            # [designed: T180] the bench's answer: the pairs, with its other changes when there are any
            if isinstance(value, dict):
                pairs = value.get("substitutions") or []
                self.bridge.answer(self.token, pairs, {k: v for k, v in value.items() if k != "substitutions"})
            else:
                pairs = list(value or [])
                self.bridge.answer(self.token, pairs)
            if pairs or (context == "substitution" and requested and not isinstance(value, dict)):
                # [confirmed: the kit's Match._on_notice; watched_match._drive_match] a report follows
                self._expected = len(self.bridge.reports)
        else:
            self.bridge.answer(self.token, ())
        self.answered.append(context)
        self.choices.append((context, value))

    def answer_stop(self, value=None):
        """The match day's answer to the held stop, sent once: {'taker': word or None} at a set piece,
        {'shootout_order': [words]} before a shoot-out, the bench's (S19, `BenchAnswer.value`) at half time, a
        substitution opportunity and a pause, nothing before extra time (play on)."""
        stop, self.stop = self.stop, None
        if stop is None or not self.running:
            return
        self._answer(stop.data.get("context"), value if value is not None else [], stop.data.get("requested"))
        if self.note == REQUESTED: self.note = ""
        self._bench_requested = False

    def edit_bench(self, value):
        """[designed: owner #599] One stopped edit; the returned decision stays held before Play."""
        if self.edit_pending:
            return False
        if self.stop is None or not self.running:
            raise ValueError("no stopped bench decision is waiting")
        changes = dict(value) if isinstance(value, dict) else {"substitutions": list(value)}
        if len(changes.get("substitutions") or []) != 1:
            raise ValueError("select one substitution pair")
        return self._edit_stopped(changes)

    def request_substitution(self, desired):
        """[designed: #636] Desired request state, never a queued player pair."""
        if type(desired) is not bool: raise ValueError("request state must be boolean")
        if self.stop is None or self.stop.data.get("context") != "pause":
            raise ValueError("request needs the ordinary paused bench")
        return self._edit_stopped({"request_substitution": desired})

    def edit_tactics(self, elements):
        """Apply team flags through the original menu and keep its decision stopped."""
        return self._edit_stopped({"tactics": elements})

    def _edit_stopped(self, changes):
        if self.edit_pending:
            return False
        if self.stop is None or not self.running:
            raise ValueError("no stopped decision is waiting")
        changes = dict(changes)
        changes["edit_only"] = True
        self._editing = True
        try:
            self._answer(self.stop.data.get("context"), changes)
        except Exception:
            self._editing = False
            raise
        self.stop = None
        self.edit_pending = True
        self.edit_report = None
        return True

    # The player's keys.
    def painted(self, sequence):
        self.drawn = max(self.drawn, sequence)
        frame = self.display.frame
        if self.quick or frame is None or frame['sequence'] != sequence:
            return
        self.goal_window.painted(frame)
        # [designed: T181] Goals behind the displayed sample's watermark are visible; a future event in a poll
        # cannot open a question over a pitch that has not yet shown it. A recalled goal has player 0 (T167).
        while self._goal_scanned < min(frame['watermark'], len(self.events)) and self.goal is None:
            event = self.events[self._goal_scanned]
            self._goal_scanned += 1
            if event['kind'] == 'goal' and event['data'].get('player'):
                self.goal = event

    def dismiss_goal(self):
        self.goal = None
        self.goal_window.clear()
        self.display.next_frame = time.monotonic()

    def step_speed(self, step):
        self.display.step_rate(step)

    def quick_result(self):
        """R: the engine plays on without pacing."""
        if self.running and not self.quick:
            self.quick = True
            self.goal = None
            self.goal_window.clear()
            self.note = HANG_ON

    def request_bench(self):
        """Esc or Enter: the original's bench request (`Match.pause` through the bridge)."""
        if (not self.running or self.stop is not None or self.edit_pending
                or self.held or self._bench_requested):
            return False
        try:
            sent = self.bridge.pause(self.token)
        except Exception as exc:
            self.note = f"Bench request failed: {exc}"
            return False
        if sent:
            self.requests += 1
            self._bench_requested = True
            self.note = REQUESTED
        return sent

    def cancel(self):
        """End the match through the bridge, publishing nothing; the bridge stays the match day's."""
        bridge, self.bridge = self.bridge, None
        self.finished = True
        self.substitution_requested = False
        self._bench_requested = False
        if self.note == REQUESTED:
            self.note = ""
        if bridge is not None and bridge.busy and bridge.token == self.token:
            bridge.cancel_and_reap(self.token)

    # What the screen shows.
    def shown(self):
        """The events the screen has shown, in order."""
        return self.events[:self.released]

    def frame_or_event(self):
        """(minute, score) of the sample on the pitch, else of the last event shown."""
        frame = self.display.frame
        if frame is not None and not self.finished:
            return frame["minute"], frame["score"]
        shown = self.shown()
        return (shown[-1]["minute"], shown[-1]["score"]) if shown else (0, [0, 0])


def commentary_line(event):
    """A line of the commentary: the minute and the text, or a stop and how it was answered."""
    if event["kind"] == "commentary":
        return f"{event['minute']}′ {event['data'].get('text', '')}"
    context = event["data"].get("context")
    return f"{event['minute']}′ ── {STOPS.get(context, str(context).replace('_', ' ').upper())}: your answer"


class ScoreDigit(QFrame):
    """A side's goals: a digit in a box of three cells by a row, its border drawn at the edge so the digit keeps its cell. [designed: T212]"""

    def __init__(self):
        super().__init__()
        self.setObjectName("scoreDigit")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.text = CellLabel("0", "digitText")
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.text)

    def sizeHint(self):
        return QSize(int(DIGIT_COLS * cells.cell_w(self)), cells.row_px(self))

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setPen(QColor(theme.FRAME_DARK))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()


# The clock's segments, each digit's lit ones of a, b, c, d, e, f, g (top, upper right, lower right, bottom, lower left, upper left,
# middle).
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
            "8": "abcdefg", "9": "abcdfg"}


class Clock(QWidget):
    """The big clock at the right of the band, drawn as line-art: segments, not type (one text size, #666, #675).

    [confirmed: decompiled/seg_0791_06.c 0791:970C, the match clock, draws DS:831B with draw_big_digits 0791:054C; 0791:998C sets
    DS:831B := 91 for the first half and 0791:9B0C := 31 for extra time (routines.tsv); t156-175-replay-prompt.png shows 8 at
    Bergkamp's goal in minute 83; M244-G4C-07 step 50 shows 15 at the extra-time half time] The original's clock is the minutes
    **left**, counting down, in regular and extra time alike. Every pitch sample carries DS:831B as `remaining`
    (goal2/game/watched_pitch.py), and the clock shows it. [confirmed: t156-045-kick-off.png, two empty boxes] Until the
    clock's first minute (the sample's minute 0) the places are empty boxes; a place with no digit is an empty dark-grey box, so
    a one-digit minute is right-aligned. Two places (DS:831B is 91 at most), cyan, as tall as the band.
    """

    PLACES = 2

    def __init__(self):
        super().__init__()
        self.setObjectName("clock")
        self.left = None

    def digits(self) -> str:
        return "" if self.left is None else str(self.left)

    def show_left(self, left):
        """The minutes left (DS:831B), or None for the empty boxes before the clock's first minute."""
        left = None if left is None else max(0, int(left))
        if left != self.left:
            self.left = left
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        cell = cells.cell_w(self)
        width = round(DIGIT_COLS * cell)
        height = self.height()
        digits = self.digits()
        places = max(2, len(digits))
        shown = digits.rjust(places)
        thick_x = max(2, round(cell * 0.75))
        thick_y = max(2, round(height * 0.09))
        for index, digit in enumerate(shown):
            place = self.PLACES - places + index
            left = round(place * (DIGIT_COLS + 1) * cell)
            box = QRect(left, 0, width, height)
            if digit == " ":
                painter.setPen(QColor(theme.FRAME_DARK))
                painter.drawRect(box.adjusted(0, 0, -1, -1))
                continue
            half = height // 2
            bars = {"a": QRect(left, 0, width, thick_y), "d": QRect(left, height - thick_y, width, thick_y),
                    "g": QRect(left, half - thick_y // 2, width, thick_y),
                    "f": QRect(left, 0, thick_x, half), "e": QRect(left, half, thick_x, height - half),
                    "b": QRect(left + width - thick_x, 0, thick_x, half),
                    "c": QRect(left + width - thick_x, half, thick_x, height - half)}
            for segment in SEGMENTS[digit]:
                painter.fillRect(bars[segment], QColor(theme.HEADING))
        painter.end()


class PitchScreen(Screen):
    GRID = True   # [designed: T212] laid out on the 16 x 32 grid, no card
    title = "watching"
    escape_text = "bench"
    shows_title_bar = False   # [designed: #673, T258] The corner and score identify the match.

    def __init__(self, window, model, controller, day=None):
        super().__init__(window)
        self.model = model
        self.controller = controller
        self.day = day            # the match day that shows the stops and full time (goal2/ui/match_day.py)
        self.lines = []           # the commentary's lines, oldest first
        self.line_teams = []      # each line's side, 0 or 1, None for a stop [T305]
        self._seen = 0            # the shown events already made into lines
        self.ended = False
        self.held = None          # the stop the match day is showing
        self.replay = None        # [designed: T181] a presentation-only Playback, no bridge acknowledgements
        self.replay_done = None
        self.replay_display = None
        self.goal_record = None
        names = controller.display.countries
        self.name_label.setText(f"watching · {names[HOME]} v {names[1 - HOME]}")
        self._build(names)
        self.bind((Qt.Key.Key_Up,), "", lambda: self.step_marks(-1), shown=False)
        self.bind((Qt.Key.Key_Down,), "", lambda: self.step_marks(1), shown=False)
        self.display_binding = self.bind((), "display", lambda: self.step_marks(1), captions=("↑", "↓"))
        self.bind((Qt.Key.Key_Left,), "", lambda: self.step_speed(-1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.step_speed(1), captions=("→",), shown=False)
        # [confirmed: t156-045-kick-off.png, `↔-speed»»»»»»`] the speed's chevrons are its caption
        self.speed_binding = self.bind((), self._speed_text(), lambda: self.step_speed(1), captions=("↔",))
        self.result_binding = self.bind((Qt.Key.Key_R,), "result", self.quick_result)
        self.commentary_binding = self.bind((Qt.Key.Key_Space,), "commentary", self.toggle_commentary)
        # [confirmed: match-commentary.png, `↑↓,Pgup,Pgdn,Home,End-view commentary`; #1058, T306] reading's keys
        self.scroll_binding = self.bind((), "view commentary", None, captions=("↑↓,PgUp,PgDn,Home,End",), shown=False)
        self.bind((Qt.Key.Key_F9,), "♫", self.sound)   # [confirmed: t156-045-kick-off.png, `F9-♫`]
        self.set_enter("Bench", self.request_bench)
        from goal2.ui.s18_stop import StopBox
        self.stop_box = StopBox(self)   # S18, on the key line [designed: T180; owner, 2026-11-27, #862]
        self.request_badge = CellLabel("SUBSTITUTION REQUESTED", "requestBadge", self.pitch)
        self.request_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # [designed: T212] a row of the pitch's cells, black on the highlight bar's grey, with no padding
        self.request_badge.setStyleSheet("color:#000000;background:#aaaaaa;font-weight:700;")
        self.request_badge.hide()
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.refresh()
        self.timer.start()
        if controller.quick:
            self.quick_result()

    # Building. [designed: s17-pitch.html; T212 on the cells; owner, 2026-11-25, #862: the original's band]
    def _build(self, names):
        body = Cells(BODY_COLS, BODY_ROWS, "pitchBody")
        self.body_layout.addWidget(body, 1)
        self.area = body
        self.kits = getattr(self.controller, 'kits', None) or for_fixture(self.model, self.controller.pending)
        # [derived: t156-045-kick-off.png] The corner stays at the left of the score, events and clock.
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        head = Cells(BODY_COLS - SCORE_AT, HEAD_ROWS, "scoreHead")
        # The score box: the home side, `versus`, the away side, each name run out with dashes and its goals boxed on its row.
        # [derived: t156-045-kick-off.png (Norway at home), match-commentary.png (Italy at home, its kit blue),
        # e031-shootout-start.png (Belgium at home): the original names home light red and away white whatever the kits.]
        # [designed: owner, 2026-12-03, #1054; T304] A departure: each name in its side's kit colour, as its players and
        # its commentary lines (T303), so the player recognises a side's name at a glance.
        score = Frame("", "red")
        box = Cells(SCORE_COLS, EVENT_ROWS, "scoreRows")
        score.add(box, 1)
        self.home = CellLabel(_leader(names[HOME]), "h1", reserve=SIDE_COLS)
        colour(self.home, self.kits.colour(HOME))
        self.versus = CellLabel("versus", "h1")
        colour(self.versus, theme.TEXT_NORMAL)
        self.away = CellLabel(_leader(names[1 - HOME]), "h1", reserve=SIDE_COLS)
        colour(self.away, self.kits.colour(1 - HOME))
        box.put(self.home, 0, 0, SIDE_COLS)
        box.put(self.versus, 0, 1, SIDE_COLS)
        box.put(self.away, 0, 2, SIDE_COLS)
        self.goals = []
        for row in (0, 2):
            digit = ScoreDigit()
            box.put(digit, SIDE_COLS + 1, row, DIGIT_COLS)
            self.goals.append(digit.text)
        head.put(score, 0, 0, SCORE_COLS, HEAD_ROWS)
        # The original's frame of the kind of match, its label on the rule (`-friendly----`) and the last three events inside it
        # [confirmed: t156-045-kick-off.png, t156-066-injury-and-booking.png; designed: T212, the grammar of the frame].
        self.kind = Frame(self.controller.display.kind, "red")
        shown = Cells(KIND_COLS, EVENT_ROWS, "recentRows")
        self.kind.add(shown, 1)
        self.recent = [Excerpt() for _ in range(EVENT_ROWS)]
        for number, widget in enumerate(self.recent):
            widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            shown.put(widget, 0, number, shown.cols)
        head.put(self.kind, KIND_AT, 0, KIND_COLS, HEAD_ROWS)
        self.clock = Clock()
        head.put(self.clock, head.cols - CLOCK_COLS, 0, CLOCK_COLS, HEAD_ROWS)
        self.score_head = head
        body.put(head, SCORE_AT, 0, head.cols, HEAD_ROWS)
        # [designed: T258] Reading pause replaces the score band and keeps the corner visible.
        self.main_layout.removeWidget(self.wait_box)
        body.put(self.wait_box, SCORE_AT, 0, head.cols, 2)
        # The pitch, under the band and down to the key line; the field keeps its 18 rows' size, the rest is surround.
        self.pitch = PitchWidget(self.display, self.painted, self.window_.family)
        self.pitch.kits = self.kits
        self.pitch.field_share = FIELD_ROWS / PITCH_ROWS
        body.put(self.pitch, 0, PITCH_AT, PITCH_COLS, PITCH_ROWS)
        managed = self.controller.display.managed
        frame = Frame("commentary", "red")
        inner = Cells(COMMENTARY_COLS, INNER_ROWS, "commentaryRows")
        frame.add(inner, 1)
        self.commentary_rows = inner
        self.commentary = CellPara("", "value")
        # At the commentary's foot: what the bench or a key said (the rows its words take) and your side's colour. [designed:
        # #862] The side's colour stays: the marks wear the kits (#583), so your colour changes from match to match.
        self.note = CellPara("", "note")
        colour(self.note, theme.VALUE)
        self.note_rows = None
        side = self.kits.name(managed) if managed is not None else "none"
        self.side_tag = CellLabel(f"YOUR SIDE: {side}", "tag")
        inner.put(self.side_tag, 0, INNER_ROWS - 1, COMMENTARY_COLS)
        inner.put(self.commentary, 0, 0, COMMENTARY_COLS, INNER_ROWS - 1)
        inner.put(self.note, 0, INNER_ROWS - 2, COMMENTARY_COLS, 1)
        self.note.hide()
        self.note_rows = 0
        # a row under the pitch's top: the commentary's first lines are then in the page's second band (and the pitch's surround, its first
        # row of dots, is not beside a rule)
        body.put(frame, COMMENTARY_AT, PITCH_AT + 1, COMMENTARY_COLS, COMMENTARY_FRAME_ROWS)
        self.live_commentary = frame
        # [designed: owner playtest, T374; confirmed layout: match-commentary.png] Keep the score above a full-height reader.
        self.commentary_reader = reader = Cells(BODY_COLS - READING_AT, PITCH_ROWS, "commentaryReader")
        reader.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        reader.setStyleSheet(f"#commentaryReader {{ background: {theme.GROUND}; }}")
        self.commentary_entries = []
        for index in range(reader.rows):
            entry = FittedCellLabel("", "value", limit=reader.cols - 2)
            reader.put(entry, 1, index, reader.cols - 2)
            self.commentary_entries.append(entry)

        def edges():
            right, bottom = reader.width() - 1, reader.height() - 1
            return ((0, 0, right, 0), (0, bottom, right, bottom), (0, 0, 0, bottom), (right, 0, right, bottom))

        reader.grid.addWidget(PanelOutline(reader, edges, colour=theme.HEADING))
        body.put(reader, READING_AT, PITCH_AT, reader.cols, reader.rows)
        reader.hide()
        self.commentary_offset = 0

    def show_commentary_page(self):
        end = len(self.lines) - self.commentary_offset
        start = max(0, end - len(self.commentary_entries))
        for row, entry in enumerate(self.commentary_entries):
            index = start + row
            if index < end:
                _set(entry, self.lines[index])
                colour(entry, self.side_tone(self.line_teams[index]))
            else:
                entry.clear()

    def _place_note(self):
        """What the bench or a key said takes the rows its words need over your side's row; the commentary the rest."""
        text = self.note.text()
        rows = min(INNER_ROWS - 3, len(self.note.lines(round(COMMENTARY_COLS * cells.cell_w(self))))) if text else 0
        if rows == self.note_rows:
            return
        self.note_rows = rows
        grid = self.commentary_rows
        grid.move(self.commentary, 0, 0, COMMENTARY_COLS, INNER_ROWS - 1 - rows)
        if rows:
            grid.move(self.note, 0, INNER_ROWS - 1 - rows, COMMENTARY_COLS, rows)
        self.note.setVisible(bool(rows))

    # The poll and what is shown.
    def display(self):
        return self.replay_display if self.replay is not None else self.controller.display

    def painted(self, sequence):
        if self.replay is not None:
            self.replay.painted(sequence)
        else:
            self.controller.painted(sequence)

    def start_replay(self, frames, done):
        from goal2.ui.replays import Playback
        self.replay = Playback(frames)
        self.replay_display = copy.copy(self.controller.display)
        self.replay_done = done
        self._replay_enter_before = self.enter_action
        self.set_enter('Replay playing', lambda: None)
        self._result_text('REPLAY')
        self.replay_tick(time.monotonic())

    def replay_tick(self, now):
        if getattr(self.controller, 'commentary_paused', False):
            return
        replay = self.replay
        if replay.advance(now, self.controller.display.pitch_rate):
            self.replay_display.frame = replay.frame
            self.pitch.update()
        self.refresh()
        if replay.finished:
            done = self.replay_done
            self.replay = self.replay_display = self.replay_done = None
            self.set_enter(*self._replay_enter_before)
            self._result_text(HANG_ON if self.controller.quick else 'result')
            self.pitch.update()
            self.refresh()
            done()

    def tick(self):
        if getattr(self.controller, 'commentary_paused', False):
            return
        if self.replay is not None:
            self.replay_tick(time.monotonic())
            return
        controller = self.controller
        if controller.tick(time.monotonic()):
            self.pitch.update()
        self.refresh()
        if controller.edit_pending and controller.stop is not None and controller.stop.data.get("edited"):
            self.held = controller.stop
            controller.edit_pending = False
            controller._editing = False
            self.day.edited(self, controller.stop, controller.edit_report)
            return
        if controller.finished and not self.ended:
            self.end()
        elif self.stop_box.open or self.window_.current() is not self or self.day is None:
            return
        elif controller.goal is not None:
            self.day.goal(self, controller.goal)
        elif controller.notice is not None:
            self.show_notice(controller.notice)
        elif controller.refusal is not None:
            self.day.refused(self, controller.refusal)
        elif controller.stop is not None and self.held is None:
            self.held = controller.stop
            self.day.stop(self, controller.stop)

    def show_notice(self, event):
        """[confirmed: t156-149] S18: the other side's substitution; any key plays on."""
        from goal2.ui.s18_stop import NOTICE_OPPONENT, opponent_text, score_line
        names = self.controller.display.countries
        country = names[event["data"]["team"]]
        self.show_stop(NOTICE_OPPONENT, opponent_text(self.model, event),
                       f"{country}: {score_line(names, event['score'], event['minute'])}. Press any key: play on.",
                       lambda key: self.dismiss())

    def show_stop(self, kind, headline, detail, handler, answers=None):
        """S18 on the key line, answered by any key (or by its answers' keys)."""
        self.stop_box.show_stop(kind, headline, detail, handler, answers)
        self._enter_before = self.enter_action
        self.set_enter('Answer Y or N' if answers else 'Continue',
                       lambda: self.answer_stop_box(Qt.Key.Key_Return))
        self.refresh()

    def show_opportunity(self, decision):
        """[designed: owner #636] UI Esc accepts with the original Enter key."""
        self._enter_before = self.enter_action
        def respond(key):
            self.set_enter(*self._enter_before)
            if self.controller.stop is not decision or not self.controller.running:
                return
            # A deadline is no key. UI Esc is the owner's accepting-key alias;
            # literal original Esc remains the upstream 'dismiss' operation.
            self.resume({"opportunity": "timeout" if key is None else "accept"})
        from goal2.ui.s18_stop import substitution_text
        self.stop_box.show_opportunity(decision.data, respond, detail=substitution_text(self.model, decision))
        self.set_enter("Open the bench", lambda: self.answer_stop_box(Qt.Key.Key_Return))
        self.refresh()

    def answer_stop_box(self, key):
        if self.stop_box.answers and key not in self.stop_box.answers:
            return False
        if not self.stop_box.timed:
            self.set_enter(*self._enter_before)
        return self.stop_box.answer(key)

    def handle_key(self, key):
        if self.stop_box.open and key != Qt.Key.Key_F1:
            self.answer_stop_box(key)
            return True
        if self.replay is not None and key in (Qt.Key.Key_R, Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return True
        if getattr(self.controller, 'commentary_paused', False) and self.scroll_commentary(key):
            return True
        return super().handle_key(key)

    def scroll_commentary(self, key) -> bool:
        """While reading [T306]: ↑↓ a line, PgUp/PgDn a page, Home the match's first line, End the newest; Esc plays
        on, as the original's `Esc-play`. Other keys keep their meaning."""
        reader = self.commentary_reader
        page = max(1, reader.rows - 1)
        steps = {Qt.Key.Key_Up: 1, Qt.Key.Key_Down: -1, Qt.Key.Key_PageUp: page, Qt.Key.Key_PageDown: -page}
        oldest = max(0, len(self.lines) - reader.rows)
        if key in steps:
            self.commentary_offset = max(0, min(oldest, self.commentary_offset + steps[key]))
        elif key == Qt.Key.Key_Home:
            self.commentary_offset = oldest
        elif key == Qt.Key.Key_End:
            self.commentary_offset = 0
        elif key == Qt.Key.Key_Escape:
            self.toggle_commentary()
            return True
        else:
            return False
        self.show_commentary_page()
        return True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.stop_box.open:
            self.stop_box.place()
        self._place_badge()

    def _place_badge(self):
        """[designed: T212] The badge is a row of the pitch's cells, a cell in from each side and a row from the top."""
        cell, row = cells.cell_w(self.pitch), cells.row_px(self.pitch)
        self.request_badge.setGeometry(round(cell), row, max(1, round((round(self.pitch.width() / cell) - 2) * cell)), row)

    def dismiss(self):
        """A key on a notice or a refusal: the display plays on."""
        self.controller.dismiss()
        self.refresh()

    def resume(self, value=None):
        """The match day's answer to the stop it showed: sent once, and the match plays on."""
        self.held = None
        self.controller.answer_stop(value)
        self.refresh()

    def refresh(self):
        controller = self.controller
        shown = controller.shown()
        fresh = shown[self._seen:]
        passes = getattr(controller, 'passes_offer', None)
        for event in fresh:
            if passes is not None and event["kind"] == "decision" and passes(event["data"]):
                continue   # [T388] an offer R passes is not the player's answer, and there can be one a minute
            if event["kind"] == "commentary" or event["kind"] == "decision":
                line = commentary_line(event)
                if event["kind"] == "decision" and self.lines and self.lines[-1] == line:
                    continue   # [T381] a stop answered twice (an edit, then Play) is one line
                self.lines.append(line)
                self.line_teams.append(event["data"].get("team") if event["kind"] == "commentary" else None)
        self._seen = len(shown)
        minute, score = ((self.replay.frame['minute'], self.replay.frame['score'])
                         if self.replay is not None and self.replay.frame is not None else controller.frame_or_event())
        frame = (self.replay.frame if self.replay is not None and self.replay.frame is not None
                 else getattr(controller.display, "frame", None))
        if frame is not None and "remaining" in frame:
            self.clock.show_left(frame["remaining"] if frame.get("minute", 0) > 0 else None)
        elif minute == 0:
            self.clock.show_left(None)
        for text, goals in zip(self.goals, (score[HOME], score[1 - HOME])):
            _set(text, str(goals))
        recent = [e for e in shown if e["kind"] == "commentary"][-EVENT_ROWS:]
        texts = [e["data"].get("text", "") for e in recent]
        teams = [e["data"].get("team") for e in recent]
        # [confirmed: t156-045-kick-off.png] the events fill the frame from its first row, the newest last
        for widget, text, team in zip(self.recent, texts + [""] * (EVENT_ROWS - len(texts)),
                                      teams + [None] * (EVENT_ROWS - len(teams))):
            widget.setText(text)  # Excerpt owns the full text as well as its visible preview.
            colour(widget, self.side_tone(team))
        _set(self.note, controller.note)
        self._place_note()
        # [designed: T212] the newest whole entries that fit the commentary's cells (the paragraph wraps at the characters its width holds)
        _set(self.commentary,recent_cells(self.lines,self.commentary.columns(),
                                          max(1,self.commentary.height()//cells.row_px(self.commentary)),COMMENTARY_ROWS))
        kept = self.commentary.text().count("\n") + 1 if self.commentary.text() else 0
        self.commentary.set_entry_colours([self.side_tone(t) for t in self.line_teams[len(self.line_teams) - kept:]])
        speed = self._speed_text()
        if self.speed_binding.text != speed:
            self._binding_text(self.speed_binding, speed)
        requested = bool(getattr(controller, "substitution_requested", False)) and not controller.finished
        opportunity = bool(getattr(getattr(self.day, "bench", None), "opportunity_visible", False))
        self.request_badge.setText("SUBSTITUTION OPPORTUNITY" if opportunity else "SUBSTITUTION REQUESTED")
        self.request_badge.setVisible((requested or opportunity) and not self.stop_box.open)
        if requested or opportunity:
            self._place_badge()
            self.request_badge.raise_()
        if fresh and not self.commentary_reader.isHidden():
            self.show_commentary_page()

    def side_tone(self, team):
        """[confirmed: match-commentary.png; T305] A line's colour: its side's kit, the value colour with no side."""
        if team in (0, 1) and self.kits is not None:
            return self.kits.colour(team)
        return theme.TEXT_BRIGHT

    # The keys.
    def step_marks(self, step):
        """↑↓: the original's display styles. [confirmed: 0791:9372 Up/Down step DS:066A over 0..4]"""
        self.pitch.marks = (self.pitch.marks + step) % len(MARKS)
        self.pitch.update()
        self.refresh()

    def step_speed(self, step):
        """←→: the next slower or faster of the six speeds. [confirmed: E031 C39; match_view.py SPEEDS]"""
        self.controller.step_speed(step)
        self.refresh()

    def speed(self):
        return self.controller.display.speed_name()

    def toggle_commentary(self):
        """Space: pause for the larger commentary reading view; Space/Enter resumes [designed: owner #597]."""
        if self.stop_box.open:
            # Mouse key-bar actions must obey the same question/notice gate as keyboard Space.
            self.answer_stop_box(Qt.Key.Key_Space)
            return
        paused = not getattr(self.controller, 'commentary_paused', False)
        self.controller.commentary_paused = paused
        self.commentary_offset = 0
        self.live_commentary.setVisible(not paused)
        self.commentary_reader.setVisible(paused)
        if paused:
            self.commentary_reader.raise_()
            self.show_commentary_page()
        self.scroll_binding.shown = paused
        # while reading, ↑↓ scroll and Esc plays on (the original's `Esc-play`): the bar says so
        self.display_binding.shown = not paused
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        if paused:
            self._esc_text_before, self._esc_shown_before = esc.text, esc.shown
            esc.text, esc.shown = "play", True   # [T385] a watched computer match hides Esc while it plays (T376), not here
        elif getattr(self, "_esc_text_before", None) is not None:
            esc.text, esc.shown = self._esc_text_before, self._esc_shown_before
        if paused:
            # [confirmed: match-commentary.png; T306] the score band stays over the reading view, as the original's
            self._commentary_enter_before = self.enter_action
            self.set_enter('Resume match', self.toggle_commentary)
            # [owner playtest, 2026-12-03, #1058; T306] no notice box over the pitch: the key line says what reading does
            self._refresh_bar()
        else:
            self.set_enter(*self._commentary_enter_before)
            self.wait_for(None)
            self._refresh_bar()
            # No catch-up burst after time spent reading; the next sample gets a normal interval.
            now = time.monotonic()
            self.controller.display.next_frame = now + 1 / self.controller.display.pitch_rate
            if self.replay is not None:
                self.replay.next_frame = now + 1 / self.controller.display.pitch_rate
        self._binding_text(self.commentary_binding, 'resume' if paused else 'commentary')
        self.pitch.update()
        self.refresh()

    def _binding_text(self, binding, text, tint=None):
        """A key's words on the bar, changed in place (the binding and the drawn label)."""
        binding.text = text
        for item in self.key_bar.findChildren(Clickable, 'keyItem'):
            if getattr(item, 'binding', None) is binding:
                for label_ in item.findChildren(QLabel, 'keyLabel'):
                    label_.setText(text)
                    if tint is not None:
                        colour(label_, tint)

    def _speed_text(self):
        """[confirmed: t156-045-kick-off.png, `↔-speed»»»»»»`] The speed key's words: its chevrons."""
        return "speed" + self.controller.display.speed_markers()

    def _result_text(self, text):
        self._binding_text(self.result_binding, text, theme.VALUE)

    def quick_result(self):
        # [designed: T181] Mouse key-bar callbacks do not pass through handle_key. They must hold the same live
        # controls during replay and the goal questions; a click cannot clear a goal or bypass its pacing.
        if (getattr(self.controller, 'commentary_paused', False) or self.replay is not None
                or self.stop_box.kind in ('replay', 'save-goal') or self.stop_box.timed):
            return
        self.controller.quick_result()
        if self.controller.quick:
            self._result_text(HANG_ON)
        self.refresh()

    def sound(self):
        self.controller.note = NO_SOUND
        self.refresh()

    def request_bench(self):
        if self.stop_box.open and self.stop_box.timed:
            return self.answer_stop_box(Qt.Key.Key_Escape)
        if (getattr(self.controller, 'commentary_paused', False) or self.replay is not None
                or self.stop_box.kind in ('replay', 'save-goal')):
            return
        self.controller.request_bench()
        self.refresh()

    def escape(self):
        self.request_bench()

    # The end.
    def end(self):
        """Full time: the match day shows the board (S20) and the menu (S15). A failure or a cancel: back to the desk
        with what happened in its status line."""
        self.ended = True
        self.stop_box.cancel()
        self.request_badge.hide()
        self.timer.stop()
        controller = self.controller
        if controller.outcome is not None and self.day is not None:
            self.day.full_time(self)
            return
        if controller.error is not None:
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
        """The window closes during the match: cancel it through the bridge; nothing is published."""
        self.timer.stop()
        self.stop_box.cancel()
        self.request_badge.hide()
        self.ended = True
        self.controller.cancel()


def _leader(name):
    """[confirmed: t156-045-kick-off.png, `NORWAY---------`] A side's name run out with dashes to the box's width."""
    return name + "-" * max(0, SIDE_COLS - len(name))


def _set(widget, text):
    if widget.text() != text:
        widget.setText(text)
