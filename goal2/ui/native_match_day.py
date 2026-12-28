"""[designed: T170at/#869] One explicit retained native match-day entry.

From the final whistle the screens are those of goal2/ui/native_full_time.py; the round goes on by itself under them [T401]."""

from PySide6.QtCore import QObject, QTimer

from goal2.game.native_season import NativeSeasonOwner
from goal2.game.season import SeasonSession, canonical_hash
from goal2.game.season_publication import SeasonCampaign, SeasonPublication
from goal2.ui.cells import Cells
from goal2.ui.held_prematch import HeldPrematchFlow
from goal2.ui.match_day import MatchDay, action_replay_setting
from goal2.ui.native_pitch import NativePitchScreen
from goal2.ui.screen import Screen


class NativeMatchOpening(Screen):
    GRID = True
    title = 'Native match'
    escape_text = 'Cancel'

    def __init__(self, day):
        super().__init__(day.window)
        self.closing = day.close
        body = Cells(90, 25, 'nativeMatchOpening')
        self.body_layout.addWidget(body, 1)
        self.status = body.text('Opening the native match…', 'h1', 0, 0, 90)

    def escape(self):
        self.closing()
        self.window_.pop()


class NativeMatchDay(QObject):
    """One explicit route action with a single reply consumer at every phase."""

    _settings_path = MatchDay._settings_path
    _settings = MatchDay._settings

    def __init__(self, window, model, state, *, on_boundary, on_failure, on_goal,
                 on_tournament, on_stats, watch=None, show_bulletins=False,
                 show_round_results=False, round_number=None, campaign=None, engine_owner=None, watch_computer=False,
                 competition=None):
        super().__init__(window)
        if not all(callable(callback) for callback in
                   (on_boundary, on_failure, on_goal, on_tournament, on_stats)):
            raise ValueError('Native match day requires explicit owner callbacks.')
        if watch is not None and type(watch) is not bool:
            raise ValueError('The watch preference must be a boolean or None.')
        if type(show_bulletins) is not bool:
            raise ValueError('The bulletin preference must be a boolean.')
        if type(show_round_results) is not bool:
            raise ValueError('The round results preference must be a boolean.')
        if type(watch_computer) is not bool:
            raise ValueError('The computer-match watch preference must be a boolean.')
        if round_number is not None and (type(round_number) is not int or round_number < 1):
            raise ValueError('The displayed round number must be a positive integer or None.')
        if campaign is not None and (not isinstance(campaign, SeasonCampaign)
                                    or campaign.canonical_hash != canonical_hash(state)):
            raise ValueError('The native match day must start from its campaign state.')
        country = model.state.managed_country
        self.window = window
        self.model = model
        self.on_boundary = on_boundary
        self.on_failure = on_failure
        self.on_goal = on_goal
        self.on_tournament = on_tournament
        self.on_stats = on_stats
        self.watch = watch
        self.show_bulletins = show_bulletins
        self.show_round_results = show_round_results
        self.round_number = round_number
        self.competition = competition   # [T402, #1225] the banner of the round's results
        self.results = None
        self.round_screen = None
        self.bulletin = None
        self.preferences = None
        self.entry_observation = None
        self.earlier = []    # [T433, #1213] the round's observations up to each watched match: each has only what was played since the last
        self.publication = SeasonPublication(campaign) if campaign is not None else None
        self.campaign_revision = campaign.revision if campaign is not None else None
        self.squad_capacity = campaign.squad_capacity if campaign is not None else 20
        self.phase = 'opening'
        self.prematch = None
        self.pitch = None
        self.cover = None    # [T401] what stands over the pitch from the match's end until the round's results
        self.timer = QTimer(self)
        self.timer.setInterval(20)
        self.timer.timeout.connect(self.poll)
        owner = model if engine_owner is None else engine_owner
        # [designed: T335, T336] The campaign's filled extra places: the held match lists them on its bench.
        extras = [word for word in (campaign.extra_squad if campaign is not None else ()) if word is not None]
        self.native = NativeSeasonOwner(owner, state, frames=True, post_match_review=True, extra_players=extras,
                                        watch=watch_computer, owner_substitutions=campaign is not None)
        if self.native.managed_country != country:
            self.native.close()
            raise ValueError('The identity model belongs to another native country.')
        try:
            self.opening = window.push(NativeMatchOpening(self))
        except Exception:
            self.native.close()
            raise
        window.destroyed.connect(self.close)
        self.timer.start()

    def poll(self):
        if self.phase in ('closed', 'failed', 'finished'):
            return
        try:
            if self.phase in ('opening', 'advancing'):
                status = self.native.poll()
                if status == 'lost':
                    self.fail(self.native.message)
                elif self.phase == 'opening' and status == 'boundary':
                    self.native.take_observations()
                    self.phase = 'advancing'
                    # [designed: T303] The day presses the Play action, so its pre-step (the
                    # retirement scan, the finals-squad news, #693) runs before every round.
                    self.native.press()
                elif status == 'watching':
                    self.open_watched()
                elif status == 'prematch':
                    if self.show_round_results and self.window.current() is not self.opening:
                        return
                    self.entry_observation = self.take_observation()
                    if self.show_round_results:
                        self.open_round_results()
                    else:
                        self.open_prematch()
                elif status == 'boundary':
                    if (self.phase == 'advancing' and status == 'boundary'
                            and self.native.boundary_status in SeasonSession.PRESS_PAUSES):
                        self.pause_boundary()
                    else:
                        self.deliver_boundary()
            elif self.phase == 'prematch' and self.native.status == 'lost':
                self.fail(self.prematch.message)
            elif self.phase == 'watching':
                if self.pitch.controller.driver.status == 'complete':
                    self.watched_completed(self.pitch)
            elif self.phase == 'watch_resuming':
                if self.pitch.controller.driver.status == 'resumed':
                    self.leave_watched()
            elif self.phase == 'resuming':
                driver = self.pitch.controller.driver
                if driver.status == 'resumed':
                    self.deliver_boundary()
                elif driver.status == 'complete':
                    self.completed(self.pitch)
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.fail(str(exc))

    def open_watched(self):
        """[designed: T356, #570] A computer match the player ticked: the pitch opens at once (no round results, no pre-match,
        nothing to decide), and the managed match's own entry follows its resume.

        [T386, #1194; confirmed: goal2-archaeology static/goal-exe/named/seg_0791_01.c, 0791:0C65 `action_replay`] the goal questions
        depend on the Ins flag and on a match being set up, on no managed side: the stored flag counts here too. There is no
        pre-match menu to take a saved goal's elevens from, so the pitch reads them from the memory it starts on."""
        self.earlier.append(self.take_observation())
        connection = self.native.handoff()
        self.pitch = self.window.push(NativePitchScreen(
            self.window, self.model, self.native, connection=connection,
            on_decision=self.unexpected_stop, on_goal=self.on_goal,
            on_complete=self.watched_completed, on_failure=lambda _, message: self.fail(message),
            replay_auto=action_replay_setting(self._settings()), on_leave=lambda *over: self.match_over(*over)))
        self.pitch.recorded_menu = self.pitch.controller.kickoff_lineups()
        self.phase = 'watching'

    def watched_completed(self, screen):
        if screen is not self.pitch or self.phase != 'watching':
            return
        self.pitch.resume_native()
        self.phase = 'watch_resuming'

    def match_over(self, pitch, image, cover):
        """[T401, #1220, #1221; confirmed: opengoal2 98663526, `run_match` 0791:F1F6] The match's screens are done: the pitch does not come
        back. The table of the match's group follows a competitive match, while the engine plays the round's other matches."""
        from goal2.ui.native_full_time import FRIENDLY, tournament_view
        from goal2.ui.native_tournament import NativeTournamentScreen

        self.cover = cover
        # [T428] the match of this pitch: while a computer match's board is read, the engine goes on to the managed one
        fixture = pitch.controller.pending
        if fixture.kind != FRIENDLY:
            view = tournament_view(self.window, image, pitch.controller.driver.name_intent)
            self.window.push(NativeTournamentScreen(self.window, view, after=(fixture.side_a, fixture.side_b), onward=self.window.pop))

    def leave_watched(self):
        if self.window.current() is not self.cover:
            return   # the table, or the help over it, is still read
        pitch, self.pitch = self.pitch, None
        self.window.remove(pitch)
        cover, self.cover = self.cover, None
        self.window.remove(cover)
        pitch.closing()
        self.phase = 'advancing'

    def earlier_rows(self, packet):
        """[T433, #1213] The results before the round's watched matches, which the season reports only once."""
        from goal2.game.native_round_view import RoundFixtureRows
        fixtures = RoundFixtureRows(packet['state'], self.model.goaldat.country_names)
        return [row for seen in self.earlier for row in fixtures.rows(seen['observation'])]

    def open_round_results(self):
        from goal2.game.native_round_view import NativeRoundResults
        from goal2.ui.s14_round import RoundScreen

        self.results = NativeRoundResults(self.entry_observation, self.native.fixture,
                                          self.model.goaldat.country_names, self.round_number)
        self.results.before['results'][:0] = self.earlier_rows(self.entry_observation)
        self.phase = 'before_results'
        self.round_screen = self.window.push(RoundScreen(self.window, self.results.before, self.finish_before_results,
                                                         competition=self.competition, managed=self.model.state.managed_country))

    def leave_results(self, phase):
        if self.phase != phase or self.window.current() is not self.round_screen:
            return False
        self.window.pop()
        self.round_screen = None
        return True

    def finish_before_results(self):
        if self.leave_results('before_results'):
            try:
                self.open_prematch()
            except (KeyError, RuntimeError, TypeError, ValueError) as exc:
                self.fail(str(exc))

    def open_prematch(self):
        native = self.native
        self.prematch = HeldPrematchFlow(
            self.window, self.model, native.controller, native.fixture, native.replies,
            on_handoff=self.handoff, on_close=lambda _: self.close(),
            on_tournament=self.on_tournament, on_stats=self.on_stats, watch=self.watch,
            squad_capacity=self.squad_capacity,
        )
        self.phase = 'prematch'
        self.prematch.open()

    def handoff(self, flow, packet, preferences):
        from goal2.ui.s15_match_menu import MenuScreen

        try:
            if self.phase != 'prematch' or flow is not self.prematch or self.opening not in self.window.stack:
                raise ValueError('Unexpected native pitch handoff.')
            connection = self.native.handoff()
            if connection.packet != packet:
                raise ValueError('Native first-packet identity changed.')
            menu = next((screen for screen in reversed(self.window.stack)
                         if isinstance(screen, MenuScreen) and screen.day is flow), None)
            sides = (self.native.fixture.side_a, self.native.fixture.side_b)
            recorded_menu = ({str(side): menu.lineups[country] for side, country in enumerate(sides)}
                             if menu is not None else {})
            pitch = NativePitchScreen(
                self.window, self.model, self.native, connection=connection,
                on_decision=self.unexpected_stop, on_goal=self.on_goal,
                on_complete=self.completed, on_failure=lambda _, message: self.fail(message),
                half_time_controls=True, choice_controls=True, pause_controls=True,
                opportunity_controls=True, substitution_controls=True, extra_time_controls=True,
                replay_auto=preferences['replay_auto'], recorded_menu=recorded_menu, name_intent=flow.name_intent,
                on_leave=self.match_over,
            )
            if preferences['watch'] is False:
                pitch.quick_result()
            self.preferences = dict(preferences)
            # The pre-match pages above this flow's opening page own no lease after handoff.
            while self.window.current() is not self.opening:
                page = self.window.stack.pop()
                self.window.page.removeWidget(page)
                page.deleteLater()
            self.pitch = self.window.push(pitch)
            self.phase = 'playing'
        except (IndexError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.fail(str(exc))

    def unexpected_stop(self, screen, waiting):
        context = waiting['event']['data'].get('context')
        raise ValueError(f'Unexpected native stopped context: {context}')

    def completed(self, screen):
        if screen is not self.pitch:
            raise ValueError('Native completion belongs to another pitch.')
        self.pitch.resume_native()
        self.phase = 'resuming'

    def take_observation(self):
        observations = self.native.take_observations()
        if len(observations) != 1:
            raise ValueError('Native match day expected one verified observation.')
        return observations[0]

    def deliver_boundary(self):
        if self.window.current() is not (self.cover or self.opening):
            return   # the table, or the help over it, is still read
        observation = self.take_observation()
        self.timer.stop()
        if self.show_round_results and self.open_boundary_results(observation):
            return
        self.show_boundary(observation)

    def pause_boundary(self):
        """[designed: T303] A press pause (a boundary with no played fixture): its pages show through
        the existing S05 bulletin projection, nothing is published, and the day presses again."""
        observation = self.take_observation()
        pages = self.pause_pages(observation)
        if pages:
            from goal2.ui.s05_bulletin import BulletinScreen
            self.phase = 'pause_bulletin'
            self.bulletin = self.window.push(BulletinScreen(
                self.window, pages, lambda: self.finish_pause(observation)))
            return
        self.press_again()

    def pause_pages(self, observation):
        if not self.show_bulletins:
            return []
        from goal2.game.bulletin_view import native_bulletins
        return native_bulletins(observation['observation'])

    def finish_pause(self, observation):
        if self.phase == 'pause_bulletin' and self.window.current() is self.bulletin:
            self.window.pop()
            self.bulletin = None
            self.press_again()

    def press_again(self):
        if self.phase in ('closed', 'failed', 'finished'):
            return
        try:
            self.phase = 'advancing'
            self.native.press()
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.fail(str(exc))

    def open_boundary_results(self, observation):
        from goal2.game.native_round_view import completed_round_results
        from goal2.ui.s14_round import RoundScreen

        if self.results is None:
            before = completed_round_results(observation, self.model.goaldat.country_names, self.round_number)
            before['results'][:0] = self.earlier_rows(observation)
            if not before['results']:
                return False
            after = None
        else:
            before = self.results.before
            after = self.results.after(observation)
        self.phase = 'after_results'
        self.round_screen = self.window.push(RoundScreen(
            self.window, before, lambda: self.finish_after_results(observation),
            after=after, onward_text='Continue round', competition=self.competition,
            managed=self.model.state.managed_country))
        return True

    def finish_after_results(self, observation):
        if self.leave_results('after_results'):
            try:
                self.show_boundary(observation)
            except (KeyError, RuntimeError, TypeError, ValueError) as exc:
                self.fail(str(exc))

    def show_boundary(self, observation):
        if self.show_bulletins:
            from goal2.game.bulletin_view import native_bulletins
            from goal2.ui.s05_bulletin import BulletinScreen

            packets = (*self.earlier, self.entry_observation, observation)
            pages = native_bulletins(*(packet['observation'] for packet in packets if packet is not None))
            if pages:
                self.phase = 'bulletin'
                self.bulletin = self.window.push(BulletinScreen(
                    self.window, pages, lambda: self.finish_bulletin(observation)))
                return
        self.finish_boundary(observation)

    def finish_bulletin(self, observation):
        if self.phase == 'bulletin' and self.window.current() is self.bulletin:
            self.window.pop()
            self.bulletin = None
            self.finish_boundary(observation)

    def finish_boundary(self, observation):
        if self.phase in ('publishing', 'finished', 'failed', 'closed'):
            return
        self.phase = 'publishing'
        try:
            if self.publication is not None:
                if self.publication.campaign.revision != self.campaign_revision:
                    raise ValueError('The campaign changed while the native round was open.')
                self.publication.complete_native(self.native, observation)
                if self.pitch is not None:
                    self.publication.campaign.remember_explicit_names(self.pitch.controller.driver.name_intent)
            self.phase = 'finished'
            self.on_boundary(self, observation)
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.fail(str(exc))

    def fail(self, message):
        if self.phase in ('failed', 'closed'):
            return
        self.close()
        self.phase = 'failed'
        self.opening.status.setText(message or 'The native match could not continue.')
        self.on_failure(self, message)

    def close(self, *_):
        if self.phase in ('closed', 'failed'):
            return
        self.phase = 'closed'
        self.timer.stop()
        if self.publication is not None:
            self.publication.cancel()
        if self.prematch is not None:
            self.prematch.close()
        if self.pitch is not None:
            self.pitch.closing()
        if self.round_screen is not None:
            self.round_screen.timer.stop()
        self.native.close()
