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
        self.key(Qt.Key.Key_R)                      # the quick result: the watched match is not the point of this test
        self.until(lambda: self.day.phase == 'watched_complete', limit=600)
        self.assertEqual(pitch.enter_hint_text(), 'Resume round')
        self.key(Qt.Key.Key_Return)
        self.until(lambda: self.day.phase == 'prematch', limit=300)
        self.assertIsNone(self.day.pitch)
        self.assertFalse(self.day.native.fixture.watched)
        self.assertEqual((self.day.native.fixture.side_a, self.day.native.fixture.side_b), (7, 5))
        self.assertIs(self.window.stack[1], self.day.opening)
        self.assertEqual(self.failures, [])


if __name__ == '__main__':
    unittest.main()
