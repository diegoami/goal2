"""[designed: owner, 2026-12-13, #1103; T334] S08 on a native career: Squad (22), two vacant places, the size control.

A new native career starts at 22 with both extra places empty [designed: owner, 2026-12-04; T316]; S08's size control
gives the twenty back and takes the twenty-two again; a save keeps the capacity, and a resize is a change to save.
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
from goal2.tests.test_season_oracle_t170d import GOAL_DAT

requires.require(modules=('PySide6',), **requires.HALFTIME)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.ui import saves
from goal2.ui.native_squad import NativeSquadScreen
from goal2.ui.window import Window


class Squad22(unittest.TestCase):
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
        self.desk = self.window.open_career(self.owner)
        QTest.keyClick(self.window, Qt.Key.Key_Space)
        self.app.processEvents()
        self.screen = self.window.current()

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def test_a_new_career_shows_twenty_two_places_and_two_are_vacant(self):
        screen = self.screen
        self.assertIsInstance(screen, NativeSquadScreen)
        self.assertEqual(self.desk.select_squad_option.text_label.text(), 'select squad (22, 2 free)')
        self.assertEqual(screen.squad_button.text.text(), 'Squad (22)')
        rows = screen.rows('squad')
        self.assertEqual(len(rows), 22)
        self.assertEqual([row.get('extra_slot') for row in rows[20:]], [0, 1])
        self.assertTrue(all(row['id'] is None for row in rows[20:]))
        self.assertFalse(screen.size_button.isHidden(), 'the size control is offered')

    def test_the_size_control_gives_the_twenty_back_and_takes_the_twenty_two_again(self):
        screen, owner = self.screen, self.owner
        owner.saved, owner.saved_capacity = owner.campaign.revision, owner.campaign.squad_capacity
        self.assertFalse(owner.unsaved)
        screen.resize_selection(20)
        self.assertEqual((screen.squad_button.text.text(), len(screen.rows('squad'))), ('Squad (20)', 20))
        self.assertEqual(owner.campaign.squad_capacity, 20)
        self.assertTrue(owner.unsaved, 'a resize is a change to save')
        self.window.pop()
        self.assertEqual(self.desk.select_squad_option.text_label.text(), 'select squad (20, 0 free)')
        screen = self.desk.select_squad()
        screen.resize_selection(22)
        self.assertEqual((screen.squad_button.text.text(), len(screen.rows('squad'))), ('Squad (22)', 22))
        self.assertFalse(owner.unsaved)

    def test_a_save_keeps_the_capacity_and_a_reload_opens_with_it(self):
        self.screen.resize_selection(20)
        saves.write(self.owner, self.target.saves, 'Twenty')
        self.assertFalse(self.owner.unsaved)
        self.screen.resize_selection(22)
        self.assertTrue(self.owner.unsaved)
        saves.write(self.owner, self.target.saves, 'Twenty two')
        entries = {e.name: e.model.campaign.squad_capacity for e in saves.entries(self.target.saves, GOAL_DAT, native=True)}
        self.assertEqual(entries, {'Twenty': 20, 'Twenty two': 22})
        loaded = saves.load(next(e.path for e in saves.entries(self.target.saves, GOAL_DAT, native=True)
                                 if e.name == 'Twenty two'), GOAL_DAT, native=True)
        self.assertFalse(loaded.unsaved)

    def available_pool(self, count):
        from goal2.game import eligibility
        state = self.screen.model.state
        return [row['id'] for row in self.screen.rows('pool')
                if not eligibility.reasons(state.players[row['id']])][:count]

    def test_filling_or_emptying_an_extra_place_is_a_change_to_save(self):
        # [designed: T343, #1118; milestone review #1117] `unsaved` read only the revision and the capacity, so a selection
        # (an overlay beside the state, T335) closed the window, started a new career or quit without asking.
        owner, campaign = self.owner, self.owner.campaign
        first, second = self.available_pool(2)
        saves.write(owner, self.target.saves, 'Before')
        self.assertFalse(owner.unsaved)
        campaign.fill_extra(0, first)
        self.assertEqual(campaign.revision, 0, 'an extra place is not a season call: only the overlay changed')
        self.assertTrue(owner.unsaved, 'a filled place is a change to save')
        saves.write(owner, self.target.saves, 'Filled')
        self.assertFalse(owner.unsaved)
        campaign.fill_extra(0, None)
        self.assertTrue(owner.unsaved, 'an emptied place is a change to save')
        campaign.fill_extra(0, second)
        self.assertTrue(owner.unsaved, 'another player in the place is a change to save')
        saves.write(owner, self.target.saves, 'Second')
        self.assertFalse(owner.unsaved)

    def test_the_assistant_s_extra_places_are_a_change_to_save(self):
        owner, campaign = self.owner, self.owner.campaign
        first, second = self.available_pool(2)
        saves.write(owner, self.target.saves, 'Before')
        campaign.set_extra_squad((first, second))
        self.assertTrue(owner.unsaved)

    def test_a_career_saved_with_its_extra_places_reloads_saved_and_keeps_them(self):
        owner, campaign = self.owner, self.owner.campaign
        first, = self.available_pool(1)
        campaign.fill_extra(1, first)
        saves.write(owner, self.target.saves, 'With extra')
        loaded = saves.load(next(e.path for e in saves.entries(self.target.saves, GOAL_DAT, native=True)
                                 if e.name == 'With extra'), GOAL_DAT, native=True)
        self.assertEqual(loaded.campaign.extra_squad, (None, first))
        self.assertFalse(loaded.unsaved, 'a freshly loaded career has nothing to save')
        loaded.campaign.fill_extra(1, None)
        self.assertTrue(loaded.unsaved, 'emptying the place on a loaded career is a change to save')


if __name__ == '__main__':
    unittest.main()
