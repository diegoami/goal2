"""[designed: T353, #1129] A real native round with F2 at the half-time bench: the real engine, the real driver, the real screen.

The claim: the player presses F2 at half time on a bench player, types a name, Enter; the original's own editor runs in the engine
worker (`Match.answer(names=)`, T145), the driver checks the reply by the name arrays only, the half-time screen shows the new name
(from the stopped match's memory), the round plays on and publishes, and the published career holds the name (`GOAL2_SLOW=1`).
"""
import unittest

from goal2.tests import requires
from goal2.tests.test_native_desk_t170ba import fixture_owner
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.tests import test_ui_native_desk_play_t170bc as _play

from PySide6.QtCore import Qt


class RenameRound(_play.Play):
    # `Play`'s own tests are t170bc's, not this module's: only the helpers are borrowed.
    locals().update({name: None for name in dir(_play.Play) if name.startswith('test_')})

    @requires.need(slow=True)
    def test_f2_at_half_time_renames_a_player_for_the_rest_of_the_round_and_the_career(self):
        from goal2.core.views import Memory
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        from goal2.ui.native_half_time import NativeBenchStopScreen, NativeHalfTimeScreen
        from goal2.ui.native_review import NativeReviewScreen
        from goal2.ui.s15_match_menu import MenuScreen
        from goal2.ui.s16_choose import ChooseScreen

        desk = self.open_desk(reference_raw())
        day = self.launch(desk)
        self.until(lambda: day.phase == 'before_results')
        self.key(Qt.Key.Key_Return)
        self.assertIsInstance(self.window.current(), MenuScreen)
        self.key(Qt.Key.Key_Return)
        self.assertIsInstance(self.window.current(), ChooseScreen)
        self.key(Qt.Key.Key_C)
        self.until(lambda: day.phase == 'playing')
        pitch = day.pitch
        driver = pitch.controller.driver
        self.key(Qt.Key.Key_R)
        pitch.timer.stop()
        renamed = {}
        reviewed = []

        def drive_stops():
            if not driver.pending or not driver.connection.replies.empty():
                pitch.tick()
            screen = self.window.current()
            if isinstance(screen, ChooseScreen):
                self.key(Qt.Key.Key_C)
            elif getattr(screen, 'phase', None) == 'full' and type(screen).__name__ == 'BoardScreen' and not reviewed:
                self.key(Qt.Key.Key_Return)       # [T401] the final board, then the match menu
            elif getattr(screen, 'phase', None) == 'full' and type(screen).__name__ == 'MenuScreen' and not reviewed:
                self.key(Qt.Key.Key_Space)        # [T401] S15's *players* after the final whistle
                page = self.window.current()
                # [designed: #1133; owner request, 2026-12-20] The roster reads the stopped match's memory, so the player renamed at
                # half time is named by his new name there too.
                self.assertEqual(page.snapshot.sides[page.side], page.snapshot.managed_country)
                rows = page.roster_rows()
                self.assertEqual(rows[page.players.index(renamed['word'])][2], 'Zxqwv')
                reviewed.append(rows)
                self.key(Qt.Key.Key_Escape)
            elif type(screen).__name__ in ('BoardScreen', 'MenuScreen', 'NativeTournamentScreen'):
                from goal2.tests.native_interval import to_bench
                to_bench(self.window, self.key)   # [T379] half time: the board, S15's players, the bench
            elif isinstance(screen, NativeHalfTimeScreen) and screen.phase == 'ready':
                if not renamed:
                    view = screen.snapshot
                    if view.sides[screen.side] != view.managed_country:
                        screen.switch_team()
                    word = next(w for w in view.bench if w)
                    screen.select_player(screen.players.index(word))
                    before = screen.player.text()
                    self.key(Qt.Key.Key_F2)
                    self.assertTrue(screen.editing)
                    self.assertEqual(screen.name_line.edit.text(), before)
                    screen.name_line.edit.setText('q zxqwv')
                    self.key(Qt.Key.Key_Return)
                    renamed.update(word=word, before=before, screen=screen)
                elif screen.phase == 'ready':
                    self.assertEqual(screen.player.text(), 'Q Zxqwv')
                    self.key(Qt.Key.Key_Space)
            elif isinstance(screen, NativeBenchStopScreen) and screen.phase == 'ready':
                self.key(Qt.Key.Key_Space)
            elif isinstance(screen, NativeReviewScreen) and screen.phase == 'ready':
                self.key(Qt.Key.Key_Return)
            elif screen is pitch and pitch.stop_box.open:
                self.key(Qt.Key.Key_Return)

        self.until(lambda: day.phase == 'after_results', step=drive_stops, limit=600)
        self.assertTrue(renamed, 'the round never reached half time')
        self.assertTrue(reviewed, 'the round never showed a review after the rename')
        self.assertNotEqual(renamed['before'], 'Q Zxqwv')
        self.acknowledge(desk, day, 0)
        image = Image.from_state(desk.model.campaign.state, engine_tables.load())
        self.assertEqual(Memory(image).raw_player_name(renamed['word']), 'Q Zxqwv')


if __name__ == '__main__':
    unittest.main()
