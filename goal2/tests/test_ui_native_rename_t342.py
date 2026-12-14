"""[designed: owner, 2026-12-14, #1103; T342] F2 on the native squad screen (S08): a squad or pool player's new name.

The claims this protects [confirmed: docs/play-guide.md C30, C30b; goal2-archaeology 1771:4859; designed: T341]:
- F2 opens the card's name line with his name, initial and surname, all selected so the first key replaces it; Enter runs the
  original's own F2 in the engine worker and the campaign installs only that name (the revision moves by one, the career is
  unsaved, the edit is in the history as `player-name`); the card, the squad and pool lists show the new name;
- Esc closes the line and changes nothing; a name already his and text the editor cannot take change nothing and say why;
- a pool player is renamed as a squad player is; F2 is on the key bar; nothing is accepted while another edit is pending.
"""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from goal2.core.views import Memory
from goal2.desktop import data_setup
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import PublishedManagementEdit, SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_prematch_preview_t170s import reference_raw

requires.require(modules=('PySide6',), **requires.HALFTIME)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.ui.native_squad import NativeSquadScreen
from goal2.ui.squad_card import full_name
from goal2.ui.window import Window


class Rename(unittest.TestCase):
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
        for _ in range(3000):
            if self.screen.squad_job is None:
                return
            QTest.qWait(10)
        self.fail('the squad job did not finish')

    def name_of(self, word):
        image = Image.from_state(self.owner.campaign.state, engine_tables.load())
        return Memory(image).raw_player_name(word)

    def rename(self, word, text, side='squad'):
        """F2 on `word`, `text` typed over his name, Enter."""
        screen = self.screen
        screen.side = side
        rows = [row['id'] for row in screen.rows(side)]
        screen.cursor[side] = rows.index(word)
        screen.refresh()
        QTest.keyClick(self.window, Qt.Key.Key_F2)
        self.assertTrue(screen.editing)
        screen.card.name_line.edit.setText(text)
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.settle()

    def test_f2_opens_the_name_line_with_his_whole_name_selected(self):
        screen = self.screen
        word = screen.rows('squad')[0]['id']
        screen.cursor['squad'] = 0
        screen.refresh()
        QTest.keyClick(self.window, Qt.Key.Key_F2)
        self.assertTrue(screen.editing)
        edit = screen.card.name_line.edit
        self.assertEqual(edit.text(), self.name_of(word))
        self.assertEqual(edit.selectedText(), edit.text(), 'the first key replaces the name')

    def test_a_typed_name_is_the_originals_and_installs_as_one_edit(self):
        screen, campaign = self.screen, self.owner.campaign
        word = screen.rows('squad')[0]['id']
        before, revision = self.name_of(word), campaign.revision
        self.owner.saved, self.owner.saved_capacity = campaign.revision, campaign.squad_capacity     # as if just saved
        self.assertFalse(self.owner.unsaved)
        self.rename(word, 'q jones')
        self.assertEqual(self.name_of(word), 'Q Jones')
        self.assertNotEqual(before, 'Q Jones')
        self.assertEqual(campaign.revision, revision + 1)
        self.assertTrue(self.owner.unsaved, 'the rename makes the career unsaved')
        self.assertFalse(screen.editing)
        _, history = campaign.committed_snapshot()
        self.assertEqual([row.action for row in history if isinstance(row, PublishedManagementEdit)], ['player-name'])
        self.assertEqual(full_name(screen.model, word), 'Q Jones', 'the card and the list read the new name')
        self.assertIn('Renamed to Q Jones.', screen.message)

    def test_the_original_s_quirks_are_kept(self):
        screen = self.screen
        word = screen.rows('squad')[1]['id']
        before = self.name_of(word)
        self.rename(word, 'Pele')
        self.assertEqual(self.name_of(word), 'P Ele')
        self.rename(word, 'Z')
        self.assertEqual(self.name_of(word), 'Z Ele', 'one letter changes the initial only')
        self.assertNotEqual(before, self.name_of(word))

    def test_a_pool_player_is_renamed_as_a_squad_player_is(self):
        screen = self.screen
        word = screen.rows('pool')[0]['id']
        self.rename(word, 'x zorro', side='pool')
        self.assertEqual(self.name_of(word), 'X Zorro')
        self.assertEqual(full_name(screen.model, word), 'X Zorro')

    def test_escape_closes_the_line_and_changes_nothing(self):
        screen, campaign = self.screen, self.owner.campaign
        word = screen.rows('squad')[0]['id']
        before, revision = self.name_of(word), campaign.revision
        screen.cursor['squad'] = 0
        screen.refresh()
        QTest.keyClick(self.window, Qt.Key.Key_F2)
        screen.card.name_line.edit.setText('x zorro')
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertFalse(screen.editing)
        self.assertIsNone(screen.squad_job)
        self.assertEqual((self.name_of(word), campaign.revision), (before, revision))

    def test_his_own_name_and_text_the_editor_cannot_take_change_nothing_and_say_why(self):
        screen, campaign = self.screen, self.owner.campaign
        word = screen.rows('squad')[0]['id']
        before, revision = self.name_of(word), campaign.revision
        self.rename(word, before.lower())                          # capitals are the editor's: the same name
        self.assertIn('already that', screen.message)
        self.assertEqual((self.name_of(word), campaign.revision), (before, revision))
        screen.cursor['squad'] = 0
        screen.refresh()
        QTest.keyClick(self.window, Qt.Key.Key_F2)
        screen.card.name_line.edit.setText('X über')
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.assertTrue(screen.editing, 'the line stays open to correct')
        self.assertIsNone(screen.squad_job)
        self.assertIn('printable ASCII', screen.message)
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertEqual((self.name_of(word), campaign.revision), (before, revision))

    def test_f2_is_on_the_key_bar_and_ignored_while_another_edit_is_pending(self):
        screen = self.screen
        f2 = [binding for binding in screen.bindings if Qt.Key.Key_F2 in binding.keys]
        self.assertTrue(f2 and all(binding.shown for binding in f2), 'F2 is shown on the native squad')
        screen.cursor['squad'] = 0
        screen.refresh()
        screen.side = 'squad'
        screen.press_move()                       # pick a player; an R edit then holds the job
        screen.reposition(1)
        self.assertIsNotNone(screen.squad_job)
        QTest.keyClick(self.window, Qt.Key.Key_F2)
        self.assertFalse(screen.editing)
        self.settle()


if __name__ == '__main__':
    unittest.main()
