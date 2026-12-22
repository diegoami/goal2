"""[designed: T383, #1177] R on a watched match of two other countries gives the engine the original's quick result.

[confirmed: goal2-archaeology T148 (#756), static/goal-exe/named/seg_0791_08.c] the original's key poll 0791:9372 passes R to
0791:92FC, and neither looks at a managed side; the vendored `Match.quick()` queues that key. Before T383 R on such a match only
stopped the pacing (T378's known limit): the watched engine played the rest.
"""
import unittest
from unittest.mock import Mock, patch

from goal2.game.native_driver import NativeMatchDriver
from goal2.game.native_fixture_watch import toggle_fixture_watch
from goal2.tests import requires
from goal2.tests.test_native_driver_t170ac import Owner
from goal2.tests.test_native_fixture_watch_t354 import second_round


class Pipe(unittest.TestCase):
    def check_worker(self, prepare):
        from goal2.engine.original_match.match import MatchError
        from goal2.game.season_worker import SeasonRequestError
        from goal2.tests.test_season_pitch_t170ab import Worker
        worker, match, ask = Worker().make()
        prepare(match)
        match.quick = Mock()
        with self.assertRaises(SeasonRequestError):
            ask('quick')                                   # not configured yet
        ask('configure', frames=True)
        before = (worker.frame_sequence, worker.event_count, worker.decision)
        self.assertIs(ask('quick')['quick'], True)
        match.quick.assert_called_once_with()
        match.quick = Mock(side_effect=MatchError('the match is over'))
        refused = ask('quick')
        self.assertEqual((refused['quick'], refused['reason']), (False, 'the match is over'))
        self.assertEqual((worker.frame_sequence, worker.event_count, worker.decision), before)
        return worker

    def test_the_worker_passes_r_to_a_managed_match_without_consuming_the_stream(self):
        self.assertIsNotNone(self.check_worker(lambda match: None).seam)

    def test_the_worker_passes_r_to_a_watched_computer_match_which_has_no_seam(self):
        def watched(match):
            match.side, match.configure_route_entry = None, Mock()
        self.assertIsNone(self.check_worker(watched).seam)

    def test_the_acknowledgement_is_typed(self):
        from goal2.game.engine_server import ProtocolError
        from goal2.tests.test_season_pitch_t170ab import Packets, batch

        def decode(**value):
            parent = Packets().parent()
            parent._decode(parent._life, dict(kind='season', value=batch()), b'')
            with patch.object(parent, '_send'):
                parent.season_request('quick')
            return parent._decode(parent._life, dict(kind='season', value=dict(request=3, action='quick', **value)), b'')
        self.assertIs(decode(quick=True)[1]['quick'], True)
        self.assertEqual(decode(quick=False, reason='over')[1]['reason'], 'over')
        for bad in ({}, {'quick': 1}, {'quick': False}, {'quick': True, 'reason': 'x'}, {'quick': False, 'reason': 3}):
            with self.subTest(bad=bad), self.assertRaises(ProtocolError):
                decode(**bad)


class Driver(unittest.TestCase):
    def test_r_goes_out_once_after_the_batch_in_flight_and_the_stream_goes_on(self):
        owner = Owner()
        driver = NativeMatchDriver(owner)
        driver.tick(0)
        driver.quick_result()
        self.assertTrue(driver.request_quick())
        self.assertFalse(driver.request_quick())
        self.assertEqual([action for action, _ in owner.sent], ['next'])
        owner.batch(total=3); driver.tick(0)
        self.assertEqual(owner.sent[-1], ('quick', {}))
        owner.reply('quick', quick=True); driver.tick(0)
        self.assertIs(driver.quick_taken, True)
        self.assertEqual(owner.sent[-1], ('next', {'count': 32}))
        self.assertFalse(driver.request_quick())
        self.assertIsNone(driver.error)

    def test_a_refused_r_is_said_and_the_match_plays_on(self):
        owner = Owner()
        driver = NativeMatchDriver(owner)
        driver.request_quick(); driver.tick(0)
        owner.reply('quick', quick=False, reason='shoot-out'); driver.tick(0)
        self.assertEqual((driver.quick_taken, driver.message, driver.error), (False, 'shoot-out', None))
        self.assertEqual(owner.sent[-1][0], 'next')


try:
    requires.require(modules=('PySide6',))
except unittest.SkipTest:
    pass
else:
    from goal2.tests import test_native_computer_pitch_t376 as _t376

    class Pitch(unittest.TestCase):
        managed = None
        _base = _t376.ComputerMatch
        setUpClass, setUp, dispose, tick = classmethod(_base.setUpClass.__func__), _base.setUp, _base.dispose, _base.tick
        del _base

        def test_r_on_a_computer_match_reaches_the_engine_and_asks_no_pause(self):
            from PySide6.QtCore import Qt
            from PySide6.QtTest import QTest
            self.tick()
            QTest.keyClick(self.win, Qt.Key.Key_R)
            self.assertTrue(self.screen.controller.quick)
            self.owner.batch(total=3); self.tick()
            self.assertEqual(self.owner.sent[-1], ('quick', {}))
            self.owner.reply('quick', quick=True); self.tick()
            self.assertNotIn('pause', [action for action, _ in self.owner.sent])
            self.assertEqual(self.failures, [])


def quick_probe(state, press):
    """Under PyPy: a watched computer match through the worker, R pressed after its first samples or not at all."""
    from goal2.game.season_worker import SeasonWorker
    worker, request = SeasonWorker(), [0]

    def ask(**header):
        request[0] += 1
        return worker.dispatch(dict(op='season', request=request[0], **header))
    ask(action='open', state=toggle_fixture_watch(state, 2)['state'], watch=True)
    ask(action='press')
    ask(action='configure', frames=True)
    match = worker.session.pending_match
    frames, taken, exhausted = 0, None, False
    while not exhausted:
        part = ask(action='next', count=32)
        frames += len(part['frames'])
        exhausted = part['exhausted']
        if press and taken is None:
            taken = ask(action='quick')['quick']
    flag = match.m.rd(0x9A3E, 1)            # [confirmed: 0791:92FC] the original's quick-result flag
    return dict(side=match.side, frames=frames, taken=taken, flag=flag,
                next_status=ask(action='resume')['observation']['status'])


@requires.need(slow=True)
class RealEngine(unittest.TestCase):
    def test_r_switches_a_real_computer_match_to_the_quick_engine(self):
        from goal2.tests.pypy_engine import call
        quick = call('goal2.tests.test_native_quick_key_t383:quick_probe', second_round(), True)
        watched = call('goal2.tests.test_native_quick_key_t383:quick_probe', second_round(), False)
        self.assertEqual((quick['side'], quick['taken'], quick['flag'], watched['flag']), (None, True, 1, 0))
        self.assertLess(quick['frames'] * 4, watched['frames'])
        self.assertEqual((quick['next_status'], watched['next_status']), ('match', 'match'))


if __name__ == '__main__':
    unittest.main()
