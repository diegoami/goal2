"""[designed: T303] The Play-action presses through the worker pipe, the season owner and the day.

Fast cases patch the route or the worker; the slow case drives SeasonWorker dispatch in the real PyPy child on the
published E006 state with the same two declared in-memory changes as test_season_press_t170ci.actual_presses
(a retiree, finals fixtures), and checks each worker press against a direct in-process SeasonSession.press().
"""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from goal2.game.native_season import NativeSeasonOwner
from goal2.tests import requires
from goal2.tests.test_native_season_t170aa import FakeEngine, boundary, seed
from goal2.tests.test_season_session_t170b import state, step


class PressWorker(unittest.TestCase):
    """The worker's press action beside advance; advance keeps refusing a pause purely."""

    def setUp(self):
        from goal2.game.season_worker import SeasonWorker
        self.worker = SeasonWorker()
        self.number = 0

    def ask(self, action, **kwargs):
        self.number += 1
        return self.worker.dispatch(dict(op='season', request=self.number, action=action, **kwargs))

    def test_press_runs_play_action_and_advance_stays_strict(self):
        from goal2.game.season_worker import SeasonRequestError
        value = state()
        page = {'text': ['squad for the finals']}
        with patch('goal2.game.season.route.play_action', side_effect=[
                step('retirements', value), step('finals_news', value, (), (page,)),
                step('complete', value)]) as action, \
                patch('goal2.game.season.route.play_round', return_value=step('deferred-rollover', value)) as round_:
            self.ask('open', state=value)
            first = self.ask('press')
            self.assertEqual((first['observation']['call_number'], first['observation']['status']), (1, 'retirements'))
            self.assertEqual(first['observation']['news_pages'], ())
            self.assertIsNotNone(first['state'])
            second = self.ask('press')
            self.assertEqual((second['observation']['status'], len(second['observation']['news_pages'])),
                             ('finals_news', 1))
            with self.assertRaises(SeasonRequestError):
                self.ask('advance')
            self.assertEqual(round_.call_count, 0)
            held = self.ask('observe')
            self.assertEqual((held['observation']['status'], held['observation']['call_number']),
                             ('finals_news', 2))
            third = self.ask('press')
            self.assertEqual((third['observation']['status'], third['observation']['call_number']),
                             ('complete', 3))
            fourth = self.ask('advance')
            self.assertEqual((fourth['observation']['status'], fourth['observation']['call_number']),
                             ('deferred-rollover', 4))
            self.assertEqual(action.call_count, 3)
            self.assertEqual(round_.call_count, 1)

    def test_press_takes_no_fields(self):
        self.ask('open', state=state())
        self.assertRaises(ValueError, self.ask, 'press', extra=True)


class Presses(unittest.TestCase):
    """NativeSeasonOwner.press(): a pause is an ordinary boundary, never a completion."""

    def make(self):
        from goal2.game.watched_jobs import MatchEngine
        p, d = seed()
        owner = SimpleNamespace(state='untouched')
        keeper = object()
        with patch('goal2.game.engine_process.EngineProcess', FakeEngine):
            shared = MatchEngine.join(owner, keeper)
        native = NativeSeasonOwner(owner, p['state'])
        self.addCleanup(self.dispose, native)
        return native, shared.engine, p, d

    def dispose(self, native):
        import time
        native.close()
        end = time.monotonic() + 2
        while not native.disposed and time.monotonic() < end:
            time.sleep(.005)
        self.assertTrue(native.disposed)
        for bridge in list(native.shared.bridges):
            native.shared.leave(native.owner, bridge)

    def opened(self, n, e, p):
        e.callback('ready', dict(implementation='PyPy', version=[3, 11], pid=123))
        e.emit('open', **boundary(p['state']))
        self.assertEqual(n.poll(), 'boundary')

    def refuse(self, e, error):
        # emit() resets busy when it delivers; a queued refusal must too.
        e._number += 1
        e.busy = False
        e.callback('season_error', dict(request=e._number, error=error, lost=False))

    def test_a_pause_is_an_ordinary_boundary_and_the_next_press_starts_from_it(self):
        page = {'text': ['squad for the finals']}
        for status, pages in (('retirements', ()), ('finals_news', (page,)), ('next_manager', ())):
            n, e, p, _ = self.make()
            self.opened(n, e, p)
            n.press()
            self.assertEqual(e.calls[-1], ('press', {}))
            e.emit('press', **boundary(p['state'], 1, status, pages=pages))
            self.assertEqual(n.poll(), 'boundary')
            self.assertEqual(n.boundary_status, status)
            self.assertIsNone(n.fixture)
            packets = n.take_observations()
            self.assertEqual(packets[-1]['observation']['status'], status)
            self.assertEqual(tuple(packets[-1]['observation']['news_pages']), pages)
            with self.assertRaises(ValueError):
                n.completed_boundary(packets[-1])
            n.press()
            e.emit('press', **boundary(p['state'], 2, 'complete'))
            self.assertEqual(n.poll(), 'boundary')
            self.assertEqual(n.boundary_status, 'complete')

    def test_press_needs_a_resting_boundary_and_identity_is_checked(self):
        n, e, p, _ = self.make()
        self.opened(n, e, p)
        n.press()
        with self.assertRaises(ValueError):
            n.press()
        self.assertNotEqual(n.status, 'lost')
        self.refuse(e, 'controlled refusal')
        self.assertEqual(n.poll(), 'boundary')
        self.assertEqual(n.message, 'controlled refusal')
        n.press()
        e.emit('press', **boundary(p['state'], 5, 'retirements'))
        self.assertEqual(n.poll(), 'lost')
        self.assertIn('round identity', n.message)

    def test_owner_advance_still_requests_only_advance_and_refuses_purely(self):
        n, e, p, _ = self.make()
        self.opened(n, e, p)
        n.press()
        e.emit('press', **boundary(p['state'], 1, 'retirements'))
        self.assertEqual(n.poll(), 'boundary')
        n.advance()
        self.assertEqual(e.calls[-1], ('advance', {}))
        self.refuse(e, 'this boundary ended before its round; the Play action needs press')
        self.assertEqual(n.poll(), 'boundary')
        self.assertIn('needs press', n.message)
        n.press()
        e.emit('press', **boundary(p['state'], 2, 'finals_news'))
        self.assertEqual(n.poll(), 'boundary')
        self.assertEqual(n.boundary_status, 'finals_news')


@requires.need(modules=('PySide6',))
class Day(unittest.TestCase):
    """NativeMatchDay presses; a pause shows its pages once and never finishes the day."""

    def setUp(self):
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.tests.test_native_bulletin_t170au import news
        from goal2.ui import theme
        from goal2.ui.native_match_day import NativeMatchDay
        from goal2.ui.screen import Screen
        from goal2.ui.window import Window

        self.app = QApplication.instance() or QApplication([])
        theme.install(self.app)
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        from pathlib import Path
        self.window = Window(data_setup.paths(Path(folder.name)))
        self.window.push(Screen(self.window))
        self.window.show()
        self.addCleanup(self.close_window)
        self.news = news
        self.owner = Mock(managed_country=7)
        self.callback = Mock()
        with patch('goal2.ui.native_match_day.NativeSeasonOwner', return_value=self.owner), \
                patch('goal2.ui.native_match_day.SeasonPublication') as publication:
            self.publication = publication
            self.day = NativeMatchDay(self.window, SimpleNamespace(state=SimpleNamespace(managed_country=7)), {},
                                      on_boundary=self.callback, on_failure=Mock(), on_goal=Mock(),
                                      on_tournament=Mock(), on_stats=Mock(), show_bulletins=True)
        self.day.timer.stop()

    def close_window(self):
        self.window.leaving = True
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_opening_presses_instead_of_advancing(self):
        self.owner.poll.return_value = 'boundary'
        self.owner.boundary_status = 'ready'
        self.day.phase = 'opening'
        self.day.poll()
        self.owner.press.assert_called_once()
        self.owner.advance.assert_not_called()
        self.assertEqual(self.day.phase, 'advancing')

    def test_a_pause_shows_its_pages_once_presses_again_and_publishes_nothing(self):
        packet = {'observation': {'status': 'finals_news',
                                  'news_pages': (self.news('Squad for the finals'),)}}
        self.owner.take_observations.return_value = [packet]
        self.owner.poll.return_value = 'boundary'
        self.owner.boundary_status = 'finals_news'
        self.day.phase = 'advancing'
        self.day.poll()
        from goal2.ui.s05_bulletin import BulletinScreen
        self.assertIsInstance(self.window.current(), BulletinScreen)
        self.assertEqual(self.day.phase, 'pause_bulletin')
        self.owner.press.assert_not_called()
        self.callback.assert_not_called()
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.owner.press.assert_called_once()
        self.assertEqual(self.day.phase, 'advancing')
        self.publication.complete_native.assert_not_called()

    def test_a_pause_without_pages_presses_on_without_a_bulletin(self):
        packet = {'observation': {'status': 'retirements', 'news_pages': ()}}
        self.owner.take_observations.return_value = [packet]
        self.owner.poll.return_value = 'boundary'
        self.owner.boundary_status = 'retirements'
        self.day.phase = 'advancing'
        self.day.poll()
        self.owner.press.assert_called_once()
        self.assertEqual(self.day.phase, 'advancing')
        self.callback.assert_not_called()

    def test_a_completed_boundary_still_delivers_and_finishes(self):
        packet = {'observation': {'status': 'complete', 'news_pages': ()}}
        self.owner.take_observations.return_value = [packet]
        self.owner.poll.return_value = 'boundary'
        self.owner.boundary_status = 'complete'
        self.day.phase = 'advancing'
        self.day.poll()
        self.owner.press.assert_not_called()
        self.callback.assert_called_once_with(self.day, packet)
        self.assertEqual(self.day.phase, 'finished')


def worker_presses(raw):
    """Under the PyPy worker: SeasonWorker dispatch press, press, press on the published E006 state with the same
    declared changes as test_season_press_t170ci.actual_presses (a retiree, finals fixtures), each equal to a
    direct in-process SeasonSession.press(); advance refuses the pauses purely and leaves the worker session held."""
    import sys
    from dataclasses import asdict
    from goal2.engine.original_match.image import Image, GAME_PTR, FIXTURES_PTR
    from goal2.game import engine_tables
    from goal2.game.season import SeasonSession, canonical_hash
    from goal2.game.season_worker import SeasonRequestError, SeasonWorker
    tables = engine_tables.load()
    image = Image.from_savestate(raw)

    def far(off):
        return image.rd(off + 2) * 16 + image.rd(off)
    game = far(GAME_PTR)
    image.memory[game + 0x38:game + 0x3A] = (1).to_bytes(2, 'little')
    manager = image.memory[game + 1]
    country = image.memory[far(0xA91F) + (manager + 0x80) * 3]
    first = int.from_bytes(image.memory[far(0xA917) + 0xBF * country:][:2], 'little')
    player = far(0xA91B) + 0x14 * first
    image.memory[player + 1] = 60
    image.memory[player + 8:player + 10] = bytes(2)
    cursor = int.from_bytes(image.memory[game + 0x26:game + 0x28], 'little')
    for index in range(cursor, cursor + 40):
        image.memory[far(FIXTURES_PTR) + 8 * (index - 1) + 2] = 3
    value = image.state(tables)
    worker = SeasonWorker()
    number = 0

    def ask(action, **kwargs):
        nonlocal number
        number += 1
        return worker.dispatch(dict(op='season', request=number, action=action, **kwargs))

    ask('open', state=value)
    shadow = SeasonSession(value, tables)
    seen = []
    for expected in ('retirements', 'finals_news', 'match'):
        direct = shadow.press()
        reply = ask('press')
        obs = reply['observation']
        assert obs['status'] == direct.status == expected, (obs['status'], direct.status, expected)
        assert obs['call_number'] == direct.call_number
        assert obs['output_hash'] == canonical_hash(shadow.state)
        assert reply['state'] == shadow.state
        # the wire observation is asdict-shaped: compare each page/fixture the same way
        assert obs['news_pages'] == tuple(asdict(p) for p in direct.news_pages)
        assert obs['played_fixtures'] == tuple(asdict(p) for p in direct.played_fixtures)
        if expected != 'match':
            before = worker.session.observe()
            try:
                ask('advance')
            except SeasonRequestError:
                pass
            else:
                raise AssertionError('worker advance accepted a press pause')
            assert worker.session.observe() == before
        seen.append((obs['status'], obs['call_number'], len(obs['news_pages'])))
    assert 'unicorn' not in sys.modules
    return seen


@requires.need(slow=True)
class ActualPipePresses(unittest.TestCase):
    def test_worker_presses_equal_direct_presses_in_the_pypy_child(self):
        from pathlib import Path
        from goal2.engine.original_match.assets import REFERENCE, reference_image
        from goal2.tests import pypy_engine
        requires.require(files=(REFERENCE['asset'],))
        raw = reference_image(Path(__file__).resolve().parents[2] / '.cache')
        seen = pypy_engine.call(__name__ + ':worker_presses', raw)
        self.assertEqual([s[0] for s in seen], ['retirements', 'finals_news', 'match'])
        self.assertEqual([s[1] for s in seen], [1, 2, 3])
        self.assertGreater(seen[0][2], 0, 'the retirement news page is delivered')
        self.assertGreater(seen[1][2], 0, 'the finals-squad page is delivered')


if __name__ == '__main__':
    unittest.main()
