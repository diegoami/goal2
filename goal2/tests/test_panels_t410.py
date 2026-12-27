"""T410 (#1241): the original's own screens as sheets of cells, held to the original's captures, and one source for the window and the web app."""
import json
from pathlib import Path
import unittest

from goal2.tests import requires
from goal2.ui import panels

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "docs/original-game/images"
INK = ("#000000", "#0000aa", "#00aa00", "#00aaaa", "#aa0000", "#aa00aa", "#aa5500", "#aaaaaa",
       "#555555", "#5555ff", "#55ff55", "#55ffff", "#ff5555", "#ff55ff", "#ffff55", "#ffffff")


def inks(image, row, col):
    """The colours in a cell of a 640 x 400 capture, the ground left out."""
    return {image.pixelColor(x, y).name() for x in range(col * 8, col * 8 + 8) for y in range(row * 16, row * 16 + 16)} - {"#000000"}


def differences(name, sheet, places, shift=lambda row, col: (row, col)):
    """The cells of `sheet` at `places` whose colour is not the capture's: [((row, col), the sheet's, the capture's)]. `shift` gives a cell's place in the capture."""
    from PySide6.QtGui import QImage
    image = QImage(str(CAPTURES / name))
    assert (image.width(), image.height()) == (640, 400), name
    out = []
    for row, col in places:
        code, attribute = sheet.cells[row][col]
        found, wanted = inks(image, *shift(row, col)), ({INK[attribute >> 4]} | (set() if code == 32 else {INK[attribute & 15]})) - {INK[0]}
        if found != wanted:
            out.append(((row, col), panels.glyph(code), wanted, found))
    return out


class Sheets(unittest.TestCase):
    def test_the_desk_has_the_originals_frames_words_and_rules(self):
        lines = ["".join(words for words, _ in row) for row in panels.desk(20).runs()]
        self.assertTrue(lines[6].startswith("──┌name──────────┬rating─────────┐ ───────  ─┌─────────┐─"))
        self.assertTrue(lines[20].startswith("─├───────────┴───┐───────── Hit ◄┘ to ────  ─└"))
        self.assertEqual({len(line) for line in lines[1:24]}, {89}, "the strip ends at the page's edge")

    def test_goal2s_two_places_make_the_strip_two_rows_longer(self):
        for places in panels.PLACES:
            lines = ["".join(words for words, _ in row) for row in panels.desk(places).runs()]
            last = panels.strip_row(places - 1)
            self.assertEqual((lines[13][73:], lines[last][73:], lines[last + 1][73:]), ("├────────────┼─┤", "│            │ │", "└────────────┴─┘"), places)

    def test_a_banner_for_each_continent_and_the_world_cup(self):
        drawn = {kind: json.dumps(panels.banner(kind).runs()) for kind in (1, 2, 3, 4, "world")}
        self.assertEqual(len(set(drawn.values())), 5)
        self.assertFalse(any("199" in runs for runs in drawn.values()), "the panel's own year is a placeholder")

    @requires.need(modules=("PySide6",))
    def test_the_banner_shown_is_the_competitions_own(self):
        """The window drew Europe's for every competition until T416: the sheets were tested, not which of them the banner takes."""
        from PySide6.QtWidgets import QApplication
        from goal2.desktop.model import CHAMPIONSHIPS, WORLD_CUP
        from goal2.ui import theme
        from goal2.ui.panel_parts import PanelBanner
        theme.install(QApplication.instance() or QApplication([]))
        banner = PanelBanner()
        for kind, name in (*CHAMPIONSHIPS.items(), ("world", WORLD_CUP), (1, CHAMPIONSHIPS[1])):
            banner.show_banner({"year": 2030, "name": name, "phase": "FINALS"}, "")
            self.assertEqual(banner.page.sheet.runs(), panels.banner(kind).runs(), name)

    def test_the_web_app_gets_the_windows_sheets(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import build_web
        sheets = json.loads(json.dumps(build_web.sheets()))
        for places in panels.PLACES:
            self.assertEqual(sheets[f"desk{places}"], panels.desk(places).runs())
        for kind in (1, "world"):
            self.assertEqual(sheets[f"banner{kind}"], panels.banner(kind).runs())
        self.assertIn(ROOT / "goal2/ui/panels.py", build_web.modules(), "host.py reads the continents' colours from it")


@requires.need(modules=("PySide6",))
class Captures(unittest.TestCase):
    """The sheets' cells beside the original's captures. A cell that the game writes on (a name, a number) is left out."""

    def test_the_desk(self):
        live = {(7, col) for col in range(3, 33) if col != 17} | {(row, col) for row in (10, 16) for col in range(2, 17)} | {(21, col) for col in range(2, 17)}
        live |= {(row, col) for row in (13, 19) for col in range(2, 8)} | {(row, col) for row in (12, 13, 18, 19) for col in range(10, 13)}
        live |= {(row, col) for row in range(10, 16) for col in range(25, 39)} | {(row, col) for row in range(6) for col in range(13, 63)}
        live |= {(row, col) for row in (18, 19, 20) for col in range(45, 63)}                 # *select squad*'s box is wider: (22, 2 free)
        live |= {(row, panels.DESK_OPTION_AT + col) for row, cells in panels.DESK_OPTIONS for col in range(cells)}
        places = [(row, col) for row in range(24) for col in range(62) if (row, col) not in live]
        self.assertGreater(len(places), 900)
        self.assertEqual(differences("t156-013-hub.png", panels.desk(20), places), [])

    def test_the_strip(self):
        names = {(panels.strip_row(index), col) for index in range(20) for col in [*range(panels.STRIP_NAME, panels.STRIP_NAME + 12), panels.STRIP_CODE]}
        places = [(row, col) for row in range(1, 24) for col in range(panels.STRIP_AT, 90) if (row, col) not in names]
        self.assertEqual(differences("t156-013-hub.png", panels.desk(20), places, lambda row, col: (row, col - 10)), [])

    def test_the_banners(self):
        for name, kind in (("t156-013-hub.png", 1), ("t156-228-tournament-americas.png", 2), ("m244-world-qualifying-a.png", "world")):
            (year, at), (phase, start), (host, left) = panels.banner_places(kind)
            live = {(year, at + col) for col in range(4)} | {(phase, start + col) for col in range(10)} | {(host, left + col) for col in range(15)}
            places = [(row, col) for row in range(panels.BANNER_ROWS) for col in range(panels.BANNER_COLS) if (row, col) not in live]
            with self.subTest(kind=kind):
                self.assertEqual(differences(name, panels.banner(kind), places, lambda row, col: (row, col + panels.BANNER_AT)), [])

    def test_the_squad_and_the_players_card(self):
        """[T412] The card is held to the capture outside its values; the bars' blocks are magenta or, where they are lit, black on grey."""
        card = panels.player_card()
        live = {(row, col + i) for row, col, cols, _ in panels.CARD_VALUES.values() for i in range(cols)} | {(3, col) for col, _ in panels.CARD_MARKS.values()}
        live |= {(row, col) for row in range(5, 17) for col in range(10, 36)} | {(row, col) for row in range(5, 11) for col in range(37, 61)}
        live |= {(row, col) for row in range(12, 17) for col in range(47, 61)}
        places = [(row, col) for row in range(18) for col in range(63) if (row, col) not in live]
        self.assertGreater(len(places), 500)
        for name in ("t156-014-squad.png", "t156-016-pool.png", "t156-043-captain.png"):
            with self.subTest(capture=name):
                self.assertEqual(differences(name, card, places, lambda row, col: (row + panels.CARD_ROW, col)), [])
        head = [(row, col) for row in range(6) for col in range(63)]
        self.assertEqual(differences("t156-014-squad.png", panels.squad(20), head), [])
        self.assertEqual(differences("t156-016-pool.png", panels.squad(20, pool=True, assistant=False), head), [])

    def test_the_captain_and_the_order_of_a_shoot_out(self):
        """[T413] The band's frame, the list's and the country's box; the shoot-out's title, list and numbers."""
        back = lambda row, col: (row, col - 10)
        lists = {(row, col) for row in range(panels.ELEVEN_ROW, panels.ELEVEN_ROW + 11) for col in [*range(panels.STRIP_NAME, panels.STRIP_NAME + 12), panels.STRIP_CODE]}
        country = {(panels.ELEVEN_COUNTRY[0], panels.ELEVEN_COUNTRY[1] + col) for col in range(15)}
        places = [(row, col) for row in range(5, 24) for col in range(panels.STRIP_AT, 90) if (row, col) not in lists | country]
        self.assertEqual(differences("t156-043-captain.png", panels.choose(), places, back), [])
        names = {(row, panels.BAND_NAME_AT + col) for row in panels.BAND_NAMES for col in range(15)} | {(row, col) for row in panels.BAND_NAMES for col in (29, 30)}
        places = [(row, col) for row in range(5) for col in range(32) if (row, col) not in names]
        self.assertEqual(differences("t156-045-kick-off.png", panels.choose(), places), [])
        eleven = {(row, col) for row in range(1, 12) for col in [*range(panels.STRIP_NAME, panels.STRIP_NAME + 12), panels.STRIP_CODE]}
        kicks = {(row, col) for row in range(panels.ORDER_ROW, panels.ORDER_ROW + 11) for col in range(panels.STRIP_AT, 90)}
        order = panels.choose(order=True)
        self.assertEqual(differences("m244-shootout-order.png", order, [(row, col) for row in range(6) for col in range(63)]), [])
        places = [(row, col) for row in range(24) for col in range(panels.STRIP_AT, 90) if (row, col) not in eleven | kicks]
        self.assertEqual(differences("m244-shootout-order.png", order, places, back), [])

    def test_the_teams_card_and_the_list_of_countries(self):
        """[T414] The card outside its values; the titles; the instructions over the list, with the ranking in use left out, and its frame."""
        live = {(row, col + i) for row, col, cols, _ in panels.TEAM_VALUES.values() for i in range(cols)} | {(panels.TEAM_SHIRTS[0], col) for col in panels.TEAM_SHIRTS[1]}
        live |= {(row, col) for row in panels.TEAM_TACTIC_ROWS for col in range(35, 61)} | {(row, col) for row in range(13, 17) for col in range(45, 61)}
        live |= {(row, col) for row in (*range(8, 12), *range(13, 17)) for col in range(9, 34)}
        places = [(row, col) for row in range(18) for col in range(63) if (row, col) not in live]
        self.assertGreater(len(places), 550)
        for name in ("t156-033-team-tactics.png", "m244-team-info-2030.png", "t156-005-country-holland.png"):
            with self.subTest(capture=name):
                self.assertEqual(differences(name, panels.team_card(), places, lambda row, col: (row + panels.CARD_ROW, col)), [])
        head = [(row, col) for row in range(6) for col in range(63)]
        self.assertEqual(differences("m244-team-info-2030.png", panels.countries(), head), [])
        self.assertEqual(differences("m244-team-info-players-2030.png", panels.players(), head), [])
        said = {(row, col + i) for row, col, cols in (panels.SELECT_PLAYER, panels.SELECT_LEVEL) for i in range(cols)}
        for name in ("t156-005-country-holland.png", "country-select-name-entry.png"):
            self.assertEqual(differences(name, panels.select(), [place for place in head if place not in said]), [], name)
        live = {(row, panels.LIST_AT + col) for row in range(7, 23) for col in range(15)} | {(row, col + i) for row, col, cols in panels.LIST_ORDER.values() for i in range(cols)}
        places = [(row, col) for row in range(24) for col in range(panels.STRIP_AT, 90) if (row, col) not in live]
        self.assertEqual(differences("m244-team-info-2030.png", panels.countries(), places, lambda row, col: (row, col - 10)), [])

    def test_the_fixtures_and_the_results(self):
        """[T416] The titles, the rules at the left and the list's frame, up to the columns that goal2 has more. What Enter does is said over the rules."""
        matches = {(row, col) for row in range(7, 23) for col in range(13, 66)}
        said = {(row, col) for row in (3, 4) for col in range(47, 63)} | {(5, col) for col in range(28, 80)}
        places = [(row, col) for row in range(24) for col in range(66) if (row, col) not in matches | said]
        self.assertEqual(differences("t156-224-fixture-list.png", panels.fixtures(), places), [])
        ends = [(row, col) for row in range(6, 24) for col in range(66 + panels.FIXTURES_WIDER, 80) if (row, col - panels.FIXTURES_WIDER) != (15, 67)]
        self.assertEqual(differences("t156-224-fixture-list.png", panels.fixtures(), ends, lambda row, col: (row, col - panels.FIXTURES_WIDER)), [])
        places = [(row, col) for row in range(6, 24) for col in range(67) if (row, col) not in matches | {(row, 66) for row in range(7, 23)}]
        self.assertEqual(differences("round-playing.png", panels.results(), places), [])
        keys = [(24, col) for col in range(80) if col not in range(51, 57)]
        self.assertEqual(differences("round-playing.png", panels.results(), keys), [])
        title = [(row, col) for row in range(6) for col in range(66, 90)]
        self.assertEqual(differences("t156-041-round1-results.png", panels.results(), title, lambda row, col: (row, col - 10)), [])

    def test_the_tournament(self):
        """[T418] The table, the choices and the instructions of each display; the brackets' lines and what stands for a match that is not drawn up."""
        lit = {(row, col - 10 + i) for row, col, cols in panels.DISPLAY_TABS for i in range(cols)} | {(row, col + i) for row, col, cols in panels.CONTINENT_TABS.values() for i in range(cols)}
        table = {(8, 10)} | {(row, col) for row in range(10, 14) for col in range(3, 35)}
        table_rules = {(row, col) for row in range(10, 14) for col in (18, 20, 22, 24, 26, 29, 32)}
        matches = {(row, col) for row in range(7, 21) for col in range(38, 78)}

        def compare(name, sheet, live):
            shown = {(row, col): (row, col + 10 * (col >= 38 and row != 24 or row == 24 and col >= 38 or col >= 56)) for row in range(6, 25) for col in range(80) if (row, col) not in live}
            back = {place: at for at, place in shown.items()}
            self.assertEqual(differences(name, sheet, list(back), lambda row, col: back[row, col]), [], name)
        compare("t156-227-tournament-europe.png", panels.tournament(0), lit | matches | (table - table_rules))
        compare("t156-229-tournament-finals.png", panels.tournament(1), lit | matches | (table - table_rules) | {(6, col) for col in range(80)})
        for name, sheet in (("t156-230-tournament-championship.png", panels.tournament(2)),):
            places = [(row, col) for row in range(7, 21) for col in range(80) if (row, col) not in lit]
            self.assertEqual(differences(name, sheet, places), [], name)
        later = [(row, col) for row in range(6, 21) for col in range(24, 80)]
        self.assertEqual(differences("m244-world-finals-bracket.png", panels.tournament(2, world=True, continents=False, other="championship"), later), [])
        box = [(row, col) for row in range(6) for col in range(66, 90) if not (row in (2, 3, 4) and col > 69)]
        self.assertEqual(differences("t156-229-tournament-finals.png", panels.tournament(1), box, lambda row, col: (row, col - 10)), [])

    def test_the_match_statistics(self):
        """[T419] The page's frames and words, its sides at the page's edges; the clock's digits."""
        def split(row):
            return (19, 61) if row < 9 else (21, 59) if row < 23 else (40, 40)

        def shift(row, col):                             # the sheet's cell in the capture
            left, right = split(row)
            return row, col - (0 if col < left else 5 if col < right + 5 else 10)

        def places(quick, motm):
            for row in range(5, 24):
                left, right = split(row)
                for col in range(80):
                    live = (row == 6 and (20 <= col < 37 or 43 <= col < 60) or 11 <= row < 22 and (col < 20 or col >= 59) or not quick and
                            (8 <= row < 17 and col in (34, 35, 36, 54, 55, 56) or row in (18, 19) and 34 <= col < 58 or motm and row == 21 and 42 <= col < 58))
                    if not live and (row > 5 or col > 18):
                        yield row, col + (0 if col < left else 5 if col < right else 10)
        for name, quick, motm in (("t156-119-halftime-board.png", False, False), ("t156-192-fulltime-board.png", False, True), ("t156-270-quick-halftime.png", True, False)):
            self.assertEqual(differences(name, panels.statistics(quick, motm), list(places(quick, motm)), shift), [], name)
        clock = {(row, col): code for row, col, code in panels.clock(45)}
        self.assertEqual((clock[0, 78], clock[1, 78], clock[2, 79], clock[2, 88]), (220, 219, 223, 220))
        self.assertEqual(panels.clock(None), [])
        self.assertTrue(all(col >= 84 for _, col, _ in panels.clock(7)))

    def test_the_match_menu(self):
        """[T420] The page's frames and words; the elevens at the page's edges, the choices in its middle."""
        def split(row):
            return (27, 53) if row < 9 else (18, 62) if row < 24 else (20, 64)

        def shift(row, col):
            left, right = split(row)
            return row, col - (0 if col < left else 5 if col < right + 5 else 10)

        boxes = {(row + 1, col + i) for row, col, cols in (*panels.MENU_TACTICS, *panels.MENU_PLAYERS, panels.MENU_TOURNAMENT, panels.MENU_STATISTICS, panels.MENU_PLAY)
                 for i in range(1, cols - 1)}
        live = boxes | {(row, col) for row in range(12, 23) for col in (*range(2, 14), 15, *range(75, 87), 88)} | {(10, col) for col in (*range(4, 13), *range(77, 86))}
        live |= {(7, col) for col in (*range(9, 25), *range(64, 80))} | {(6, col) for col in range(42, 57)} | {(24, col) for col in range(65, 68)}
        added = {(row, left + i) for row in range(5, 25) for left, right in [split(row)] for i in (*range(5), *range(right - left + 5, right - left + 10))}
        places = [(row, col) for row in range(5, 25) for col in range(90) if (row, col) not in live | added]
        self.assertEqual(differences("t156-042-match-menu.png", panels.match_menu(), places, shift), [])

    def test_the_news(self):
        """[T422] The three papers with their grounds, the rows of print under the stories, and the ruled page between them."""
        def shift(row, col):
            return row, next((col - by for first, end, by in panels.NEWS_SHIFTS if first + by <= col < end + by), 26)        # 26: the ruled page

        stories = {(row, col) for row, _, _ in [(row, 0, 0) for row in range(8, 21)] for first, start, width, _ in panels.NEWS_PAPERS.values() if first <= row < first + 4 or start == 35
                   for col in range(start, start + width)}
        places = [(row, col) for row in range(6, 24) for col in range(90) if (row, col) not in stories]
        self.assertEqual(differences("t156-012-bulletin-groups.png", panels.news(), places, shift), [])
        self.assertEqual([panels.news_line("middle", words) - 35 for words in ("K EES", "GROUPS ARE ANNOUNCED", "AND BULGARIA")], [8, 0, 4])

    def test_the_history(self):
        """[T417] The boxes, their headings, the rules between the columns and the title, whole."""
        written = {(row, end - i) for row in range(2, 6) for end in (37, 41, 45, 49, 53, 57) for i in range(3)} | {(row, end - i) for row in (3, 5) for end in (65, 69, 73, 77) for i in range(3)}
        written |= {(8, col) for col in range(1, 38)} | {(19, col) for col in range(64, 79)}
        places = [(row, col) for row in range(24) for col in range(80) if (row, col) not in written]
        def ten(row, col):
            return col + 10 * (col >= next(split for until, split in panels.HISTORY_WIDER if row < until))
        sheet, back = panels.history(), {(row, ten(row, col)): (row, col) for row, col in places}
        self.assertEqual(differences("m244-history.png", sheet, list(back), lambda row, col: back[row, col]), [])
        empty = [(row, col) for row in range(24) for col in range(90) if (row, col) not in {(r, ten(r, c)) for r in range(24) for c in range(80)}]
        self.assertTrue(all(sheet.cells[row][col][0] == 32 for row, col in empty), "nothing in the columns between")

    def test_the_bench(self):
        """[T413] The titles and the two boxes, without what the match says in them."""
        said = {(row, col + i) for row, col, cols in (panels.BENCH_MODE, panels.BENCH_LEFT) for i in range(cols)}
        places = [(row, col) for row in range(6) for col in range(63) if (row, col) not in said]
        self.assertEqual(differences("t156-124-halftime-bench.png", panels.bench(20), places), [])


if __name__ == "__main__":
    unittest.main()
