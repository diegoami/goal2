"""[designed: T170aw] Results and acknowledgement at round boundaries; the day presses since T303."""

from dataclasses import asdict
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest

from goal2.game.season_publication import PublishedCall, SeasonCampaign
from goal2.tests import pypy_engine, requires
from goal2.tests.season_oracle import component_of
from goal2.tests.test_native_round_view_t170av import result
from goal2.tests.test_season_oracle_t170d import ARTIFACTS, CASES, GOAL_DAT, checkpoint


def press(state, count=1):
    """[designed: T303] The day presses, so the expected boundary comes from SeasonSession.press(): the entry
    state and the one-press boundary. A pause here would change the day's flow (S05 pages, another press), so it
    fails loudly instead of being compared against a completed round."""
    from goal2.game.season import SeasonSession

    session = SeasonSession(state)
    for _ in range(count - 1):
        while True:
            step = session.press()
            if step.status == 'complete':
                break
            assert step.status in SeasonSession.PRESS_PAUSES, step.status
        assert session.pending_match is None
    entry = session.state
    session = SeasonSession(entry)
    observed = session.press()
    assert session.pending_match is None
    assert observed.status not in SeasonSession.PRESS_PAUSES + ('match',), observed.status
    return entry, session.state, asdict(observed)


class Projection(unittest.TestCase):
    def test_boundary_rows_preserve_order_score_and_empty_delta(self):
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.game.native_round_view import completed_round_results
        from goal2.tests.test_prematch_preview_t170s import reference_raw

        state = Image.from_bytes(reference_raw()).state(engine_tables.load())
        rows = (result(10, 7, 19, (1, 2)), result(11, 22, 25, (254, 0)),
                result(12, 20, 30, (4, 3)))
        names = tuple(f'Country {i}' for i in range(129))
        for status in ('complete', 'deferred-rollover'):
            with self.subTest(status=status):
                packet = dict(state=state, observation=dict(status=status, played_fixtures=rows))
                view = completed_round_results(packet, names, 9)
                self.assertEqual(view['round'], 9)
                self.assertIsNone(view['match'])
                self.assertEqual([(row['fixture_id'], row['home'], row['away'], row['score'])
                                  for row in view['results']],
                                 [(10, 19, 7, (2, 1)), (12, 30, 20, (3, 4))])
        packet['observation']['played_fixtures'] = rows[1:2]
        self.assertEqual(completed_round_results(packet, names, None)['results'], [])
        packet['observation']['status'] = 'match'
        with self.assertRaises(ValueError):
            completed_round_results(packet, names, None)


@requires.need(modules=('PySide6', 'unicorn'), files=('GOAL.DAT', ARTIFACTS[0]['name'], ARTIFACTS[2]['name']))
class Window(unittest.TestCase):
    def open(self, state, *, number=None, bulletins=True, campaign=None):
        from PySide6.QtWidgets import QApplication
        from goal2.data.goaldat import load
        from goal2.desktop.data_setup import paths
        from goal2.desktop.model import DesktopModel
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.ui import theme
        from goal2.ui.native_match_day import NativeMatchDay
        from goal2.ui.screen import Screen
        from goal2.ui.window import Window as GameWindow

        self.app = QApplication.instance() or QApplication([])
        theme.install(self.app)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.window = GameWindow(paths(root / 'data'))
        self.window.push(Screen(self.window))
        self.window.show()
        self.addCleanup(self.close_window)
        image = Image.from_state(state, engine_tables.load())
        data = load(GOAL_DAT.read_bytes())
        model = DesktopModel(data, b'', root / 'unused')
        country, = image.managed_countries()
        model.state = SimpleNamespace(managed_country=country, player_renames={}, manager_name="")
        self.boundaries, self.failures = [], []
        self.day = NativeMatchDay(
            self.window, model, state, show_round_results=True, show_bulletins=bulletins, round_number=number,
            campaign=campaign,
            on_boundary=lambda _, value: self.boundaries.append(value),
            on_failure=lambda _, message: self.failures.append(message),
            on_goal=self.unexpected, on_tournament=self.unexpected, on_stats=self.unexpected,
        )

    def unexpected(self, *_):
        self.fail('Advance without a managed fixture opened a match action')

    def close_window(self):
        self.window.leaving = True
        self.window.close()
        self.day.close()
        self.until(lambda: self.day.native.disposed, limit=15, check_failures=False)
        self.window.deleteLater()
        self.app.processEvents()

    def until(self, predicate, *, limit=120, check_failures=True):
        from PySide6.QtTest import QTest

        end = time.monotonic() + limit
        while not predicate():
            if check_failures:
                self.assertEqual(self.failures, [])
            self.assertLess(time.monotonic(), end, getattr(self.day, 'phase', ''))
            QTest.qWait(2)

    def key(self, key):
        from PySide6.QtTest import QTest

        QTest.keyClick(self.window, key)

    def assert_boundary(self, state, observed):
        self.assertEqual(len(self.boundaries), 1)
        # [designed: T303] the day presses the Play action, so the reply is a press boundary
        self.assertEqual(self.boundaries[0]['action'], 'press')
        self.assertEqual(self.boundaries[0]['state'], state)
        self.assertEqual(self.boundaries[0]['observation'], observed)
        self.assertIsNone(self.day.prematch)
        self.assertIsNone(self.day.pitch)

    def assert_published(self, campaign, state, observed):
        self.assert_boundary(state, observed)
        self.assertEqual(campaign.state, state)
        self.assertEqual(campaign.revision, 1)
        self.assertEqual(campaign.published, (PublishedCall(
            observed['call_number'], observed['status'], observed['input_hash'], observed['output_hash']),))

    @staticmethod
    @cache
    def case(index, count):
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables

        raw = component_of(checkpoint(CASES[index]), GOAL_DAT)
        state = Image.from_bytes(raw).state(engine_tables.load())
        return pypy_engine.call(__name__ + ':press', state, count)

    def test_actual_unmanaged_round_shows_only_verified_rows_then_bulletin(self):
        from PySide6.QtCore import Qt
        from goal2.core.views import Memory
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.game.bulletin_view import native_bulletins
        from goal2.ui.s05_bulletin import BulletinScreen
        from goal2.ui.s14_round import RoundScreen
        from goal2.ui.s22_help import HelpScreen

        entry, state, observation = self.case(0, 1)
        self.assertEqual(observation['status'], 'complete')
        self.assertTrue(observation['played_fixtures'])
        self.assertTrue(observation['news_pages'])
        campaign = SeasonCampaign(entry)
        self.open(entry, number=13, campaign=campaign)
        self.key(Qt.Key.Key_F1)
        self.assertIsInstance(self.window.current(), HelpScreen)
        self.until(lambda: self.day.native.status == 'boundary')
        self.assertEqual(self.day.phase, 'advancing')
        self.assertFalse(self.boundaries)
        self.key(Qt.Key.Key_Escape)
        self.until(lambda: self.day.phase in ('after_results', 'bulletin', 'finished'))
        results = self.window.current()
        self.assertIsInstance(results, RoundScreen)
        results.timer.stop()
        self.assertEqual(results.title, 'round 13 · results')
        self.assertIsNone(results.mine)
        self.assertEqual(results.visible(), [])
        self.assertEqual((campaign.state, campaign.revision), (entry, 0))
        self.key(Qt.Key.Key_Space)
        results.arrive()
        self.assertEqual(results.visible(), [])
        self.key(Qt.Key.Key_Right)
        self.assertIn('speed 4/', results.state_label.text())
        self.key(Qt.Key.Key_Space)
        results.arrive()
        first = next(row for row in observation['played_fixtures'] if row['kind'] and row['score'][0] < 254)
        memory = Memory(Image.from_state(state, engine_tables.load()))
        names = self.day.model.goaldat.country_names
        away, home = first['score']
        self.assertEqual(results.visible(), [(names[first['second']], f'{home} - {away}',
                                              names[first['first']], memory.kind_name(first['kind']))])
        self.assertEqual(results.enter_action[0], 'Continue round')
        self.key(Qt.Key.Key_Return)
        bulletin = self.window.current()
        self.assertIsInstance(bulletin, BulletinScreen)
        self.assertEqual(bulletin.pages, native_bulletins(observation))
        self.assertFalse(self.boundaries)
        for _ in bulletin.pages:
            self.assertEqual(campaign.revision, 0)
            self.key(Qt.Key.Key_Return)
        self.assert_published(campaign, state, observation)
        self.day.poll()
        self.assertEqual(len(self.boundaries), 1)

    def test_actual_deferred_rollover_displays_the_fixtures_played_before_it(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s05_bulletin import BulletinScreen
        from goal2.ui.s14_round import RoundScreen

        entry, state, observation = self.case(2, 2)
        self.assertEqual(observation['status'], 'deferred-rollover')
        self.assertTrue(observation['played_fixtures'])
        campaign = SeasonCampaign(entry)
        self.open(entry, campaign=campaign)
        self.until(lambda: self.day.phase in ('after_results', 'bulletin', 'finished'))
        results = self.window.current()
        self.assertIsInstance(results, RoundScreen)
        self.assertEqual(results.title, 'round results')
        self.assertIsNone(results.mine)
        self.assertEqual(len(results.arriving) + len(results.shown_rows), len(observation['played_fixtures']))
        self.assertFalse(self.boundaries)
        self.assertEqual(campaign.revision, 0)
        self.key(Qt.Key.Key_Return)
        bulletin = self.window.current()
        if isinstance(bulletin, BulletinScreen):
            for _ in bulletin.pages:
                self.key(Qt.Key.Key_Return)
        self.assert_published(campaign, state, observation)
        self.assertEqual(self.day.native.status, 'terminal')

    def test_actual_empty_rollover_guard_has_no_result_board(self):
        from PySide6.QtCore import Qt

        _, terminal, _ = self.case(2, 2)
        entry, state, observation = pypy_engine.call(__name__ + ':press', terminal)
        self.assertEqual(observation['status'], 'deferred-rollover')
        self.assertFalse(observation['played_fixtures'])
        self.assertFalse(observation['news_pages'])
        self.assertEqual(state, entry)
        campaign = SeasonCampaign(entry)
        self.open(entry, bulletins=False, campaign=campaign)
        self.key(Qt.Key.Key_F1)
        self.until(lambda: self.day.native.status == 'terminal')
        self.assertFalse(self.boundaries)
        self.assertEqual(campaign.revision, 0)
        self.key(Qt.Key.Key_Escape)
        self.until(lambda: self.day.phase == 'finished')
        self.assertIs(self.window.current(), self.day.opening)
        self.assert_published(campaign, state, observation)

    def test_closing_during_validation_cancels_the_native_publication(self):
        _, entry, _ = self.case(2, 2)
        validated = []

        def close(candidate):
            validated.append(candidate.record)
            self.window.leaving = True
            self.window.close()

        campaign = SeasonCampaign(entry, view=close)
        self.open(entry, bulletins=False, campaign=campaign)
        self.until(lambda: self.day.native.disposed)
        self.assertEqual(self.day.phase, 'closed')
        self.assertEqual(len(validated), 1)
        self.assertEqual(validated[0].status, 'deferred-rollover')
        self.assertEqual((campaign.state, campaign.revision, campaign.published), (entry, 0, ()))
        self.assertFalse(self.boundaries)

    def test_campaign_revision_is_pinned_even_when_a_rival_keeps_the_same_state(self):
        from PySide6.QtCore import Qt
        from goal2.game.season import SeasonSession
        from goal2.game.season_publication import SeasonPublication

        _, entry, _ = self.case(2, 2)
        campaign = SeasonCampaign(entry)
        self.open(entry, bulletins=False, campaign=campaign)
        self.key(Qt.Key.Key_F1)
        self.until(lambda: self.day.native.status == 'terminal')
        # The terminal guard can complete in-process without entering the backend.
        rival = SeasonSession(entry)
        observed = rival.advance()
        self.assertEqual(observed.input_hash, observed.output_hash)
        publication = SeasonPublication(campaign)
        record = publication.complete(publication.begin(observed).token, rival)
        self.key(Qt.Key.Key_Escape)
        self.until(lambda: self.day.phase == 'failed')
        self.assertEqual(self.failures, ['The campaign changed while the native round was open.'])
        self.assertFalse(self.boundaries)
        self.assertEqual((campaign.state, campaign.revision, campaign.published), (entry, 1, (record,)))

    def test_close_under_help_at_actual_unmanaged_results_releases_owner(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s14_round import RoundScreen
        from goal2.ui.s22_help import HelpScreen

        entry, _, _ = self.case(0, 1)
        campaign = SeasonCampaign(entry)
        self.open(entry, campaign=campaign)
        self.until(lambda: self.day.phase in ('after_results', 'bulletin', 'finished'))
        results = self.window.current()
        self.assertIsInstance(results, RoundScreen)
        self.key(Qt.Key.Key_F1)
        self.assertIsInstance(self.window.current(), HelpScreen)
        self.window.leaving = True
        self.window.close()
        self.until(lambda: self.day.native.disposed, limit=15)
        self.assertFalse(results.timer.isActive())
        self.assertFalse(self.boundaries)
        self.assertEqual((campaign.state, campaign.revision, campaign.published), (entry, 0, ()))
