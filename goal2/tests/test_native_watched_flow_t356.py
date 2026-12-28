"""[designed: T356, #570] The flow of a watched computer match through the worker, the owner and the pitch.

[confirmed: goal2-archaeology T146, the probe of #570] A fixture the player ticked is asked about once; answered Y, the route holds a Match
with `side is None` (no decision), then the managed match.
"""
import unittest

from goal2.game.native_fixture_watch import toggle_fixture_watch
from goal2.tests import requires
from goal2.tests.test_native_fixture_watch_t354 import second_round


def worker_probe(state, ticks, frames=True):
    """Under PyPy: the worker plays a press whose first stop is a watched match, as the owner would ask it."""
    import sys
    assert sys.implementation.name == 'pypy'
    from goal2.game.season_worker import SeasonWorker
    for number in ticks:
        state = toggle_fixture_watch(state, number)['state']
    worker = SeasonWorker()
    request = [0]

    def ask(**header):
        request[0] += 1
        return worker.dispatch(dict(op='season', request=request[0], **header))

    ask(action='open', state=state, watch=True)
    boundary = ask(action='press')
    assert boundary['observation']['status'] == 'match', boundary['observation']['status']
    from goal2.game.season_worker import SeasonRequestError
    try:
        ask(action='configure', captain=1)
        refused = False
    except SeasonRequestError:
        refused = True
    configured = ask(action='configure', frames=frames)
    try:
        ask(action='configure', frames=frames)
        twice = True
    except SeasonRequestError:
        twice = False
    played = dict(events=0, frames=0, decisions=0)
    while True:
        part = ask(action='next', count=32)
        played['events'] += len(part['events'])
        played['frames'] += len(part.get('frames', ()))
        played['decisions'] += part['decision'] is not None
        if part['exhausted']:
            break
    resumed = ask(action='resume')
    return dict(refused=refused, twice=twice, configured=configured, played=played, over=part['over'], next_status=resumed['observation']['status'],
                managed=worker.session.pending_match.side if worker.session.pending_match is not None else 'none')


class Pure(unittest.TestCase):
    """[designed: T356] The pending fixture of a boundary: the manager's own, or a watched computer match."""

    @staticmethod
    def with_sides(first, second):
        from goal2.engine.original_match.image import FIXTURE_SIZE, FIXTURES_PTR, Image
        from goal2.game import engine_tables
        from goal2.tests.test_native_season_t170aa import seed
        state = seed()[0]['state']
        image = Image.from_state(state, engine_tables.load())
        at = image.far(FIXTURES_PTR) + FIXTURE_SIZE * (image.fixture_index() - 1)
        image.memory[at + 4:at + 8] = first.to_bytes(2, 'little') + second.to_bytes(2, 'little')
        return image.state(engine_tables.load())

    def test_a_fixture_of_two_other_countries_is_a_watched_one_and_the_managers_own_is_not(self):
        from goal2.game.native_season import NativeFixture
        own = NativeFixture.from_boundary(self.with_sides(7, 8), 7)
        watched = NativeFixture.from_boundary(self.with_sides(6, 32), 7)
        self.assertEqual((own.watched, watched.watched), (False, True))
        self.assertEqual((watched.side_a, watched.side_b), (6, 32))

    def test_a_fixture_with_the_same_side_twice_or_a_country_out_of_range_is_still_refused(self):
        from goal2.game.native_season import NativeFixture
        for sides in ((6, 6), (6, 0), (129, 6)):
            with self.subTest(sides=sides), self.assertRaises(ValueError):
                NativeFixture.from_boundary(self.with_sides(*sides), 7)


@requires.need(slow=True)
class Worker(unittest.TestCase):
    def test_a_watched_computer_match_configures_with_frames_only_and_is_played_through(self):
        from goal2.tests.pypy_engine import call
        result = call('goal2.tests.test_native_watched_flow_t356:worker_probe', second_round(), [2])
        self.assertTrue(result['refused'])
        self.assertFalse(result['twice'])
        self.assertTrue(result['configured']['watched'])
        self.assertEqual(result['played']['decisions'], 0)
        self.assertGreater(result['played']['frames'], 100)
        self.assertEqual(result['next_status'], 'match')
        self.assertEqual(result['managed'], 0)


@requires.need(slow=True)
class Owner(unittest.TestCase):
    """The season owner over the real child: the watched match is its own hand-off, then the managed match follows."""

    def until(self, condition, step=None, limit=300):
        import time
        end = time.monotonic() + limit
        while time.monotonic() < end:
            if step:
                step()
            if condition():
                return
            time.sleep(.002)
        self.fail('the native owner did not settle')

    def test_a_ticked_fixture_is_a_watched_hand_off_then_the_managed_prematch(self):
        from types import SimpleNamespace
        from goal2.game.native_season import NativeSeasonOwner
        state = toggle_fixture_watch(second_round(), 2)['state']
        native = NativeSeasonOwner(SimpleNamespace(), state, frames=True, post_match_review=True, watch=True)

        def cleanup():
            native.close()
            self.until(lambda: native.disposed, limit=30)
        self.addCleanup(cleanup)
        self.until(lambda: native.status in ('boundary', 'lost'), native.poll)
        native.press()
        self.until(lambda: native.status in ('watching', 'lost'), native.poll)
        self.assertEqual(native.status, 'watching', native.message)
        self.assertTrue(native.fixture.watched)
        self.assertEqual((native.fixture.index, native.fixture.side_a, native.fixture.side_b), (2, 6, 32))
        connection = native.handoff()
        packet = connection.packet
        self.assertIsNone(packet['decision'])
        self.assertIn('frames', packet)
        while not packet['exhausted']:
            connection.send('next', count=32)
            kind, packet = native.replies.get(timeout=300)
            self.assertEqual(kind, 'season')
            self.assertIsNone(packet['decision'])
        connection.send('resume')
        kind, value = native.replies.get(timeout=300)
        self.assertEqual((kind, value['action']), ('season', 'resume'))
        self.assertEqual(native.adopt_resume(value, connection), 'configuring')
        self.until(lambda: native.status in ('prematch', 'lost'), native.poll)
        self.assertEqual(native.status, 'prematch', native.message)
        self.assertFalse(native.fixture.watched)
        self.assertEqual((native.fixture.index, native.fixture.side_a, native.fixture.side_b), (5, 7, 5))


@requires.need(slow=True, modules=('PySide6',), files=('GOAL.DAT',))
class Day(unittest.TestCase):
    """The window's match day: the ticked computer match opens its pitch at once, and the managed pre-match follows its resume."""

    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, dispose, until, key = (_Window.setUp, _Window.close_window, _Window.dispose, _Window.until,
                                                 _Window.key)
    del _Window

    def test_a_ticked_computer_match_is_watched_on_the_pitch_then_the_managed_prematch_opens(self):
        from PySide6.QtCore import Qt
        from goal2.ui.native_match_day import NativeMatchDay
        from goal2.ui.native_pitch import NativePitchScreen
        from goal2.ui.held_prematch import HeldPrematchFlow  # noqa: F401  (the managed match's own flow follows)
        state = toggle_fixture_watch(second_round(), 2)['state']
        self.day = NativeMatchDay(
            self.window, self.model, state, watch=True, watch_computer=True,
            on_boundary=lambda day, packet: self.fail('no boundary is published before the managed match'),
            on_failure=lambda _, message: self.failures.append(message),
            on_goal=lambda screen, _: screen.release_goal(),
            on_tournament=lambda _: self.fail('Unexpected tournament request'),
            on_stats=lambda *_: self.fail('Unexpected statistics request'))
        self.addCleanup(self.dispose)
        self.until(lambda: self.day.phase == 'watching')
        pitch = self.day.pitch
        self.assertIsInstance(pitch, NativePitchScreen)
        self.assertIs(self.window.current(), pitch)
        self.assertEqual((self.day.native.fixture.side_a, self.day.native.fixture.side_b), (6, 32))
        self.assertEqual(self.window.stack, [self.home, self.day.opening, pitch])
        self.assertIs(pitch.replay_auto, True)      # [T386, #1194] Ins is on in a new data folder: a goal asks its questions
        self.assertEqual([len(pitch.recorded_menu[side][1]) for side in ('0', '1')], [11, 11])
        self.key(Qt.Key.Key_R)                      # the quick result: the watched match is not the point of this test
        # [T401, #1222] the boards of the original come here too, then the menu's exit and the group's table; the pitch does not
        from goal2.ui.s15_match_menu import MenuScreen
        from goal2.ui.s20_board import BoardScreen
        shown, kind, watched = [], self.day.native.fixture.kind, self.day.native.fixture
        self.assertEqual(kind, 1)                   # a friendly; the managed match that follows is a qualifier

        def step():
            current = self.window.current()
            if not shown or shown[-1] is not current:
                shown.append(current)
            elif isinstance(current, BoardScreen) and current.phase == 'full' and self.day.native.fixture == watched:
                pass                                # [T428] read as a player reads it: the engine is at the managed match by then
            elif isinstance(current, (BoardScreen, MenuScreen)) or type(current).__name__ == 'NativeTournamentScreen':
                self.key(Qt.Key.Key_Return)
        self.until(lambda: self.day.phase == 'prematch', step=step, limit=600)
        self.assertIs(pitch.controller.driver.quick_taken, True)   # [T383] the engine took R, with no managed side
        boards = [(i, screen) for i, screen in enumerate(shown) if isinstance(screen, BoardScreen)]
        self.assertEqual([screen.phase for _, screen in boards], ['half', 'full'])
        self.assertTrue(all(screen.data['quick'] and not screen.save_summary for _, screen in boards))
        after = [type(screen).__name__ for screen in shown[boards[-1][0]:]]
        self.assertEqual(after[:2], ['BoardScreen', 'MenuScreen'])
        self.assertEqual('NativeTournamentScreen' in after, kind != 1, after)      # [#1221] the table after a competitive match only
        self.assertNotIn('NativePitchScreen', after)
        self.assertIsNone(self.day.pitch)
        self.assertFalse(self.day.native.fixture.watched)
        self.assertEqual((self.day.native.fixture.side_a, self.day.native.fixture.side_b), (7, 5))
        self.assertIs(self.window.stack[1], self.day.opening)
        self.assertEqual(self.failures, [])


    def test_the_results_before_a_watched_match_are_not_lost(self):
        """[T433, #1213] The season reports a round in parts, each since the last match it stopped for: with fixture 3 watched, the list before the
        own match has 2, 3 and 4."""
        from PySide6.QtCore import Qt
        from goal2.ui.native_match_day import NativeMatchDay
        self.day = NativeMatchDay(
            self.window, self.model, toggle_fixture_watch(second_round(), 3)['state'], watch=True, watch_computer=True, show_round_results=True,
            on_boundary=lambda day, packet: self.fail('no boundary is published before the managed match'),
            on_failure=lambda _, message: self.failures.append(message), on_goal=lambda screen, _: screen.release_goal(),
            on_tournament=lambda _: self.fail('Unexpected tournament request'), on_stats=lambda *_: self.fail('Unexpected statistics request'))
        self.addCleanup(self.dispose)
        self.until(lambda: self.day.phase == 'watching')
        self.key(Qt.Key.Key_R)
        self.until(lambda: self.day.phase == 'before_results', limit=600,
                   step=lambda: type(self.window.current()).__name__ in ('BoardScreen', 'MenuScreen') and self.key(Qt.Key.Key_Return))
        self.assertEqual([row['fixture_id'] for row in self.day.results.before['results']], [2, 3, 4])
        self.assertEqual(self.day.results.before['match']['fixture_id'], 5)
        self.assertEqual(self.failures, [])


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class Parts(unittest.TestCase):
    """[T433, #1213] What the day shows of a round that stopped for watched matches: every part, in its order."""

    def setUp(self):
        from types import SimpleNamespace
        from goal2.data.goaldat import load
        self.names = load((requires.CACHE / 'GOAL.DAT').read_bytes()).country_names
        state = second_round()

        def packet(status, *fixtures):
            rows = tuple(dict(fixture=n, first=a, second=b, kind=1, score=(1, 0), winner_flag=0) for n, a, b in fixtures)
            return dict(state=state, observation=dict(status=status, call_number=1, input_hash='x', played_fixtures=rows, news_pages=(f'page {len(rows)}',)))
        self.packet = packet
        self.pushed = []
        self.window = SimpleNamespace(push=lambda screen: self.pushed.append(screen) or screen)
        self.fixture = SimpleNamespace(index=5, side_a=7, side_b=5, kind=2)

    def day(self, entry=None):
        from types import SimpleNamespace
        from goal2.ui.native_match_day import NativeMatchDay
        day = SimpleNamespace(earlier=[self.packet('match', (2, 6, 32)), self.packet('match', (3, 4, 26), (4, 18, 5))], entry_observation=entry, results=None,
                              native=SimpleNamespace(fixture=self.fixture), round_number=1, window=self.window, competition=None, finish_before_results=None,
                              model=SimpleNamespace(goaldat=SimpleNamespace(country_names=self.names), state=SimpleNamespace(managed_country=7)))
        day.earlier_rows = lambda packet: NativeMatchDay.earlier_rows(day, packet)
        return day

    def test_the_results_before_the_own_match(self):
        from unittest.mock import patch
        from goal2.ui.native_match_day import NativeMatchDay
        day = self.day(self.packet('match', (1, 8, 9)))
        with patch('goal2.ui.s14_round.RoundScreen') as screen:
            NativeMatchDay.open_round_results(day)
        self.assertEqual([row['fixture_id'] for row in screen.call_args.args[1]['results']], [2, 3, 4, 1])

    def test_a_round_without_an_own_match(self):
        from unittest.mock import patch
        from goal2.ui.native_match_day import NativeMatchDay
        day = self.day()
        with patch('goal2.ui.s14_round.RoundScreen') as screen:
            self.assertTrue(NativeMatchDay.open_boundary_results(day, self.packet('complete')))
        self.assertEqual([row['fixture_id'] for row in screen.call_args.args[1]['results']], [2, 3, 4])

    def test_the_news_of_every_part(self):
        from unittest.mock import patch
        from goal2.ui.native_match_day import NativeMatchDay
        day = self.day(self.packet('match', (1, 8, 9)))
        day.show_bulletins = True
        with patch('goal2.game.bulletin_view.native_bulletins', return_value=['page']) as pages, patch('goal2.ui.s05_bulletin.BulletinScreen'):
            NativeMatchDay.show_boundary(day, self.packet('complete'))
        self.assertEqual([len(seen['played_fixtures']) for seen in pages.call_args.args], [1, 2, 1, 0])


class FakeJob:
    operation = 'fixture_watch'

    def __init__(self, reply):
        self.reply, self.cancelled, self.polls = reply, False, 0

    def poll(self):
        self.polls += 1
        return None if self.polls < 3 else ('fixture_watch', self.reply)

    def cancel(self):
        self.cancelled = True


class FakeModel:
    """The native career's three calls the fixture screen uses: the list, the start of a tick and the publication of its reply."""

    def __init__(self):
        self.marks = {2: False, 3: True}
        self.jobs, self.published = [], []

    def fixture_list(self, country=None):
        names = {7: 'Holland', 5: 'Belgium', 6: 'Austria', 32: 'Denmark', 8: 'Germany', 9: 'France'}
        sides = {1: (7, 5), 2: (6, 32), 3: (8, 9)}
        rows = [dict(fixture_id=n, own=n == 1, watch=True if n == 1 else self.marks[n], kind=2, kind_name='qualifying',
                     first_name=names[sides[n][0]], second_name=names[sides[n][1]]) for n in (1, 2, 3)]
        return dict(round=1, country=None, rows=rows)

    def start_fixture_watch(self, number):
        job = FakeJob(dict(fixture=number, watch=not self.marks[number]))
        self.jobs.append((number, job))
        return job

    def finish_fixture_watch(self, reply):
        self.published.append(reply)
        self.marks[reply['fixture']] = reply['watch']
        return reply['watch']


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class S11(unittest.TestCase):
    """[designed: T356, #570] Enter on a computer row of the fixture list is the original's tick."""

    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, until, key = _Window.setUp, _Window.close_window, _Window.until, _Window.key
    del _Window

    def screen(self, model=None):
        from goal2.ui.s11_fixtures import FixturesScreen
        self.failures = []
        return self.window.push(FixturesScreen(self.window, model or FakeModel()))

    def test_enter_ticks_and_unticks_another_countrys_match_and_the_list_is_read_again(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s11_fixtures import CHECK, OWN_WATCHED
        model = FakeModel()
        screen = self.screen(model)
        self.assertEqual([row[0] for row in screen.shown_rows()], [CHECK, '', CHECK])
        self.assertEqual([row[5] for row in screen.shown_rows()], ['your match', 'auto result', 'watch match'])
        self.key(Qt.Key.Key_Return)                                      # the own match: nothing is sent
        self.assertEqual((model.jobs, screen.note.text()), ([], OWN_WATCHED))
        self.key(Qt.Key.Key_Down)
        self.assertEqual(screen.enter_text.text(), 'Watch match')
        self.key(Qt.Key.Key_Return)
        self.assertEqual([number for number, _ in model.jobs], [2])
        self.key(Qt.Key.Key_Return)                                      # a second Enter while the job runs sends nothing
        self.assertEqual(len(model.jobs), 1)
        self.until(lambda: screen.job is None, check_failures=False)
        self.assertEqual(model.published, [dict(fixture=2, watch=True)])
        self.assertEqual([row[0] for row in screen.shown_rows()], [CHECK, CHECK, CHECK])
        self.assertEqual((screen.index, screen.note.text()), (1, 'You will watch this match.'))
        self.assertEqual(screen.enter_text.text(), 'Auto result')
        self.key(Qt.Key.Key_Return)                                      # untick
        self.until(lambda: screen.job is None, check_failures=False)
        self.assertEqual([row[0] for row in screen.shown_rows()], [CHECK, '', CHECK])
        self.assertEqual(screen.note.text(), 'This match gets an automatic result.')

    def test_escape_cancels_a_tick_in_flight_and_a_model_without_the_call_keeps_the_later_answer(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s11_fixtures import LATER_WATCH
        model = FakeModel()
        screen = self.screen(model)
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        job = model.jobs[0][1]
        self.key(Qt.Key.Key_Escape)
        self.assertTrue(job.cancelled)
        self.assertEqual(model.published, [])
        legacy = FakeModel()
        legacy.start_fixture_watch = None            # not callable: the legacy model has no tick
        screen = self.screen(legacy)
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(screen.note.text(), LATER_WATCH)


if __name__ == '__main__':
    unittest.main()
