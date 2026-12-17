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


if __name__ == '__main__':
    unittest.main()
