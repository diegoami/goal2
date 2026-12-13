"""[designed: owner, 2026-12-13, #1103; T336] S08 on a native 22-place career: fill, replace and promote an extra place.

The claims this protects [designed: owner, 2026-11-18, #777; docs/extended-squads.md]:
- a vacant place chosen first, then a pool player (through the original's own pool gate), fills it; a pool player picked
  first, then a vacant place, fills it too; the selected player leaves the pool list and shows on the squad pane;
- a pool player on a filled place replaces him; the replaced one is in the pool list again;
- a squad player exchanged with a selected extra is the original's own exchange (the extra enters the twenty) and the
  squad player takes the place; an unavailable player fills no place.
"""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from goal2.desktop import data_setup
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_prematch_preview_t170s import reference_raw

requires.require(modules=('PySide6',), **requires.HALFTIME)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.ui.native_squad import NativeSquadScreen
from goal2.ui.window import Window


class Extras(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.target.data.mkdir()
        shutil.copyfile(requires.CACHE / data_setup.DATA_NAME, self.target.data / data_setup.DATA_NAME)
        state = Image.from_bytes(reference_raw()).state(engine_tables.load())
        self.owner = NativeSaveOwner(SeasonCampaign.new_career(state))
        self.window = Window(self.target)
        self.window.show()
        self.addCleanup(self.close_window)
        self.window.open_career(self.owner)
        QTest.keyClick(self.window, Qt.Key.Key_Space)   # the squad
        self.app.processEvents()
        self.screen = self.window.current()
        self.assertIsInstance(self.screen, NativeSquadScreen)

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def settle(self):
        screen = self.screen
        for _ in range(3000):
            if screen.squad_job is None:
                return
            QTest.qWait(10)
        self.fail('the squad job did not finish')

    def available_pool(self, count=1):
        rows = self.screen.rows('pool')
        from goal2.game import eligibility
        state = self.screen.model.state
        return [row['id'] for row in rows if not eligibility.reasons(state.players[row['id']])][:count]

    def press(self, side, index):
        self.screen.side = side
        self.screen.cursor[side] = index
        self.screen.press_move()
        self.settle()

    def test_a_vacant_place_chosen_first_then_a_pool_player_fills_it(self):
        screen, campaign = self.screen, self.owner.campaign
        word, = self.available_pool()
        pool_index = [row['id'] for row in screen.rows('pool')].index(word)
        self.press('squad', 20)
        self.assertEqual(screen.side, 'pool', 'the place sends the choice to the pool')
        self.assertEqual(campaign.extra_squad, (None, None))
        self.press('pool', pool_index)
        self.assertEqual(campaign.extra_squad, (word, None))
        self.assertEqual((screen.side, screen.rows('squad')[20]['id']), ('squad', word))
        self.assertNotIn(word, [row['id'] for row in screen.rows('pool')], 'a selected player leaves the pool list')
        self.assertEqual(campaign.revision, 0, 'the overlay is not a season call')

    def test_a_pool_player_picked_first_then_a_vacant_place_fills_it(self):
        screen, campaign = self.screen, self.owner.campaign
        word, = self.available_pool()
        self.press('pool', [row['id'] for row in screen.rows('pool')].index(word))
        self.assertEqual(screen.picked, ('pool', word))
        self.press('squad', 21)
        self.assertEqual(campaign.extra_squad, (None, word))

    def test_a_pool_player_on_a_filled_place_replaces_him(self):
        screen, campaign = self.screen, self.owner.campaign
        first, second = self.available_pool(2)
        campaign.fill_extra(0, first)
        screen.reload_committed()
        self.press('pool', [row['id'] for row in screen.rows('pool')].index(second))
        self.press('squad', 20)
        self.assertEqual(campaign.extra_squad, (second, None))
        self.assertIn(first, [row['id'] for row in screen.rows('pool')], 'the replaced player is in the pool list again')

    def test_a_squad_player_exchanged_with_an_extra_takes_his_place_and_the_extra_joins_the_twenty(self):
        screen, campaign = self.screen, self.owner.campaign
        extra, = self.available_pool()
        campaign.fill_extra(0, extra)
        screen.reload_committed()
        outgoing = screen.rows('squad')[19]['id']
        self.press('squad', 20)        # the extra picked
        self.assertEqual(screen.picked, ('squad', extra))
        self.press('squad', 19)        # a twenty player
        state = campaign.state
        from goal2.game import native_extended
        core, pool = native_extended.words(state)
        self.assertIn(extra, core)
        self.assertNotIn(outgoing, core)
        self.assertEqual(campaign.extra_squad, (outgoing, None), 'the squad player took the place')
        self.assertEqual(campaign.revision, 1, 'the exchange is the original\'s own, one published management edit')

    def test_an_unavailable_player_fills_no_place(self):
        screen, campaign = self.screen, self.owner.campaign
        word, = self.available_pool()
        records = list(screen.model.state.players)
        hurt = bytearray(records[word])
        hurt[14] = 0                          # [derived: eligibility.reasons] energy 0: injured
        records[word] = bytes(hurt)
        screen.model.state.players = tuple(records)
        with self.assertRaisesRegex(ValueError, 'Injured'):
            screen.model.fill_extra(0, word)
        self.assertEqual(campaign.extra_squad, (None, None))

    def test_the_desk_s_match_day_passes_the_filled_places_to_the_engine(self):
        # [designed: T336] the wiring T335 first missed: the desk hands the match day the campaign beside a round
        # identity, and the filled places must reach the held match (`extra_players`)
        from unittest.mock import patch
        first, second = self.available_pool(2)
        self.owner.campaign.fill_extra(0, first)
        self.owner.campaign.fill_extra(1, second)
        self.screen.reload_committed()
        QTest.keyClick(self.window, Qt.Key.Key_Escape)   # Esc: back to the desk
        self.app.processEvents()
        desk = self.window.current()
        seen = {}

        def fake(owner, state, **kwargs):
            seen.update(kwargs)
            raise ValueError('stopped before the worker')
        with patch('goal2.ui.native_match_day.NativeSeasonOwner', fake):
            desk.play_next_game()
        self.assertEqual(seen.get('extra_players'), [first, second])

    def test_without_filled_places_the_match_day_passes_none(self):
        from unittest.mock import patch
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.app.processEvents()
        desk = self.window.current()
        seen = {}

        def fake(owner, state, **kwargs):
            seen.update(kwargs)
            raise ValueError('stopped before the worker')
        with patch('goal2.ui.native_match_day.NativeSeasonOwner', fake):
            desk.play_next_game()
        self.assertEqual(seen.get('extra_players'), [])


if __name__ == '__main__':
    unittest.main()
