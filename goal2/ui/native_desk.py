"""[designed: T170bb] The shared S06 presentation for a loaded native owner."""

from goal2.data.goaldat import load as load_goaldat
from goal2.desktop.core_roles import role_code
from goal2.desktop.native_match_model import NativeRoundIdentity
from goal2.desktop.model import CHAMPIONSHIPS, CONTINENTS, MANAGER, PHASES, STAGES, WORLD_CUP
from goal2.ui.native_match_day import NativeMatchDay
from goal2.ui.s06_desk import DeskScreen


_CONTINENT_CHAMPIONSHIPS = {name.casefold(): CHAMPIONSHIPS[number] for number, name in CONTINENTS.items()}


class NativeDeskScreen(DeskScreen):
    GRID = True  # [designed: T215] The concrete native Desk uses the shared cell layout.

    def __init__(self, window, model):
        self.native_round = None
        self._name_edit = None
        super().__init__(window, model)

    @staticmethod
    def _competition(view):
        """[T402, #1225; confirmed: opengoal2 98663526, `draw_silent_results_header` 1771:5BF6] The year, name and phase of the banner: the
        same on the desk and over the round's results, for the manager's own continent."""
        if view.stage in PHASES:
            name = (WORLD_CUP if view.stage >= 5
                    else _CONTINENT_CHAMPIONSHIPS.get(view.team.continent.casefold(), STAGES[view.stage]))
            phase = view.stage_word.strip()
        else:
            name, phase = STAGES.get(view.stage, view.stage_word), ''
        return {'year': view.year, 'name': name, 'phase': phase}

    def refresh(self):
        view = self.model.desk_view(data_path=self.window_.target.goal_dat)
        # [designed: T293] the shared line-art banner takes the same year, name and phase
        competition = self._competition(view)
        self.banner.show_banner(competition, competition['name'])

        manager = view.manager.name.strip() or MANAGER
        self.manager['name'].setText(manager)
        self.manager['rating'].setText(view.rating)
        self.team_name.setText(view.team.name)
        self._native_ranks(self.team_ranks, view.team)
        self.managers.show_manager(manager, view.team.name, view.manager.number)

        fixture = view.fixture
        if fixture is None:
            opponent = ''
            cue = 'No scheduled match'
            self.opponent_ranks['world'].setText('—')
            self.opponent_ranks['continent'].caption.setText('continent')
            self.opponent_ranks['continent'].setText('—')
        else:
            opponent = fixture.opponent.name
            cue = fixture.text
            self._native_ranks(self.opponent_ranks, fixture.opponent)
        self.opponent_name.setText(opponent or '—')
        self.opponent_kind.setText(cue)
        self.play_opponent.setText(opponent)
        self.play_kind.setText(cue)
        roster = [(role_code({'position': row.position, 'code': row.code}), row.line, row.name)
                  for row in view.squad + view.extras]
        self.size_roster(len(roster))
        self.strip.show_rows(view.team.name, roster)
        # [designed: owner playtest] Show the open places on the desk before the player opens Squad.
        campaign = self.model.campaign
        capacity = campaign.squad_capacity
        vacancies = campaign.extra_squad.count(None)
        self.select_squad_option.text_label.setText(f"select squad ({capacity}, {vacancies} free)")
        self.note.setText(self.message or ('The manager has been dismissed.' if view.sacked else ''))

    def _native_ranks(self, labels, country):
        self._ranks(labels, {'world': country.world_rank, 'continent': country.continent,
                             'continental': country.continent_rank})

    def play_next_game(self):
        """[designed: T170bc] Play an explicit committed round, then return to this Desk."""
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        if self.native_round is not None:
            if not self.native_round.native.disposed:
                return self.say('The previous round is still closing.')
            self.native_round.deleteLater()
            self.native_round = None
        try:
            from goal2.desktop.native_desk_fixtures import round_number
            view = self.model.desk_view()
            if view.sacked:
                return self.say('The manager has been dismissed.')
            identity = NativeRoundIdentity(load_goaldat(self.window_.target.goal_dat.read_bytes()), view,
                                            self.model.campaign.name_intent)
            self.native_round = NativeMatchDay(
                self.window_, identity, self.model.campaign.state,
                campaign=self.model.campaign, engine_owner=self.model,
                show_round_results=True, show_bulletins=True, watch_computer=True,
                round_number=round_number(self.model.campaign), competition=self._competition(view),
                on_boundary=self._round_published, on_failure=self._return_from_round,
                on_goal=self._goal, on_tournament=self._round_tournament, on_stats=self._round_stats,
            )
            self.native_round.setParent(self)
            return self.native_round
        except (OSError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            return self.say(str(exc))

    def _round_published(self, day, packet):
        self._return_from_round(day, 'Round complete.')

    def _return_from_round(self, day, message):
        day.close()
        if day is not self.native_round or self not in self.window_.stack or self.window_.career is not self.model:
            return
        while self.window_.current() is not self:
            self.window_.pop()
        self.say(message)

    @staticmethod
    def _goal(pitch, event):
        from goal2.ui.replays import goal_data, offer_goal

        scorer = pitch.controller.goal_scorer(event['data']['player'])
        record = goal_data(pitch, event, scorer=scorer, menu=pitch.recorded_menu)
        offer_goal(pitch, record, pitch.replay_auto, pitch.release_goal)

    @staticmethod
    def _round_tournament(flow):
        """[designed: T331, #509] S15's *tournament* before a native managed match: S12 over the round's live memory
        at the pre-match stop (`flow.model.state`, the held view's memory), not the committed campaign's, which lacks
        the round's results already played (S14's before-results board)."""
        from goal2.desktop.native_tournament import read_image
        from goal2.engine.original_match.image import Image
        from goal2.ui.native_tournament import NativeTournamentScreen
        try:
            from goal2.core.views import display_player_names
            from goal2.desktop.core_names import resolver_for

            image = Image.from_memory_component(flow.model.state.mem)
            with display_player_names(resolver_for(image, flow.window.target.goal_dat, flow.name_intent)):
                view = read_image(image)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return flow.window.current().say(f'Cannot read the native tournament: {exc}')
        return flow.window.push(NativeTournamentScreen(flow.window, view))

    @staticmethod
    def _round_stats(_, menu):
        """[designed: T331] S15's *match stats* before kick-off: none yet, in the template route's own words
        (`MatchDay.show_stats`)."""
        menu.say('No statistics before kick-off.')

    def close_native_round(self):
        if self.native_round is not None:
            self.native_round.close()

    def select_squad(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.ui.native_squad import NativeSquadScreen
        try:
            screen = NativeSquadScreen(self.window_, self.model)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot read the native squad: {exc}')
        return self.window_.push(screen)

    def team_tactics(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.ui.native_desk_tactics import NativeDeskTacticsScreen
        try:
            screen = NativeDeskTacticsScreen(self.window_, self.model)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native Team tactics: {exc}')
        return self.window_.push(screen)

    def team_info(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.ui.native_team_info import NativeTeamInfoScreen
        try:
            screen = NativeTeamInfoScreen(self.window_, self.model)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native Team info: {exc}')
        return self.window_.push(screen)

    def fixture_list(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.ui.s11_fixtures import FixturesScreen
        try:
            screen = FixturesScreen(self.window_, self.model)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native fixtures: {exc}')
        return self.window_.push(screen)

    def tournament(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.desktop.native_tournament import read
        from goal2.ui.native_tournament import NativeTournamentScreen
        try:
            view = read(self.model.campaign, data_path=self.window_.target.goal_dat)
            screen = NativeTournamentScreen(self.window_, view)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native Tournament: {exc}')
        return self.window_.push(screen)

    def history(self):
        if self.window_.current() is not self or self.window_.career is not self.model:
            return None
        from goal2.desktop.native_history import read
        from goal2.ui.native_history import NativeHistoryScreen
        try:
            view = read(self.model.campaign, data_path=self.window_.target.goal_dat)
            screen = NativeHistoryScreen(self.window_, view, others=self._history_countries)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            return self.say(f'Cannot open native History: {exc}')
        return self.window_.push(screen)

    def _history_countries(self):
        """[T404, #1230] Enter on your own history: the list of every country, each with its history."""
        from goal2.ui.native_history_countries import NativeHistoryCountriesScreen
        try:
            screen = NativeHistoryCountriesScreen(self.window_, self.model)
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            self.window_.pop()
            return self.say(f'Cannot open the countries: {exc}')
        return self.window_.push(screen)

    def activate(self, option):
        if not self.naming:
            return super().activate(option)

    def _owns_name_line(self):
        return self.window_.current() is self and self.window_.career is self.model

    def rename(self):
        if self.naming or not self._owns_name_line():
            return None
        view = self.model.desk_view()
        if view.sacked:
            return self.say('The manager has been dismissed.')
        self._name_edit = self.model.campaign, view
        return super().rename()

    def _name_placeholder(self):
        return self._name_edit[1].manager.name.strip() or MANAGER

    def _commit_name(self, text):
        campaign, view = self._name_edit
        if self.model.campaign is not campaign:
            raise ValueError('The manager name edit is stale. Reopen the name line.')
        try:
            return self.model.rename_manager(text, revision=view.revision, manager=view.manager.number)
        except RuntimeError as exc:
            raise ValueError(str(exc)) from exc

    def give_name(self):
        if self.naming and self._owns_name_line():
            return super().give_name()

    def close_name(self):
        self._name_edit = None
        super().close_name()

    def closing(self):
        self.close_native_round()
        super().closing()

    def recordings(self, kind):
        """[designed: T170cc] Open the existing self-contained recording for this Desk."""
        if not self.naming and self.window_.current() is self and self.window_.career is self.model:
            return super().recordings(kind)
