"""[confirmed: original t156-014-squad; owner2026-11-08] Full roster names carry positional colour."""
import unittest
from goal2.tests import requires
requires.require(modules=('PySide6',))
from PySide6.QtWidgets import QApplication
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtGui import QColor
from goal2.ui import theme
from goal2.ui.squad_card import Strip, LINE_COLOUR

class RosterColour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        theme.install(cls.app)

    def test_rendered_names_have_all_four_original_colours(self):
        strip=Strip();strip.setStyleSheet(theme.stylesheet());strip.resize(390,800)
        lines=('goalkeeper','defence','midfield','attack')
        strip.show_rows('TEST',[(str(i),line,'NAME '+line.upper()) for i,line in enumerate(lines)])
        strip.show();self.app.processEvents()
        try:
            for row,line in zip(strip.rows,lines):
                image=row.cells[1].grab().toImage();wanted=QColor(LINE_COLOUR[line]).rgba()
                pixels=sum(image.pixel(x,y)==wanted for x in range(image.width()) for y in range(image.height()))
                with self.subTest(line=line):self.assertGreater(pixels,10,'full name, not just role letter, must carry original colour')
        finally:strip.close();strip.deleteLater();self.app.processEvents()

    def test_selection_injury_and_unknown_role_stay_readable(self):
        strip=Strip();strip.setStyleSheet(theme.stylesheet());strip.resize(390,800)
        strip.show_rows('TEST',[('G','goalkeeper','SELECTED'),('D','midfield','INJURED'),('?','unknown','UNKNOWN')],current=0,injured={1})
        strip.show();self.app.processEvents()
        try:
            for row,tone in zip(strip.rows,(theme.ON_HIGHLIGHT,theme.BAD,theme.TEXT_NORMAL)):
                image=row.cells[1].grab().toImage();wanted=QColor(tone).rgba()
                pixels=sum(image.pixel(x,y)==wanted for x in range(image.width()) for y in range(image.height()))
                self.assertGreater(pixels,10)
            self.assertTrue(strip.rows[0].on)
            self.assertTrue(strip.rows[1].property('injured'))
            strip.show_rows('TEST',[('G','goalkeeper','RESTORED')])
            self.assertFalse(strip.rows[0].on)
            self.assertNotIn('INJURED',strip.shown_texts()[0])
        finally:strip.close();strip.deleteLater();self.app.processEvents()

    def test_match_menu_eleven_colours_the_full_names(self):
        """[T420] On the menu's own cells: the name and the letter in the line's colour, an injured man's name red."""
        from goal2.ui import panels
        from goal2.ui.panel_parts import PanelPage
        from goal2.ui.s15_match_menu import INJURED_INK, Elevens
        lines=('goalkeeper','defence','midfield','attack')
        page=PanelPage(panels.match_menu())
        elevens=Elevens(page)
        players=[(str(i%10),lines[i%4],'N '+lines[i%4].upper(),i==5) for i in range(11)]
        for side,(first,code) in enumerate(((2,15),(75,88))):
            elevens.show(side,'TEST',14,'4-4-2',players)
            cells=page.picture_cells()
            for i,(letter,line,name,injured) in enumerate(players):
                row=cells[12+i]
                self.assertEqual(''.join(panels.glyph(c) for c,_ in row[first:first+len(name)]),name)
                self.assertEqual(row[first][1],INJURED_INK if injured else panels.LINE_INK[line])
                self.assertEqual((panels.glyph(row[code][0]),row[code][1]),(letter,panels.LINE_INK[line]))
        page.deleteLater()

if __name__=='__main__':unittest.main()
