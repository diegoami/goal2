"""[designed: T386] The v0.2 milestone review (#1191): a watched match's goal questions (#1194) and the half-time board under help
(#1193).

[confirmed: goal2-archaeology static/goal-exe/named/seg_0791_01.c, 0791:0C65 `action_replay`] The original asks *action replay?* when
[A923]+0x41 (Ins) and DS:0C1E (a match is set up) are on; it looks at no managed side, so another country's watched match asks too.
"""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.tests import requires

requires.require(modules=('PySide6',))

from PySide6.QtCore import Qt

from goal2.tests import test_native_computer_pitch_t376 as _computer
from goal2.tests.test_native_driver_t170ac import event
from goal2.tests.test_season_pitch_t170ab import frame


class WatchedGoal(unittest.TestCase):
    """The pitch `NativeMatchDay.open_watched` itself opens, over T376's double of a match of two computer sides."""

    def watched_pitch(self, stored=None):
        from goal2.ui.match_day import SETTINGS, store_action_replay
        from goal2.ui.native_desk import NativeDeskScreen
        from goal2.ui.native_match_day import NativeMatchDay
        _computer.ComputerMatch.setUpClass()
        case = _computer.ComputerMatch('test_a_substitution_without_a_managed_side_shows_no_notice_and_the_match_plays_on')
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.win.pop()
        if stored is not None:
            store_action_replay(case.win.target.root / SETTINGS, stored)
        used, case.owner = case.owner, _computer.Owner()   # `open_watched` takes the hand-off itself
        case.owner.status, case.owner.controller, case.owner.fixture = used.status, used.controller, used.fixture
        day = SimpleNamespace(window=case.win, model=case.model, native=case.owner, take_observation=lambda: None, earlier=[],
                              unexpected_stop=lambda *a: self.fail('a computer match decides nothing'),
                              on_goal=NativeDeskScreen._goal, watched_completed=lambda s: None, fail=case.failures.append)
        for name in ('_settings_path', '_settings'):
            setattr(day, name, getattr(NativeMatchDay, name, lambda *a: None).__get__(day))
        identity = {'countries': ['ONE', 'TWO'], 'roles': {}, 'managed': None, 'kind': 'Qualifying'}
        elevens = {'0': ('4-4-2', [('F', 'First player')]), '1': ('5-3-2', [('G', 'Second player')])}
        with patch('goal2.ui.native_pitch.pitch_identity', return_value=identity), \
             patch('goal2.engine.original_match.image.Image.from_memory_component') as image, \
             patch('goal2.ui.native_pitch.NativePitchController.kickoff_lineups', return_value=elevens, create=True):
            image.return_value.rd.return_value = 0
            NativeMatchDay.open_watched(day)
        self.assertEqual(day.phase, 'watching')
        case.screen = day.pitch
        case.screen.timer.stop()
        return case

    def goal(self, case):
        case.tick()
        case.owner.batch(frames=[frame(0, 3)])
        case.tick(); case.app.processEvents(); case.tick()
        goal = event('goal', {'team': 0, 'player': 4})
        goal['score'] = [1, 0]
        last = frame(1, 4)
        last['score'] = [1, 0]
        case.owner.batch(events=[goal], total=4)
        case.tick()
        case.owner.batch(frames=[last], total=4)
        case.screen.controller.driver.step_speed(0)
        case.tick(); case.app.processEvents()
        with patch('goal2.ui.native_pitch.Memory', create=True) as memory:
            memory.return_value.raw_player_name.return_value = 'A Scorer'
            case.tick()
        self.assertEqual(case.failures, [])

    def test_a_goal_of_a_watched_match_asks_for_the_replay_while_ins_is_on(self):
        for stored in (None, True):   # a new data folder starts with the flag on, as the original's new career
            with self.subTest(stored=stored):
                case = self.watched_pitch(stored)
                self.goal(case)
                self.assertTrue(case.screen.stop_box.open)
                self.assertEqual(case.screen.stop_box.kind, 'replay')

    def test_a_goal_of_a_watched_match_asks_nothing_while_ins_is_off(self):
        case = self.watched_pitch(False)
        self.goal(case)
        self.assertFalse(case.screen.stop_box.open)
        self.assertIsNone(case.screen.controller.goal)

    def test_a_goal_saved_from_a_watched_match_holds_both_elevens(self):
        case = self.watched_pitch(True)
        self.goal(case)
        self.assertEqual({side: rows for side, (_, rows) in case.screen.goal_record['menu'].items()},
                         {'0': [('F', 'First player')], '1': [('G', 'Second player')]})


class Lineups(unittest.TestCase):
    def test_the_elevens_are_the_first_eleven_of_each_country_with_the_match_menus_roles(self):
        from goal2.engine.original_match.image import Image
        from goal2.game import roles
        from goal2.tests.test_prematch_preview_t170s import reference_raw
        from goal2.ui.native_pitch import lineups, watched_state
        image = Image.from_bytes(reference_raw())
        state = watched_state(image, SimpleNamespace(player_renames={}, manager_name=''))
        result = lineups(state, (6, 32), lambda word: f'player {word}')
        for side, country in (('0', 6), ('1', 32)):
            formation, rows = result[side]
            eleven = list(image.squad(country))[:11]
            self.assertEqual([name for _, name in rows], [f'player {word}' for word in eleven])
            self.assertEqual([code for code, _ in rows], [roles.role(state, state.players[word][6])[0] for word in eleven])
            self.assertEqual(sum(int(n) for n in formation.split('-')),
                             sum(state.players[word][6] != 0 for word in eleven), 'the formation leaves out the keeper only')


@requires.need(files=('GOAL.DAT',))
class HelpAtHalfTime(unittest.TestCase):
    def test_help_over_the_first_view_delays_the_board_and_no_later_view_opens_it_again(self):
        from goal2.tests import test_native_rename_screens_t353 as screens
        from goal2.tests.test_stopped_view_t170af import respond
        from goal2.ui.native_half_time import NativeHalfTimeScreen
        from goal2.ui.s15_match_menu import MenuScreen
        from goal2.ui.s20_board import BoardScreen
        from goal2.ui.s22_help import HelpScreen

        def names(case):
            return [type(screen).__name__ for screen in case.win.stack if isinstance(
                screen, (NativeHalfTimeScreen, MenuScreen, BoardScreen, HelpScreen))]

        seen = {}

        def under_help(owner, reply):
            """The first view arrives while help covers the half-time screen."""
            case = seen['case']
            case.key(Qt.Key.Key_F1)
            self.assertIsInstance(case.win.current(), HelpScreen)
            respond(owner, reply)
            case.tick()
            seen['under help'] = names(case)
            case.key(Qt.Key.Key_Escape)
            case.tick()
            seen['help closed'] = names(case)

        original = screens._pitch.WindowControls.setUp

        def set_up(case):
            seen['case'] = case
            original(case)

        with patch.object(screens, 'respond', under_help), patch.object(screens._pitch.WindowControls, 'setUp', set_up):
            case, page, image, data, packet = screens.Screens.reach(self, 'half_time')
        self.assertEqual(seen['under help'], ['NativeHalfTimeScreen', 'HelpScreen'])
        self.assertEqual(seen['help closed'], ['NativeHalfTimeScreen', 'MenuScreen', 'BoardScreen'])
        self.assertEqual(names(case), ['NativeHalfTimeScreen'])   # `reach` pressed the board's key and S15's *players*
        page.request_read()                                       # a later view, as after an edit
        respond(case.owner, packet(3))
        case.tick()
        self.assertEqual(names(case), ['NativeHalfTimeScreen'])
        self.assertEqual(case.failures, [])


if __name__ == '__main__':
    unittest.main()
