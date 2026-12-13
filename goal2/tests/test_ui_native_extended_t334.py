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
        self.window.open_career(self.owner)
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


if __name__ == '__main__':
    unittest.main()
