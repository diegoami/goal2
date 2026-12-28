"""T401 (#1220, #1221, #1222): what follows the final whistle, and the boards of a watched computer match.

[confirmed: opengoal2 98663526, src/pascal/matchday.pas, `run_match` 0791:F1F6 and `pre_half_sequence` 0791:9A32; t156-192, t156-193, t156-198,
t156-310, t156-316] The board; on Enter or Esc the match menu with *exit*; the summary question after a watched match; the group's table
after a competitive one. A computer match has both boards, and its menu only on Enter or Esc.
"""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from goal2.game.native_fixture_watch import toggle_fixture_watch
from goal2.tests import requires
from goal2.tests.test_native_fixture_watch_t354 import second_round


def board_probe(state, ticks):
    """Under PyPy: what `watched_preview` reads at a computer match's half time and end, beside the board the original drew there."""
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.match_board import stopped_board
    from goal2.game.season_worker import SeasonRequestError, SeasonWorker
    for number in ticks:
        state = toggle_fixture_watch(state, number)['state']
    worker, request = SeasonWorker(), [0]

    def ask(action, **values):
        request[0] += 1
        return worker.dispatch(dict(op='season', request=request[0], action=action, **values))

    def refused():
        try:
            ask('watched_preview')
        except SeasonRequestError:
            return True
        return False

    ask('open', state=state, watch=True)
    ask('press')
    ask('configure', frames=True)
    match, drawn, read, early = worker.session.pending_match, {}, {}, refused()
    emit = match._emit

    def keep(kind, *args, **values):   # the board as it is at the moment the original draws it
        if kind in ('half_time', 'full_time'):
            board = match._board()
            drawn[kind] = dict(statistics=board['statistics'], bars=board['bars'])
        return emit(kind, *args, **values)
    match._emit = keep
    ends, in_play = [], None
    while True:
        part = ask('next', count=32)
        kinds = [event['kind'] for event in part['events']]
        if 'half_time' in kinds:
            ends.append(kinds[-1])
        if 'half_time' in kinds or part['exhausted']:
            before = match.records_after()
            packet = ask('watched_preview')
            assert match.records_after() == before == packet['state']
            name = 'half_time' if 'half_time' in kinds else 'full_time'
            read[name] = stopped_board(Image.from_state(packet['state'], engine_tables.load()).memory_component())
            read[name]['over'] = packet['preview']['over']
        elif in_play is None:
            in_play = refused()
        if part['exhausted']:
            break
    return dict(early=early, in_play=in_play, ends=ends, drawn=drawn, read=read)


@requires.need(slow=True)
class Worker(unittest.TestCase):
    def test_the_boards_of_a_computer_match_are_read_as_the_original_draws_them(self):
        from goal2.tests.pypy_engine import call
        result = call(__name__ + ':board_probe', second_round(), [2])
        self.assertEqual((result['early'], result['in_play']), (True, True))      # read at the two stops only
        self.assertEqual(result['ends'], ['half_time'])                           # the batch ends at the event
        for name in ('half_time', 'full_time'):
            self.assertEqual({k: result['read'][name][k] for k in ('statistics', 'bars')}, result['drawn'][name], name)
        self.assertEqual((result['read']['half_time']['over'], result['read']['full_time']['over']), (False, True))
        self.assertNotEqual(result['drawn']['half_time'], result['drawn']['full_time'])


class Reply(unittest.TestCase):
    def packet(self):
        from goal2.game import engine_tables
        from goal2.game.season import canonical_hash
        from goal2.engine.original_match.image import Image
        image = Image.from_state(second_round(), engine_tables.load())
        for at, country in ((0x9B34, 6), (0x9B36, 32)):
            image.memory[image.DS * 16 + at:image.DS * 16 + at + 2] = country.to_bytes(2, 'little')
        state = image.state(engine_tables.load())
        return dict(request=4, action='watched_preview', state=state,
                    preview=dict(schema='goal2/watched-preview/1', event_count=9, over=False, state_hash=canonical_hash(state)))

    def test_a_reply_of_another_request_point_half_match_or_state_is_refused(self):
        from goal2.game.watched_view import WatchedMatchView
        good, asked = self.packet(), dict(request=4, event_count=9, over=False, sides=(6, 32))
        self.assertEqual(WatchedMatchView.from_packet(good, **asked).sides, (6, 32))
        for change in (dict(request=5), dict(event_count=8), dict(over=True), dict(sides=(6, 31))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                WatchedMatchView.from_packet(good, **asked | change)
        for bad in (dict(good, state=dict(good['state'], load=1)), dict(good, action='completed_preview'), dict(good, extra=1), None):
            with self.assertRaises(ValueError):
                WatchedMatchView.from_packet(bad, **asked)


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class Screens(unittest.TestCase):
    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, key = _Window.setUp, _Window.close_window, _Window.key
    del _Window

    def table(self, after, **changes):
        from goal2.ui.native_tournament import NativeTournamentScreen
        names = {country: f'Country {country}' for country in range(1, 9)}
        groups = tuple(dict(continent=1 + (number > 1), group=number, managed=number == 1, matches=(),
                            rows=[dict(country=c, name=names[c], played=1, won=1, drawn=0, lost=0, goals_for=2, goals_against=1, points=2)
                                  for c in (range(1, 5) if number == 1 else range(5, 9))]) for number in (1, 2))
        from goal2.desktop.native_tournament import TournamentView
        view = TournamentView(**dict(managed_country=1, managed_continent=1, year=1992, stage=1, world=False, _groups=groups, _finals=(),
                                     _scorers={}, finals_count=0, _brackets={}) | changes)
        gone = []
        screen = self.window.push(NativeTournamentScreen(self.window, view, after=after, onward=lambda: gone.append(1)))
        return screen, gone

    def test_the_table_after_a_match_is_that_of_its_group_and_any_key_goes_on(self):
        from PySide6.QtCore import Qt
        for after, group in (((2, 3), 1), ((8, 5), 2), ((1, 8), 1)):       # yours, another continent's, and a match of no group
            screen, gone = self.table(after)
            self.assertEqual(screen.shown_group()['group'], group)
            self.assertEqual(len(screen.table()), 4)
            for widget in (*screen.display_tabs, *screen.continent_tabs):
                self.assertTrue(widget.isHidden())
            self.assertNotIn("Use", screen.area.shown_text(), "nor the instructions of the page's choices")
        shown = screen.table()
        for number, key in enumerate((Qt.Key.Key_Down, Qt.Key.Key_Space, Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_X), 1):
            self.key(key)
            self.assertEqual((len(gone), screen.table()), (number, shown))
        self.key(Qt.Key.Key_Shift)
        self.key(Qt.Key.Key_F1)
        self.assertEqual(len(gone), 5)
        self.assertEqual(type(self.window.current()).__name__, 'HelpScreen')

    def test_the_page_before_a_round_is_the_originals_wait(self):
        """[T436, #673; confirmed: t156-002-hang-on-a-tick.png] The corner and *HANG ON A TICK*; a round that cannot go on says why, whole."""
        from PySide6.QtCore import Qt
        from goal2.desktop import fixed_page
        from goal2.ui.corner_block import CornerBlock
        from goal2.ui.native_match_day import NativeMatchOpening
        closed = []
        screen = self.window.push(NativeMatchOpening(SimpleNamespace(window=self.window, close=lambda: closed.append(True))))
        self.app.processEvents()
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.mapTo(screen, corner.rect().topLeft()).x(), screen.head.text()), (0, 'HANG ON A TICK'))
        why = 'ValueError: ' + 'the round differs from its saved boundary, ' * 4 + 'so it stops here.'
        screen.failed(why)
        self.app.processEvents()
        self.assertEqual((screen.head.text(), screen.detail.text(), fixed_page.problems(self.window)), ('', why, []))
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(closed, [True])
        self.assertIsNot(self.window.current(), screen)

    def test_only_a_match_with_a_table_is_followed_by_it(self):
        from goal2.ui import native_match_day
        for kind, tables in ((1, 0), (3, 1), (10, 1)):
            window = Mock()
            # [T428] the engine is at the next match by then, of the other kind: the match that is over is the pitch's own
            after = SimpleNamespace(kind=2 if kind == 1 else 1, side_a=7, side_b=5)
            day = SimpleNamespace(window=window, native=SimpleNamespace(fixture=after))
            pitch = SimpleNamespace(controller=SimpleNamespace(driver=SimpleNamespace(name_intent={}),
                                                               pending=SimpleNamespace(kind=kind, side_a=6, side_b=32)))
            with patch('goal2.ui.native_full_time.tournament_view') as view, \
                 patch('goal2.ui.native_tournament.NativeTournamentScreen') as screen:
                native_match_day.NativeMatchDay.match_over(day, pitch, 'image', 'cover')
            self.assertEqual((view.call_count, screen.call_count, window.push.call_count), (tables,) * 3, kind)
            self.assertEqual(day.cover, 'cover')
            if tables:
                self.assertEqual(screen.call_args.kwargs['after'], (6, 32))



@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class ComputerMatch(unittest.TestCase):
    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, key = _Window.setUp, _Window.close_window, _Window.key
    del _Window

    def stop(self, phase, quick=False):
        from goal2.game.watched_view import WatchedMatchView
        from goal2.ui.kits import Kits
        from goal2.ui.native_full_time import WatchedStop
        from goal2.ui.s20_board import COUNTERS
        view = WatchedMatchView.from_packet(Reply.packet(self), request=4, event_count=9, over=False, sides=(6, 32))
        events = [dict(kind='half_time', minute=45, score=[0, 1], data={})]
        if phase == 'full':
            events.append(dict(kind='full_time', minute=90, score=[2, 1], data=dict(
                final_score=[2, 1], statistics={key: [1, 2] for key, _ in COUNTERS}, bars=[[3, 4], [5, 6]], man_of_the_match=0)))
        driver = Mock(pending=False, watched_view=view, events=events, name_intent={})
        controller = SimpleNamespace(driver=driver, quick=quick, shown=lambda: events, kits=Kits((1, 2), (3, 4)),
                                     display=SimpleNamespace(kind='qualifying'))
        self.pitch = SimpleNamespace(controller=controller, window_=self.window, model=self.model, replay_auto=True, leaving=False)
        self.left = []
        stop = WatchedStop(self.pitch, phase, lambda *over: self.left.append(over))
        self.assertFalse(stop.update_review())
        driver.request_watched_view.assert_called_once_with()
        return stop, driver

    def test_at_half_time_enter_opens_a_menu_to_look_at_and_another_key_plays_on(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s15_match_menu import MenuScreen
        from goal2.ui.s20_board import BoardScreen
        stop, driver = self.stop('half')
        self.assertIsInstance(self.window.current(), BoardScreen)
        self.assertEqual(self.window.current().phase, 'half')
        self.assertIsNotNone(self.window.current().data['bars'])
        self.key(Qt.Key.Key_X)
        driver.play_second_half.assert_called_once_with()
        self.assertTrue(stop.update_review())
        self.assertIs(self.window.current(), self.home)

        stop, driver = self.stop('half')
        self.key(Qt.Key.Key_Return)
        menu = self.window.current()
        self.assertIsInstance(menu, MenuScreen)
        self.assertEqual((menu.phase, menu.menu_country), ('half', 32))            # side B is the home side
        self.assertEqual([len(rows) for _, rows in menu.lineups.values()], [11, 11])
        self.key(Qt.Key.Key_Up)
        self.key(Qt.Key.Key_Return)                                                # match stats: the same board, then back
        self.assertIsInstance(self.window.current(), BoardScreen)
        self.key(Qt.Key.Key_Return)
        self.assertIs(self.window.current(), menu)
        driver.play_second_half.assert_not_called()
        self.key(Qt.Key.Key_Escape)
        driver.play_second_half.assert_called_once_with()
        self.assertIs(self.window.current(), self.home)

    def test_at_full_time_the_question_follows_the_menu_and_comes_once_and_not_after_r(self):
        from PySide6.QtCore import Qt
        from goal2.ui.native_full_time import HangOn
        for quick in (False, True):
            for first in (Qt.Key.Key_Return, Qt.Key.Key_X):
                with self.subTest(quick=quick, menu=first == Qt.Key.Key_Return):
                    stop, driver = self.stop('full', quick)
                    self.assertFalse(self.window.current().save_summary)
                    self.key(first)
                    if first == Qt.Key.Key_Return:
                        menu = self.window.current()
                        self.assertEqual((menu.phase, menu.play.text_label.text()), ('full', 'exit'))
                        self.key(Qt.Key.Key_Return)
                    if not quick:
                        self.assertTrue(self.window.current().save_summary)
                        self.assertEqual(self.left, [])
                        self.key(Qt.Key.Key_N)
                    self.assertIsInstance(self.window.current(), HangOn)
                    self.assertEqual([over[0] for over in self.left], [self.pitch])
                    self.assertTrue(stop.update_review() and self.pitch.leaving)
                    self.window.pop()
                    self.assertIs(self.window.current(), self.home)

    def test_after_r_the_half_time_board_goes_on_with_any_key(self):
        from PySide6.QtCore import Qt
        for key in (Qt.Key.Key_Return, Qt.Key.Key_Escape, Qt.Key.Key_X):
            stop, driver = self.stop('half', quick=True)
            self.assertTrue(self.window.current().data['quick'])
            self.key(key)
            driver.play_second_half.assert_called_once_with()
            self.assertIs(self.window.current(), self.home)


if __name__ == '__main__':
    unittest.main()
