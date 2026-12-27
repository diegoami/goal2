"""T417 (#1241): the history's values stand at the original's cells, and the longest of them are whole."""
import unittest

from goal2.tests import requires

requires.require(modules=("PySide6",))


def view():
    record = lambda score, *opponents: {"score": score, "opponents": [name for name, _ in opponents], "countries": [number for _, number in opponents]}
    return {"country": 60, "name": "Trinidad/Tobago", "successes": {"world_cup": [1, 2, 3, 4], "championship": [5, 6, 7, 10]},
            "statistics": {name: [1, 22, 3, 24, 5, 126] for name in ("consecutive wins", "consecutive defeats", "games without a win", "games without defeat")},
            "results": [{"season": f"{2027 - 2 * i}/{(28 - 2 * i) % 100:02d}", "competition": "WC" if i % 2 else "AC", "won": 10, "drawn": 12, "lost": 9, "for": 33, "against": 12,
                         "best": "group stage"} for i in range(10)],
            "top_scorers": [{"name": "X Abcdefghij", "count": 124 - i} for i in range(10)], "top_caps": [{"name": "Y Abcdefghij", "count": 188 - i} for i in range(10)],
            "records": {"wins": {"home": record((10, 0), ("Trinidad/Tobago", 60)), "away": record(None, ("Brazil", 40)), "neutral": None},
                        "defeats": {"home": record((0, 3), ("Germany", 11)), "away": None, "neutral": record((2, 2), ("Cameroon", 70))}}}


class History(unittest.TestCase):
    def test_every_value_of_a_full_history_is_whole_and_in_its_colour(self):
        from pathlib import Path
        import tempfile
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.ui import panels, theme
        from goal2.ui.native_history import NativeHistoryScreen
        from goal2.ui.window import Window
        app = QApplication.instance() or QApplication([])
        theme.install(app)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = Window(data_setup.paths(Path(folder.name)))
        self.addCleanup(window.close)
        page = window.push(NativeHistoryScreen(window, view()))
        lines = page.area.shown_text().splitlines()
        self.assertIn("consecutive wins    │  1│ 22│  3│ 24│  5│126│", lines[2])
        self.assertIn("│WC│ 1 │ 2 │ 3 │ 4 │", lines[3])
        self.assertIn("│CH│ 5 │ 6 │ 7 │10 │", lines[5])
        self.assertIn("│2027/28│AC│10│12│ 9│33│12│group stage│", lines[8])
        self.assertIn("│X Abcdefghij   │124│Y Abcdefghij   │188│", lines[8])
        self.assertIn("│X Abcdefghij   │115│Y Abcdefghij   │179│", lines[17])
        self.assertIn("│home   │   10v0  Trinidad/Tobago  │    0v3  Germany--------  │", lines[20])
        self.assertIn("│away   │     v   Brazil---------  │     v                    │", lines[21])
        self.assertIn("│neutral│     v                    │    2v2  Cameroon-------  │", lines[22])
        self.assertEqual([page.records[i].written[1].attribute for i in (0, 2)], [14, 2], "Germany yellow, Cameroon green")
        self.assertEqual(page.season_rows[0].written[1].attribute, panels.country_ink(60))
        self.assertEqual((lines[19][74:89], page.country.attribute), ("Trinidad/Tobago", 15))


if __name__ == "__main__":
    unittest.main()
