"""[designed: T170ad/#814] S17 over an explicitly supplied retained native Match.

The owner supplies decision, goal, completion and failure consumers. This leaf
does not manufacture current stopped cards, answers, a career or publication.
"""
from copy import deepcopy
import time
from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.core.views import Memory
from goal2.desktop.match_view import Display, SPEEDS
from goal2.desktop.native_match_model import NativeEventNames, SubstitutionOffers, lineups, watched_state
from goal2.desktop.watched import pitch_identity
from goal2.engine.original_match.image import Image
from goal2.game.native_choice import opportunity_duration
from goal2.game.native_driver import NativeMatchDriver
from goal2.ui.kits import compute
from goal2.ui.match_sound import MatchSounds, WHISTLE_STOPS
from goal2.ui.replays import GoalWindow
from goal2.ui.s17_pitch import HANG_ON, REQUESTED, PitchScreen

BENCH_LATER = 'Bench requested: it opens at the next stop.'   # [T381] what a kept Esc says
BENCH_STOPS = ('half_time', 'pause', 'substitution', 'extra_time', 'substitution_opportunity')

SUBSTITUTION_QUEUED = 'Substitution requested. Open the bench at the next stoppage.'


class NativePitchController(SubstitutionOffers):
    """Presentation adapter; the native driver alone consumes its reply queue."""

    def __init__(self, model, native, connection=None, *, name_intent=None):
        watched = getattr(native.fixture, 'watched', False)
        view = None if watched else native.controller.view
        if (not watched and view is None) or native.status not in ('prematch', 'handed_off'):
            raise ValueError('native pitch needs the verified pre-match handoff')
        self.pending = native.fixture
        if watched:
            # [designed: T356, #570] a watched computer match has no pre-match view: the identities come from the career's
            # state, the kits from the route boundary's own memory, the sides from the pending fixture
            from goal2.game import engine_tables
            sides = (self.pending.side_a, self.pending.side_b)
            image = Image.from_state(native.boundary_state, engine_tables.load())
            state = watched_state(image, model.state)
        else:
            state = view.display_state(model.state)
            sides = view.sides
            image = Image.from_memory_component(state.mem)
        identity = pitch_identity(SimpleNamespace(state=state, goaldat=model.goaldat), self.pending)
        from goal2.desktop.model import kind_word
        identity['kind'] = kind_word(self.pending.kind, self.pending.stage)
        self._kickoff_image, self._kickoff_state, self._sides = image, state, tuple(sides)
        self.goal_window = GoalWindow()
        self.kits = compute(lambda off: image.rd(off, 1), *sides)
        self.display = Display('native-pitch')
        self.display.accept(['native-pitch', 0, 'start', identity])
        self.display.accept(['native-pitch', 1, 'pitch', {'rate': SPEEDS[3][1]}])
        self.driver = NativeMatchDriver(native, connection)
        inherited = getattr(model, "name_intent", {}) if name_intent is None else name_intent
        self.driver.name_intent = inherited | self.driver.name_intent
        self._event_names = NativeEventNames(image, model.goaldat, self.driver)
        self.note = ''; self.error = None; self.finished = False
        self.goal = self.notice = None
        self._events = []; self._told = []; self._goal_seen = 0; self._notice_seen = 0
        self._reading = False; self.covered = False
        self._dropped = self._refused = 0; self._bench_requested = False; self.bench_retry = False
        self.substitution_flow = False   # [T385] the pause asked for belongs to Enter's substitution request, which asks again itself
        self.substitution_requested = False
        self.effects = None

    @property
    def quick(self): return self.driver.quick

    @property
    def running(self): return self.driver.status not in ('lost', 'closed', 'resumed')

    @property
    def commentary_paused(self): return self._reading

    @commentary_paused.setter
    def commentary_paused(self, value):
        self._reading = bool(value)
        self._hold()

    def _hold(self):
        held = self._reading or self.covered or self.goal is not None or self.notice is not None
        if self.driver.held != held: self.driver.set_held(held)

    def tick(self, now):
        self._hold()
        frame = self.driver.tick(now)
        # Canonical frame watermarks include the pre-match prefix. Keep them
        # intact; Display is a renderer, not a second causal stream validator.
        if frame is not None:
            self.display.frame = frame
        events = self.driver.events_since(len(self._events))
        self._events.extend(events)
        for event in events:
            rendered = self._event_names.event(event)
            rendered['score'] = list(rendered['score'])
            self._told.append(rendered)
            self.display.accept(['native-pitch', self.display.sequence, 'event', rendered])
        shown = self.shown()
        # [confirmed: goal2-archaeology static/goal-exe/named/seg_0791_11.c, 0791:C5DC refresh_pitch_slot] the original shows
        # the other side's substitution notice (C50C) only when the other side is managed: a computer match has none
        managed = self.display.managed
        while self._notice_seen < len(shown) and self.notice is None:
            event = shown[self._notice_seen]; self._notice_seen += 1
            if (not self.quick and managed is not None and event['kind'] == 'substitution'
                    and event['data'].get('team') == 1 - managed):
                self.notice = deepcopy(event)
        if self.driver.dropped_pauses > self._dropped:
            self._dropped = self.driver.dropped_pauses
            self._bench_requested = False
            refused = self.driver.refused_pauses > self._refused
            self._refused = self.driver.refused_pauses
            # [T381] a bench request that another stop came before is kept, not dropped. [T385] A refusal (the shoot-out, the
            # end) would only be given again, so it is said once and not retried
            if refused:
                self.bench_retry = False
                self.note = self.driver.message
            elif self.quick:
                self.note = HANG_ON
            elif not self.substitution_flow:
                self.bench_retry = True
                self.note = BENCH_LATER
        waiting = self.driver.waiting
        if waiting is not None:
            self._bench_requested = False
            if self.note == REQUESTED: self.note = ''
            data = waiting['event']['data']
            requested = data.get('request_substitution')
            if type(requested) is bool:
                self.substitution_requested = requested
            if data.get('context') in ('substitution_opportunity', 'substitution', 'post_match'):
                self.substitution_requested = False
                if self.note == SUBSTITUTION_QUEUED:
                    self.note = ''
        if self.driver.message: self.note = self.driver.message
        if self.driver.status == 'lost':
            self.error = self.driver.error; self.finished = True
        self._hold()
        return frame is not None

    def painted(self, sequence):
        if not self.driver.painted(sequence): return
        frame = self.display.frame
        if self.quick or frame is None: return
        if self.effects is not None:
            self.effects.frame(frame)
        # [designed: T170ce] Only the driver's accepted paint enters the replay.
        self.goal_window.painted(frame)
        bound = frame['watermark'] - self.driver.event_base
        events = self._events
        while self._goal_seen < min(bound, len(events)) and self.goal is None:
            event = events[self._goal_seen]; self._goal_seen += 1
            if event['kind'] == 'goal' and event['data'].get('player'):
                self.goal = deepcopy(event)
        self._hold()

    def dismiss_goal(self):
        self.goal = None
        self.goal_window.clear()
        self._hold()

    def kickoff_lineups(self):
        return lineups(self._kickoff_state, self._sides, self.goal_scorer)

    def goal_scorer(self, word):
        # [designed: T352, #1133] the latest verified stopped view holds the names after a rename at a team menu
        # (F2, T145); until a stop is read, the kickoff image is the match's memory
        memory = self.driver.names_memory
        image = self._kickoff_image if memory is None else Image.from_memory_component(memory)
        from goal2.game.pool_names import FIRST

        if word < FIRST:
            return Memory(image).raw_player_name(word)
        return self._event_names.names(word)[1]

    def dismiss(self):
        self.notice = None; self._hold()

    def step_speed(self, step):
        self.driver.step_speed(step)
        self.display.pitch_rate = SPEEDS[self.driver.speed][1]

    def quick_result(self):
        if self.goal is not None or self.notice is not None or self._reading: return
        self.goal_window.clear()
        self.driver.quick_result(); self.note = HANG_ON

    @property
    def has_bench(self):
        """[designed: T376] A watched computer match has no managed side, so no bench and no pause to ask for."""
        return self.display.managed is not None

    def request_bench(self):
        if not self.has_bench: return False
        if self._reading or self.covered or self.goal is not None or self.notice is not None: return False
        sent = self.driver.request_pause()
        if sent: self._bench_requested = True; self.note = REQUESTED
        return sent

    def shown(self):
        """The events so far as the player reads them, with the names of the career (#1144, #1236); `_events` stays the engine's own words."""
        return self._told[:self.driver.shown_count]

    def frame_or_event(self):
        frame = self.display.frame
        if frame is not None and not self.quick: return frame['minute'], frame['score']
        shown = self.shown()
        return (shown[-1]['minute'], shown[-1]['score']) if shown else (0, [0, 0])

    def cancel(self):
        self.driver.close(); self.finished = True


class NativePitchScreen(PitchScreen):
    """Existing pitch keys/layout, explicit native decision and resume ownership.

    Callbacks receive (screen, immutable-copy event/waiting) except completion
    receives only screen. The completion consumer must call resume_native()
    explicitly, then transfer/close the continuing NativeSeasonOwner itself.
    """

    GRID = True  # [designed: T215/T170ad] Explicitly retain S17's cell layout.

    def __init__(self, window, model, native, *, on_decision, on_goal,
                 on_complete, on_failure, connection=None, half_time_controls=False,
                 choice_controls=False, pause_controls=False, opportunity_controls=False,
                 substitution_controls=False, extra_time_controls=False,
                 replay_auto=False, recorded_menu=None, name_intent=None, on_leave=None):
        callbacks = (on_decision, on_goal, on_complete, on_failure)
        if not all(callable(c) for c in callbacks):
            raise ValueError('native pitch requires every owner callback')
        if type(half_time_controls) is not bool:
            raise ValueError('half_time_controls must be boolean')
        self._half_time_controls = half_time_controls
        if type(choice_controls) is not bool:
            raise ValueError('choice_controls must be boolean')
        self._choice_controls = choice_controls
        if type(pause_controls) is not bool:
            raise ValueError('pause_controls must be boolean')
        self._pause_controls = pause_controls
        if type(opportunity_controls) is not bool:
            raise ValueError('opportunity_controls must be boolean')
        self._opportunity_controls = opportunity_controls
        if type(substitution_controls) is not bool:
            raise ValueError('substitution_controls must be boolean')
        self._substitution_controls = substitution_controls
        if type(extra_time_controls) is not bool:
            raise ValueError('extra_time_controls must be boolean')
        self._extra_time_controls = extra_time_controls
        self.on_decision, self.on_goal, self.on_complete, self.on_failure = callbacks
        self.replay_auto = replay_auto
        self.recorded_menu = deepcopy(recorded_menu) if recorded_menu is not None else {}
        self._delivered = None; self._goal_delivered = None
        self._passed = None   # [T388] the offer R passed, until the engine takes the answer
        self._completed = False; self._failed = False; self._closed = False
        self.review = None
        self.choice = None
        self.opportunity = None
        self.on_leave = on_leave   # [T401] (this pitch, the match's memory, the screen that waits): its screens are done
        self.leaving = False       # then the pitch only hands the match back, under whatever stands over it
        self._ended = False        # a computer match's last board has been shown
        self._pitch_request = None
        controller = NativePitchController(model, native, connection, name_intent=name_intent)
        try: super().__init__(window, model, controller)
        except Exception:
            controller.cancel(); raise
        if not controller.has_bench:
            # [designed: T376] no managed side: the key line offers no bench (Esc, Enter) it cannot open
            for binding in self.bindings:
                if Qt.Key.Key_Escape in binding.keys:
                    binding.shown = False
            self._refresh_bar()
            self.set_enter('', lambda: None)
        elif self._pause_controls and self._opportunity_controls:
            self.set_enter('Request substitution', self.request_substitution)
        controller.driver.stops_at_half_time = not controller.has_bench   # [T401, #1222]
        self.effects = MatchSounds(self, window.target.root)
        controller.effects = self.effects
        window.destroyed.connect(self.closing)

    def _failure(self, message):
        self.controller.error = message
        if self.review is not None:
            self.review.failed(message)
        if self.choice is not None:
            self.choice.dismiss()
        self.closing()
        if self._failed: return
        self._failed = True
        self.note.setText(f'The native match stopped: {message}')
        self.on_failure(self, message)

    def tick(self):
        if self._closed: return
        c = self.controller
        c.covered = (not self.leaving or self._completed) and (self.window_.current() is not self or self.opportunity is not None)
        try:
            if self.replay is not None:
                if not c.covered:
                    self.replay_tick(time.monotonic())
                return
            c.substitution_flow = bool(self._pitch_request)
            if c.tick(time.monotonic()): self.pitch.update()
            self.refresh()
            if c.error: return self._failure(c.error)
            if self.review is not None:
                if self.review.update_review():
                    self.review = None
                return
            if self.choice is not None:
                if self.choice.update():
                    self.choice = None
                return
            if self.opportunity is not None:
                if self.opportunity.update():
                    self.opportunity = None
                return
            if c.driver.status == 'resumed':
                self.timer.stop(); self.ended = True; return
            if c.covered or c.commentary_paused or self.stop_box.open: return
            if c.goal is not None:
                if self._goal_delivered != c.goal:
                    self._goal_delivered = deepcopy(c.goal)
                    self.on_goal(self, deepcopy(c.goal))
                return
            if c.notice is not None: return self.show_notice(c.notice)
            waiting = c.driver.waiting
            if self._pitch_request == 'wait_for_pause' and waiting is None and not c._bench_requested:
                self._pitch_request = None
            if self._pitch_request == 'retry_after_set_piece' and waiting is None and c.request_bench():
                self._pitch_request = 'wait_for_pause'
            if c.bench_retry and waiting is None and not self._pitch_request and c.request_bench():
                c.bench_retry = False
            if waiting is not None:
                if self._pitch_request and self._advance_pitch_request(waiting):
                    return
                if self._delivered != waiting['decision']:
                    self._delivered = waiting['decision']
                    if self._opportunity_controls and c.passes_offer(waiting['event']['data']):
                        opportunity_duration(waiting['event']['data'])   # the exact timing, as for a shown offer (T170am)
                        c.driver.answer({'opportunity': 'timeout'})   # [T388] the original's no key
                        self._passed = waiting['decision']
                        return
                    context = waiting['event']['data'].get('context')
                    if context in BENCH_STOPS:
                        c.bench_retry = False   # [T381] the bench it asked for is here
                    if not c.quick and context in WHISTLE_STOPS:
                        self.effects.whistle()
                    if context == 'post_match':
                        from goal2.ui.native_full_time import NativeFullTimeScreen
                        self.review = NativeFullTimeScreen(self, waiting, self.on_leave)
                    elif context == 'half_time' and self._half_time_controls:
                        from goal2.ui.native_half_time import NativeHalfTimeScreen
                        self.review = NativeHalfTimeScreen(self, waiting)
                        self.window_.push(self.review)
                    elif context in ('set_piece', 'shootout_order') and self._choice_controls:
                        from goal2.ui.native_choice import NativeChoiceFlow
                        self.choice = NativeChoiceFlow(self, waiting)
                    elif context == 'pause' and self._pause_controls:
                        from goal2.ui.native_pause import NativePauseScreen
                        self.review = NativePauseScreen(self, waiting)
                        self.window_.push(self.review)
                    elif context == 'substitution_opportunity' and self._opportunity_controls:
                        from goal2.ui.native_opportunity import NativeOpportunityFlow
                        self.opportunity = NativeOpportunityFlow(self, waiting['decision'])
                    elif context == 'substitution' and self._substitution_controls:
                        from goal2.ui.native_half_time import NativeSubstitutionScreen
                        self.review = NativeSubstitutionScreen(self, waiting)
                        self.window_.push(self.review)
                    elif context == 'extra_time' and self._extra_time_controls:
                        from goal2.ui.native_half_time import NativeExtraTimeScreen
                        self.review = NativeExtraTimeScreen(self, waiting)
                        self.window_.push(self.review)
                    else:
                        self.on_decision(self, waiting)
                elif self._passed == waiting['decision']:
                    # [T388, review R1] the worker refused the pass and the stop waits on: the flow reads it again and has the retry
                    self._passed = None
                    from goal2.ui.native_opportunity import NativeOpportunityFlow
                    self.opportunity = NativeOpportunityFlow(self, waiting['decision'])
                return
            if c.driver.at_half_time:
                return self._watched_stop('half')
            if c.driver.status == 'complete' and not c.has_bench and not self._ended:
                self._ended = True
                return self._watched_stop('full')
            if c.driver.status == 'complete' and not self._completed:
                self._completed = True; self.on_complete(self)
        except Exception as exc:
            if self._failed: raise
            self._failure(f'{type(exc).__name__}: {exc}')

    def _watched_stop(self, phase):
        """[T401, #1222] The board of a computer match, at its half time or after its end."""
        from goal2.ui.native_full_time import WatchedStop
        if not self.controller.quick:
            self.effects.whistle()
        self.review = WatchedStop(self, phase, self.on_leave if phase == 'full' else None)

    def request_substitution(self):
        controller = self.controller
        if (self._pitch_request or controller.substitution_requested or self.stop_box.open
                or self.replay is not None or self.window_.current() is not self):
            return
        if controller.request_bench():
            self._pitch_request = 'wait_for_pause'
            controller.note = 'Requesting substitution…'
            self.refresh()

    def _advance_pitch_request(self, waiting):
        """[designed: owner playtest, T372] Use the verified pause to set the latch and resume on the pitch."""
        driver = self.controller.driver
        data = waiting['event']['data']
        stage = self._pitch_request
        if data['context'] != 'pause':
            self._pitch_request = 'retry_after_set_piece' if data['context'] == 'set_piece' else None
            return False
        if stage == 'wait_for_edit' and data.get('edited') is not True:
            self._pitch_request = None
            return False
        if stage in ('wait_for_pause', 'wait_for_edit'):
            driver.request_view()
            self._pitch_request = 'read_pause' if stage == 'wait_for_pause' else 'read_edit'
            return True
        view = driver.stopped_view
        if view is None:
            self._pitch_request = None
            return False
        data = view.snapshot.data
        requested = data.get('request_substitution')
        if data['substitutions_now'] is not False or type(requested) is not bool:
            self._pitch_request = None
            return False
        if stage == 'read_pause' and requested is False and data['substitutions_left']:
            driver.answer_pause(waiting['decision'], {'edit_only': True, 'request_substitution': True})
            self._pitch_request = 'wait_for_edit'
            return True
        driver.answer_pause(waiting['decision'], {})
        self._pitch_request = None
        self.controller.note = (SUBSTITUTION_QUEUED if requested else
                                'No substitutions left.' if not data['substitutions_left'] else
                                'The substitution request was refused.')
        return True

    def request_bench(self):
        """Esc. [T381] A request the engine cannot take yet, because it already holds a stop the display has not reached, is
        kept and sent once that stop is answered; before T381 it was dropped without a word (review of 7d09ae0, finding 14)."""
        c = self.controller
        before = c.driver.pause_requests
        super().request_bench()
        if (c.has_bench and c.driver.pause_requests == before and not c.driver.pause_outstanding and not c.finished
                and not self.stop_box.open and self.replay is None and not c.commentary_paused):
            c.bench_retry = True
            c.note = BENCH_LATER
            self.refresh()

    def quick_result(self):
        """R. [confirmed: goal2-archaeology T148, 0791:9372 and 0791:92FC; the original's quick engine, 0791:D733, D77B-DA58;
        t156-267..270, t156-310] The display stops pacing at once (HANG ON), and the engine takes the original's R at its next key
        poll and plays the rest as a quick result, with or without a managed side. [T385] Until then a managed match asked
        for a pause and answered it with `quick` (T378), which left a PAUSE line in the commentary."""
        c = self.controller
        if self.review is not None:
            return   # [T401] the whistle has gone and its board is being read: no play is left to skip
        if c.notice is not None and self.stop_box.open:
            self.answer_stop_box(Qt.Key.Key_R)   # [T388] R at the other side's notice plays on, as any key, and is R too
        offer = self.opportunity
        if offer is None:
            super().quick_result()
        else:
            # [designed: #1202; T388] at an offer R passes it. [confirmed: 0791:7FCF, 8062] The original takes any key but Esc
            # there, R included, as a wish to open the bench; here R keeps its one meaning.
            c.quick_result()
            self._result_text(HANG_ON)
        if c.quick:
            c.driver.request_quick()
        if offer is not None:
            offer.quick()
            self.refresh()

    def answer_native(self, decision, answer):
        waiting = self.controller.driver.waiting
        if waiting is None or type(decision) is not int or waiting['decision'] != decision:
            raise ValueError('native screen answer needs its current decision')
        self.controller.driver.answer(answer)

    def handle_key(self, key):
        opportunity = self.opportunity
        if key == Qt.Key.Key_R and (opportunity is not None or (self.controller.notice is not None and self.stop_box.open)):
            self.quick_result()   # [T388] not one of the keys that open the bench or only dismiss a notice
            return True
        if (opportunity is not None and opportunity.phase != 'open' and key != Qt.Key.Key_F1
                and not (opportunity.phase == 'retry' and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter))):
            return True
        return super().handle_key(key)

    def sound(self):
        self.controller.note = 'Match sound muted.' if self.effects.toggle() else 'Match sound on.'
        self.refresh()

    def release_goal(self):
        if self.controller.goal is None: raise ValueError('no painted native goal is held')
        self.controller.dismiss_goal(); self._goal_delivered = None

    def resume_native(self):
        self.controller.driver.resume()

    def closing(self):
        if self._closed: return
        self._closed = True
        if self.controller.effects is not None:
            self.controller.effects.close()
        if self.choice is not None:
            self.choice.close()
        super().closing()
