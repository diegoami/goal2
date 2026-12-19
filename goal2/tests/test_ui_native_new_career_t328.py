"""[designed: T328, #509] A native new career from S04: the vendored new game, no E010 template.

The claim it protects: in the window (`Window.start`) with a data folder holding GOAL.DAT alone,
S03 → S04 → a country → a manager's name → Enter opens the native desk on the career `route.new_game` makes for that
country and name at S04's clock, byte for byte. S04's list and cards are read from a native new-game world in which
the highlighted country is not the chosen one, so each country shows its own manager, as the original's browser does
(t156-005-country-holland.png). No file named like the E010 template is opened on the way.

The careers read GOAL.DAT from the git-ignored `.cache/` and skip without it (goal2/tests/requires.py).
"""
import builtins
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from goal2.tests import requires

requires.require(modules=("PySide6",))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from goal2.core import views  # noqa: E402
from goal2.desktop import data_setup, fixed_page  # noqa: E402
from goal2.desktop.native_save_owner import NativeSaveOwner  # noqa: E402
from goal2.desktop.native_team_info import read_card  # noqa: E402
from goal2.engine.original_match.image import Image  # noqa: E402
from goal2.game import engine_tables, native_new_game  # noqa: E402
from goal2.game.season import canonical_hash  # noqa: E402
from goal2.ui import s03_new_game  # noqa: E402
from goal2.ui.native_desk import NativeDeskScreen  # noqa: E402
from goal2.ui.s02_start import StartScreen  # noqa: E402
from goal2.ui.s03_new_game import NewGameScreen  # noqa: E402
from goal2.ui.s04_country import CountryScreen, NativePlayersScreen  # noqa: E402
from goal2.ui.s05_bulletin import BulletinScreen
from goal2.ui.window import Window  # noqa: E402

CACHE = requires.CACHE
NATIVE = requires.need(files=("GOAL.DAT",))
BRAZIL = 38   # [confirmed: GOAL.DAT's country names, as `views.Memory.country_name` reads them] country 38
DENMARK = 7   # [confirmed: goal2-archaeology tests/test_port_new_game.py at 8255673f] GOAL.DAT's country 7
# [measured: T328, the vendored name entry 1771:09A0] the original makes the first character an initial: 'Olsen' is
# shown as 'O Lsen', 'P Olsen' as typed (`test_the_name_entry_makes_the_first_character_an_initial`)
NAME = "P Olsen"
# [confirmed: F023 §2] the RNG words: Randomize's seed DS:7B62 (F032) and the BIOS tick's DS:8336
RNG = ((0x7B62, 4), (0x8336, 2))


class Opens:
    """Every file name opened through `open`/`io.open` while active."""

    def __init__(self):
        self.names = []
        real = builtins.open

        def record(file, *args, **kw):
            if isinstance(file, (str, bytes, Path)):
                self.names.append(Path(str(file)).name)
            return real(file, *args, **kw)
        self.patches = (mock.patch("builtins.open", record), mock.patch("io.open", record))

    def __enter__(self):
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()

    def template(self):
        return [n for n in self.names if n == data_setup.TEMPLATE_NAME]


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.tables = engine_tables.load()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2-t328-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.target = data_setup.Paths(self.tmp / "goal2")
        self.target.data.mkdir(parents=True)
        clock = mock.patch.object(s03_new_game, "clock_year", return_value=2026)
        clock.start()
        self.addCleanup(clock.stop)

    def window(self):
        window = Window(self.target)
        window.resize(fixed_page.WIDTH, fixed_page.HEIGHT)
        window.show()
        self.addCleanup(self.close, window)
        self.app.processEvents()
        window.start()
        return window

    def close(self, window):
        screen = window.current() if window.stack else None
        if isinstance(screen, CountryScreen):
            screen.wait()
        window.leave()
        window.deleteLater()
        self.app.processEvents()

    def key(self, window, key):
        QTest.keyClick(window, key)
        self.app.processEvents()

    def to_country_screen(self, window):
        self.assertIsInstance(window.current(), StartScreen)
        self.key(window, Qt.Key.Key_N)
        self.assertIsInstance(window.current(), NewGameScreen)
        self.key(window, Qt.Key.Key_Return)
        window.current().wait()
        screen = window.current()
        self.assertIsInstance(screen, CountryScreen)
        return screen

    def world(self, at, country, name=""):
        """The reference new game, made in its own engine worker (#500)."""
        return native_new_game.new_game(CACHE / "GOAL.DAT", at, country, name)

    def highlight(self, screen, name):
        screen.index = next(i for i, row in enumerate(screen.order) if row[1] == name)
        screen._show()
        screen.settle()
        return screen.order[screen.index][0]


@NATIVE
class NativeNewCareer(App):
    def setUp(self):
        super().setUp()
        shutil.copyfile(CACHE / "GOAL.DAT", self.target.goal_dat)

    def test_s04_starts_the_native_new_game_for_the_country_and_name(self):
        with Opens() as opens:
            window = self.window()
            screen = self.to_country_screen(window)
            self.assertEqual(screen.start_year, 2028)
            self.assertEqual(screen.clock.date.year, 2026, "the DOS year is the start year less two (NG-9)")
            self.assertEqual(screen.chosen(), (DENMARK, "Denmark"), "the list opens on continental, at Denmark")
            self.key(window, Qt.Key.Key_Return)
            QTest.keyClicks(window, NAME)
            self.app.processEvents()
            self.key(window, Qt.Key.Key_Return)
            self.assertIsNotNone(screen.career_job, "the career is made off the UI thread")
            screen.wait()
            self.app.processEvents()
            bulletin = window.current()
            self.assertIsInstance(bulletin, BulletinScreen)
            self.assertTrue(bulletin.pages)
            self.assertTrue(all(section['masthead'] and section['lines']
                                for page in bulletin.pages for section in page.values()))
            while isinstance(window.current(), BulletinScreen):
                self.assertIsNone(window.career)
                self.key(window, Qt.Key.Key_Return)
            desk = window.current()
            self.assertIsInstance(desk, NativeDeskScreen)
            self.assertIsInstance(desk.model, NativeSaveOwner)
            self.assertIs(window.career, desk.model)
        self.assertEqual(opens.template(), [], "the native S04 opens no template")
        expected = self.world(screen.clock, DENMARK, NAME)
        self.assertEqual(canonical_hash(desk.model.campaign.state), canonical_hash(expected))
        self.assertEqual(desk.model.campaign.state, expected)
        # [designed: owner, 2026-12-13, #1103; T334] a new career starts at 22: the twenty and two empty places
        self.assertEqual((desk.model.campaign.squad_capacity, desk.model.campaign.extra_squad), (22, (None, None)))
        view = desk.model.desk_view()
        self.assertEqual(view.team.name, "Denmark")
        self.assertEqual(view.manager.name.strip(), NAME)

    def test_the_list_and_cards_are_a_worlds_with_each_countrys_own_manager(self):
        window = self.window()
        screen = self.to_country_screen(window)
        world = Image.from_state(self.world(screen.clock, native_new_game.BROWSE[0]), self.tables)
        continental = views.ranked_countries(world, continental=True)
        self.assertEqual(screen.visible_names(), [row["name"] for row in continental[:16]])
        self.assertEqual(screen.visible_ranks(), [str(row["continent_rank"]) for row in continental[:16]])
        brazil = self.highlight(screen, "Brazil")
        self.assertEqual(screen.card, read_card(world, brazil))
        chosen = Image.from_state(self.world(screen.clock, brazil), self.tables)
        self.assertNotEqual(screen.card["manager"], read_card(chosen, brazil)["manager"],
                            "the control: with Brazil chosen its card shows the human's line")
        # The first world's own chosen country is read from the second world, never as the human.
        first = self.highlight(screen, next(r[1] for r in screen.order if r[0] == native_new_game.BROWSE[0]))
        second = Image.from_state(self.world(screen.clock, native_new_game.BROWSE[1]), self.tables)
        self.assertEqual(screen.card, read_card(second, first))
        self.assertNotEqual(screen.card["manager"], read_card(world, first)["manager"])
        self.key(window, Qt.Key.Key_Space)
        players = window.current()
        self.assertIsInstance(players, NativePlayersScreen)
        self.assertEqual(len(players.cards), 20)

    def test_the_name_entry_makes_the_first_character_an_initial(self):
        states = native_new_game.new_games(CACHE / "GOAL.DAT", native_new_game.clock(1994),
                                           [(DENMARK, "Olsen"), (DENMARK, NAME)])
        self.assertEqual([views.desk(Image.from_state(s, self.tables))["manager"] for s in states], ["O Lsen", NAME])

    def test_the_world_does_not_depend_on_the_country_chosen(self):
        at = native_new_game.clock(1994)
        denmark, brazil = (Image.from_state(state, self.tables) for state in
                           native_new_game.new_games(CACHE / "GOAL.DAT", at, [(DENMARK, ""), (BRAZIL, "")]))
        for continental in (False, True):
            self.assertEqual(views.ranked_countries(denmark, continental=continental),
                             views.ranked_countries(brazil, continental=continental))
        a, b = views.Memory(denmark), views.Memory(brazil)
        for country in range(1, 129):
            self.assertEqual(views.squad(a, country), views.squad(b, country), country)
        for address, size in RNG:
            self.assertEqual(a.read_ds(address, size), b.read_ds(address, size), hex(address))
        self.assertNotEqual(denmark.managed_countries(), brazil.managed_countries(), "the control: the choice differs")


class SpyControl(unittest.TestCase):
    """The control of `Opens.template`: it does see a file named like the template being opened (T333 removed the
    template mode this test used to prove it with)."""

    def test_the_spy_sees_the_template_being_opened(self):
        with tempfile.TemporaryDirectory() as folder, Opens() as opens:
            path = Path(folder) / data_setup.TEMPLATE_NAME
            path.write_bytes(b"x")
            with Opens() as fresh:
                with open(path, "rb"):
                    pass
            opens.names = fresh.names
        self.assertEqual(opens.template(), [data_setup.TEMPLATE_NAME])


if __name__ == "__main__":
    unittest.main()
