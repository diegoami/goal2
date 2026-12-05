"""[designed: owner, #667; T214] Start/import screens keep complete fields and controls on the cell grid."""
import unittest
from pathlib import Path
from goal2.tests import requires
from goal2.tests.test_ui_grid_screens_t211b import Base
from goal2.tests.test_ui_match_day_t167 import CAREER, career, tearDownModule
requires.require(modules=('PySide6',))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel
from goal2.ui.s01_import import ImportScreen,ROWS
from goal2.ui.s06_desk import ReimportScreen
from goal2.ui.s02_start import StartScreen
from goal2.ui.s03_new_game import NewGameScreen
from goal2.ui.friendly import FriendlyScreen
from goal2.ui.s04_country import PlayersScreen
from goal2.ui.cells import CellLabel, CellPara, Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui.frame import Frame
from goal2.ui import saves, theme

@CAREER
class StartOnTheGrid(Base):
    EMPTY=('default','list')
    kind=ImportScreen
    saved=False

    def states(self):
        if self.kind is StartScreen and self.saved:
            return (("default", lambda screen: None), ("list", lambda screen: screen.press_y()))
        return super().states()

    def make(self,window):
        self.data()
        if self.saved:
            model=career()
            for i in range(6):saves.write(model,window.target.saves,(str(i)+' long save <h1> & record </h1>')[:32])
        if self.kind in (ImportScreen,ReimportScreen):screen=self.kind(window,window.target,choose=lambda:None)
        elif self.kind is PlayersScreen:screen=self.kind(window,career(),'Trinidad/Tobago')
        else:screen=self.kind(window)
        return window.push(screen)

    def test_every_start_flow_screen_fits_and_sits_on_the_grid(self):
        for kind in (ImportScreen,ReimportScreen,StartScreen,NewGameScreen,FriendlyScreen,PlayersScreen):
            self.kind=kind
            with self.subTest(screen=kind.__name__):
                self.every_state_fits()
                self.not_pending(kind.__name__,kind)

    def test_saved_games_keep_five_complete_rows_and_literal_free_names(self):
        self.kind=StartScreen
        self.saved=True
        self.every_state_fits()
        window,screen=self.canonical(self.make)
        screen.press_y()   # [designed: owner, 2026-12-02, #1035; T292] Y opens the named list
        self.relayout(window)
        self.assertEqual(len(screen.rows),5)
        expected=[entry.name for entry in screen.entries[:5]]
        self.assertEqual([row.cells[0].text() for row in screen.rows],expected)
        self.assertTrue(all('<h1>' in name and '&' in name for name in expected))
        for row,name in zip(screen.rows,expected):
            self.assertIsInstance(row.cells[0],CellPara)
            self.assertEqual(''.join(row.cells[0].lines()).replace(' ',''),name.replace(' ',''))
        for row in screen.rows:
            for cell in row.cells:self.assertLessEqual(len(cell.lines()),self.rows_of(cell))
        screen.move(5)
        self.assertEqual(screen.rows[-1].cells[0].text(),screen.entries[-1].name)

    def test_start_is_the_original_title_page(self):
        """[confirmed: title-load-prompt.png; designed: owner, 2026-12-02, #1035; T292] The corner and the framed
        copyright, the ruled tagline and credit bands, and the dotted Y/N prompt at the foot; Continue in the gap."""
        self.kind = StartScreen
        for self.saved in (False, True):
            with self.subTest(saved=self.saved):
                window, screen = self.canonical(self.make)
                corner = screen.findChild(CornerBlock)
                self.assertIs(screen.corner, corner)
                self.assertEqual((corner.x(), corner.y()), (0, 0), "the corner block is at the top left")
                self.assertFalse(corner.findChildren(QLabel), "the block paints, it is not a label")
                copyright_ = screen.findChild(Cells, "startCopyright")
                self.assertEqual([label.text() for label in copyright_.findChildren(CellLabel)],
                                 ["(c)", "new", "era", "software", "1993"])
                self.assertEqual(copyright_.geometry().right(), screen.area.width() - 1)
                self.assertEqual([label.text() for label in screen.banner.findChildren(CellLabel)],
                                 ["THE international soccer management game"])
                self.assertTrue(screen.banner.isVisibleTo(screen))
                tagline = screen.banner.findChild(CellLabel)
                self.assertTrue(tagline.alignment() & Qt.AlignmentFlag.AlignHCenter, "centred, as the original's")
                self.assertEqual(len(screen.credits), 3)
                self.assertTrue(all(credit.isVisibleTo(screen) for credit in screen.credits))
                self.assertIn("Mantra", screen.credits[0].text())
                self.assertLess(screen.banner.mapTo(screen, screen.banner.rect().topLeft()).y(),
                                screen.credits[0].mapTo(screen, screen.credits[0].rect().topLeft()).y())
                self.assertLess(screen.area.height() - (screen.prompt.y() + screen.prompt.height()), screen.prompt.height(),
                                "the prompt is the page's last row")
                self.assertTrue(screen.prompt.text().startswith("■") and screen.prompt.text().endswith("■"))
                self.assertFalse(screen.list_box.isVisibleTo(screen))
                if self.saved:
                    self.assertIn("Do you want to load a saved game? (Y/N)", screen.prompt.text())
                    self.assertTrue(screen.continue_box.isVisibleTo(screen))
                    self.assertGreaterEqual(screen.continue_box.y(), corner.height())
                    self.assertLess(screen.continue_box.geometry().bottom(), screen.bands.y())
                    self.assertEqual(screen.enter_text.text(), "Continue")
                    screen.press_y()
                    self.relayout(window)
                    self.assertTrue(screen.list_box.isVisibleTo(screen))
                    self.assertFalse(screen.continue_box.isVisibleTo(screen))
                    self.assertFalse(screen.banner.isVisibleTo(screen))
                    self.assertIn("Which saved game?", screen.prompt.text())
                    self.assertLess(screen.list_box.geometry().bottom(),
                                    screen.credits[0].mapTo(screen.area, screen.credits[0].rect().topLeft()).y())
                    self.assertEqual(screen.enter_text.text(), "Load")
                    self.on_the_grid(window, 20)
                    screen.escape()
                    self.relayout(window)
                    self.assertFalse(screen.list_box.isVisibleTo(screen))
                    self.assertTrue(screen.continue_box.isVisibleTo(screen))
                    self.assertIn("(Y/N)", screen.prompt.text())
                else:
                    self.assertIn("No saved game yet", screen.prompt.text())
                    self.assertFalse(screen.continue_box.isVisibleTo(screen))
                    self.assertFalse(screen.y.shown)
                    self.assertEqual(screen.enter_text.text(), "New game")
                self.on_the_grid(window, 20)

    def test_friendly_carries_the_corner_beside_its_addition_tag(self):
        """[designed: #673, T290] The standalone friendly, a GOAL2 addition reached from S02, carries the corner like every
        screen of the new window; its tag sits beside it and both choices, the step and the sixteen countries keep their rows."""
        self.kind = FriendlyScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.shows_title_bar)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        body = screen.findChild(Cells, "friendlyBody")
        tag = next(label for label in body.findChildren(CellLabel) if label.text().startswith("GOAL2 ADDITION"))
        self.assertGreater(tag.x(), corner.geometry().right())
        frames = {frame.label: frame for frame in body.findChildren(Frame)}
        self.assertGreaterEqual(frames["the friendly"].y(), corner.geometry().bottom())
        self.assertGreater(frames["countries · world rank"].x(), corner.geometry().right())
        self.assertGreater(screen.step.y(), frames["the friendly"].geometry().bottom())
        self.assertLessEqual(len(screen.note.lines()), self.rows_of(screen.note))
        self.assertEqual(sum(not row.isHidden() for row in screen.rows), 16)
        self.key_bar_is_two_rows(window, screen)
        self.on_the_grid(window, 20)

    def test_import_names_both_entry_points_beside_the_corner_above_the_checks(self):
        for kind in (ImportScreen, ReimportScreen):
            with self.subTest(screen=kind.__name__):
                self.kind = kind
                window, screen = self.canonical(self.make)
                self.assertFalse(screen.name_label.isVisibleTo(screen))
                body = screen.findChild(Cells, "importBody")
                corner = body.findChild(CornerBlock)
                self.assertIsNotNone(corner)
                self.assertEqual((corner.x(), corner.y()), (0, 0))
                title = next(label for label in body.findChildren(CellLabel) if label.text() == kind.title)
                self.assertGreater(title.x(), corner.geometry().right())
                checks = next(frame for frame in body.findChildren(Frame) if frame.label == "import your game data")
                self.assertGreater(checks.y(), corner.geometry().bottom())
                self.assertTrue(all(checks.isAncestorOf(cell) for cell in screen.cells.values()))
                screen._show("Choose a folder containing the required files.")
                self.relayout(window)
                self.assertEqual(self.rows_of(screen.error), 8)
                self.key_bar_is_two_rows(window, screen)

    def test_multiline_import_errors_and_folder_paths_stay_complete(self):
        self.kind=ImportScreen
        window,screen=self.canonical(self.make)
        screen.folder=Path('/'+'long-folder/'*20)
        screen.result={name:'missing' for name in ROWS}
        screen._show('The first line says what failed.\nChoose a folder containing all the files.')
        self.relayout(window)
        self.assertEqual(screen.error.lines(),['The first line says what failed.','Choose a folder containing all the files.'])
        self.assertEqual(''.join(screen.folder_label.lines()),str(screen.folder))
        self.assertLessEqual(len(screen.folder_label.lines()),self.rows_of(screen.folder_label))
        self.on_the_grid(window,20)

    def test_windows_import_refusal_keeps_all_three_errors_and_the_folder(self):
        """[designed: T215] The actual Windows journey's two missing files and wrong optional help need seven rows."""
        from goal2.desktop import data_setup
        self.kind=ImportScreen
        folder=r"C:\Users\runneradmin\AppData\Local\Temp\goal2-ui-shots-12345678\offered"
        problems=[(data_setup.DATA_NAME,'missing'),(data_setup.TEMPLATE_NAME,'missing'),(data_setup.HELP_NAME,'wrong')]
        message=data_setup.describe(problems,folder)+"\nChoose the folder that holds all the files."
        def make(window):
            screen=self.make(window);screen.folder=folder
            screen.result={name:dict(problems).get(name,'absent') for name in ROWS};screen._show(message)   # [T319] GOAL.EXE: absent, never a refusal
            return screen
        def complete(window,screen):
            self.assertEqual(screen.error.text(),message)
            self.assertGreaterEqual(len(screen.error.lines()),7)
            self.assertLessEqual(len(screen.error.lines()),self.rows_of(screen.error))
            self.assertEqual(screen.folder_label.text(),folder)
        self.fitting(make,complete)
        window,screen=self.canonical(make);complete(window,screen);self.on_the_grid(window,20)

    def test_new_game_asks_on_the_original_title_page(self):
        """[confirmed: title-player-count.png; designed: owner, 2026-12-02, #1035; T294] The number is asked on the
        title page: the question and the six numbers in the first band, the credits kept, the magenta cue on the last
        row; the step, the year and the message in the gap under the corner."""
        self.kind = NewGameScreen
        window, screen = self.canonical(self.make)
        self.assertFalse(screen.name_label.isVisibleTo(screen))
        corner = screen.findChild(CornerBlock)
        self.assertEqual((corner.x(), corner.y()), (0, 0))
        self.assertEqual([label.text() for label in screen.copyright.findChildren(CellLabel)],
                         ["(c)", "new", "era", "software", "1993"])
        self.assertEqual(len(screen.credits), 3)
        self.assertTrue(all(credit.isVisibleTo(screen) for credit in screen.credits))
        texts = [label.text() for label in screen.banner.findChildren(CellLabel)]
        self.assertIn("How many managers?", texts)
        self.assertTrue(all(screen.banner.isAncestorOf(digit) for digit in screen.digits))
        self.assertEqual(len(screen.digits), 6)
        frame = next(frame for frame in screen.findChildren(Frame) if frame.label == screen.title)
        self.assertGreaterEqual(frame.y(), corner.height())
        self.assertLess(frame.geometry().bottom(), screen.page.bands.y())
        self.assertTrue(frame.isAncestorOf(screen.year_field))
        hint = screen.navigation_hint
        self.assertIs(hint, screen.page.prompt)
        self.assertEqual(hint.palette().color(hint.foregroundRole()).name(), theme.KEY_HINT)
        self.assertLess(screen.page.prompt.parentWidget().height() - (hint.y() + hint.height()), hint.height())
        self.key_bar_is_two_rows(window, screen)
        self.on_the_grid(window, 20)

    def test_all_year_and_manager_messages_fit_and_the_year_remains_editable(self):
        self.kind=NewGameScreen
        window,screen=self.canonical(self.make)
        for year in ('','1980','2099','9999','1'):
            screen.year_field.set_text(year)
            for count in range(1,7):
                screen.choose(count)
                self.relayout(window)
                for text in screen.findChildren(CellPara):
                    if text.isVisibleTo(screen):self.assertLessEqual(len(text.lines()),self.rows_of(text),text.text())
        screen.toggle_year()
        screen.year_field.set_text('202')
        self.assertTrue(screen.type_text(Qt.Key.Key_8,'8'))
        self.assertEqual(screen.year_field.text,'2028')

if __name__=='__main__':unittest.main()
