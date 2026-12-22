"""[designed: T380] The player card's status word as the original's player screen prints it.

[confirmed: goal2-archaeology static/goal-exe/named/seg_1771_03.c, 1771:42BC draw_player_screen; t156-016-pool.png (a pool
player: no word), t156-043-captain.png and t156-046-goal-kick-taker.png ("selected"), t156-124-halftime-bench.png ("injured"),
mark-named-opponent.png ("selected" at a match's bench)] Suspended, injured, booked, sent off and substituted come first; else a
squad player reads "ready to play", or, with a match set up, "selected" in slots 1..11 and "on the bench" after them; a player
off the squad reads nothing. Before T380 every card read "ready to play" (review of 7d09ae0, finding 6).
"""
import unittest
from types import SimpleNamespace

from goal2.game.player_card import readiness, squad_slot


def record(status=0, energy=20):
    raw = bytearray(20)
    raw[0x0E] = energy
    raw[0x10] = status
    return bytes(raw)


class Status(unittest.TestCase):
    def test_squad_player_before_and_during_a_match(self):
        self.assertEqual(readiness(record(), slot=3), 'ready to play')
        self.assertEqual(readiness(record(), slot=11, in_match=True), 'selected')
        self.assertEqual(readiness(record(), slot=12, in_match=True), 'on the bench')
        self.assertEqual(readiness(record(), slot=20, in_match=True), 'on the bench')

    def test_a_pool_player_has_no_word(self):
        self.assertEqual(readiness(record(), slot=0), '')
        self.assertEqual(readiness(record(), slot=0, in_match=True), '')

    def test_the_statuses_come_first_whatever_the_slot(self):
        for slot in (0, 5, 15):
            for in_match in (False, True):
                self.assertEqual(readiness(record(status=0x80), slot=slot, in_match=in_match), 'suspended')
                self.assertEqual(readiness(record(energy=0), slot=slot, in_match=in_match), 'injured')
                self.assertEqual(readiness(record(status=0x10), slot=slot, in_match=in_match), 'booked')
                self.assertEqual(readiness(record(status=0x20), slot=slot, in_match=in_match), 'sent off')
                self.assertEqual(readiness(record(status=0x04), slot=slot, in_match=in_match), 'substituted')

    def test_squad_slot_reads_the_country_records_twenty_words(self):
        country = bytearray(191)
        for s, word in enumerate((101, 0, 250)):
            country[2 * s:2 * s + 2] = word.to_bytes(2, 'little')
        state = SimpleNamespace(countries=[bytes(191)] * 7 + [bytes(country)])
        self.assertEqual(squad_slot(state, 101, 7), 1)
        self.assertEqual(squad_slot(state, 250, 7), 3)
        self.assertEqual(squad_slot(state, 999, 7), 0)


from goal2.tests.test_ui_desk_t164 import CAREER, holland, tearDownModule  # noqa: F401,E402  (their career cache)


@CAREER
class Screens(unittest.TestCase):
    """S16 is shown with a match set up: the eleven read "selected"; the desk's squad screen reads "ready to play"."""

    def test_s16_cards_read_selected_and_the_desks_squad_ready_to_play(self):
        import tempfile
        from pathlib import Path
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.game.player_card import card
        from goal2.ui import theme
        from goal2.ui.s16_choose import ChooseScreen
        from goal2.ui.window import Window

        app = QApplication.instance() or QApplication([])
        theme.install(app)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        window = Window(data_setup.paths(Path(folder.name)))
        self.addCleanup(window.close)
        model = holland()
        window.open_career(model)
        words = list(model.state.managed_squad[:11])
        screen = ChooseScreen(window, model, "captain", words, words[0], lambda value: None, match="Holland v Norway")
        screen.timer.stop()
        self.assertEqual({c["readiness"] for c in screen.cards}, {"selected"})
        squad = model.state.managed_squad
        self.assertEqual(card(model.state, squad[0], model.goaldat)["readiness"], "ready to play")
        self.assertEqual(card(model.state, squad[12], model.goaldat, in_match=True)["readiness"], "on the bench")


if __name__ == '__main__':
    unittest.main()
