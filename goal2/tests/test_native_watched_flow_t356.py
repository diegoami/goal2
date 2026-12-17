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
    configured = ask(action='configure', frames=frames)
    played = dict(events=0, frames=0, decisions=0)
    while True:
        part = ask(action='next', count=32)
        played['events'] += len(part['events'])
        played['frames'] += len(part.get('frames', ()))
        played['decisions'] += part['decision'] is not None
        if part['exhausted']:
            break
    resumed = ask(action='resume')
    return dict(configured=configured, played=played, over=part['over'], next_status=resumed['observation']['status'],
                managed=worker.session.pending_match.side if worker.session.pending_match is not None else 'none')


@requires.need(slow=True)
class Worker(unittest.TestCase):
    def test_a_watched_computer_match_configures_with_frames_only_and_is_played_through(self):
        from goal2.tests.pypy_engine import call
        result = call('goal2.tests.test_native_watched_flow_t356:worker_probe', second_round(), [2])
        print(result)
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


if __name__ == '__main__':
    unittest.main()
