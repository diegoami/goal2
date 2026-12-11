"""[designed: T331, #509] S15's *tournament* before a native managed match reads the round's live memory.

The claim it protects: during a native round, at the managed match's pre-match menu (S15 "before"), *tournament* opens
S12 over the sealed engine's memory at that stop, the held view's (`flow.model.state.mem`), where the round's earlier
fixtures are played (S14's before-results board), not the committed campaign's, which the desk's own *tournament*
reads. [measured: T331, this save] Here the two tournaments are equal: the managed group's other fixture (97) plays
after the managed one (5). So the test checks the source itself: the screen is built from the live memory, which
differs from the committed state's. *match stats* before kick-off says there are none, in the template route's
words. The round runs in its PyPy worker (#500) over the reference save of T170bc, from the original's half-time
savestate in the git-ignored `.cache/` (goal2/tests/requires.py).
"""
import unittest

from goal2.tests import requires
from goal2.tests.test_season_oracle_t170d import ARTIFACTS

requires.require(modules=('PySide6',), **requires.HALFTIME)

from PySide6.QtCore import Qt  # noqa: E402

from unittest import mock  # noqa: E402

from goal2.desktop import native_tournament  # noqa: E402
from goal2.desktop.native_tournament import read, read_image  # noqa: E402
from goal2.game import engine_tables  # noqa: E402
from goal2.engine.original_match.image import Image  # noqa: E402
from goal2.tests.test_native_desk_t170ba import reference_raw  # noqa: E402
from goal2.tests import test_ui_native_desk_play_t170bc as bc  # noqa: E402
from goal2.ui.native_tournament import NativeTournamentScreen  # noqa: E402
from goal2.ui.s15_match_menu import MenuScreen  # noqa: E402


@requires.need(modules=('unicorn',), files=(ARTIFACTS[2]['name'],))
class RoundTournament(unittest.TestCase):
    setUp = bc.Play.setUp
    close_window = bc.Play.close_window
    key = bc.Play.key
    until = bc.Play.until
    open_desk = bc.Play.open_desk
    launch = bc.Play.launch

    def menu(self):
        desk = self.open_desk(reference_raw())
        day = self.launch(desk)
        self.until(lambda: day.phase == 'before_results')
        self.key(Qt.Key.Key_Return)
        menu = self.window.current()
        self.assertIsInstance(menu, MenuScreen)
        return desk, day, menu

    def test_tournament_before_the_managed_match_is_the_rounds_live_memory(self):
        desk, day, menu = self.menu()
        held = bytes(day.prematch.model.state.mem)
        live = read_image(Image.from_memory_component(held))
        committed_state, _ = desk.model.campaign.committed_snapshot()
        committed = Image.from_state(committed_state, engine_tables.load()).memory_component()
        self.assertNotEqual(bytes(committed), held, "the round has moved the memory on from the committed state")
        self.assertEqual((live.year, live.stage, live.managed_country),
                         (read(desk.model.campaign).year, read(desk.model.campaign).stage,
                          read(desk.model.campaign).managed_country))
        revision = desk.model.campaign.revision
        seen = []
        real = native_tournament.read_image
        with mock.patch.object(native_tournament, 'read_image', lambda image: seen.append(image) or real(image)):
            menu.tournament()
        self.assertEqual([bytes(i.memory_component()) for i in seen], [held], "S12 reads the live memory")
        screen = self.window.current()
        self.assertIsInstance(screen, NativeTournamentScreen)
        self.assertEqual(screen.model, live)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), menu)
        self.assertEqual(desk.model.campaign.revision, revision, 'reading the tournament publishes nothing')

    def test_match_stats_before_kick_off_says_there_are_none(self):
        _, _, menu = self.menu()
        menu.stats()
        self.assertIs(self.window.current(), menu)
        self.assertEqual(menu.note.text(), 'No statistics before kick-off.')


if __name__ == '__main__':
    unittest.main()
