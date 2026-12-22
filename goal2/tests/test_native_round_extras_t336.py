"""[designed: owner, 2026-12-13, #1103; T336] A native round plays with filled extra places, from a saved and loaded career.

The claim: a native 22-place career with both extra places filled, saved and loaded, reaches the held pre-match with the
engine's eleven-man bench (the extras after the nine, `national_squad` 22), the pre-match snapshot accepts it, and the
round plays through its stops (half-time, the review) and publishes back on the same desk (`GOAL2_SLOW=1`; about 150 s).
"""
import unittest

from goal2.tests import requires
from goal2.tests.test_native_desk_t170ba import fixture_owner
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.tests import test_ui_native_desk_play_t170bc as _play

from PySide6.QtCore import Qt

from goal2.ui import saves


class ExtrasRound(_play.Play):
    # `Play`'s own tests are t170bc's, not this module's: only the helpers (open_desk, launch, until, acknowledge) are borrowed.
    locals().update({name: None for name in dir(_play.Play) if name.startswith('test_')})

    def open_prematch_with_extras(self):
        from goal2.engine.original_match.image import Image
        from goal2.game import eligibility, engine_tables, native_extended
        from goal2.ui.s15_match_menu import MenuScreen

        owner = fixture_owner(reference_raw())
        owner.campaign.resize_squad(22)
        _, pool = native_extended.words(owner.campaign.state)
        players = Image.from_state(owner.campaign.state, engine_tables.load()).players()
        # outfield players: a goalkeeper brought into the eleven is refused by the original ("too many goalkeepers")
        extras = [w for w in pool if not eligibility.reasons(players[w]) and players[w][6] > 0][:2]
        owner.campaign.fill_extra(0, extras[0])
        owner.campaign.fill_extra(1, extras[1])
        saves.write(owner, self.target.saves, 'Two extras')
        self.window.start()
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        self.assertEqual(desk.model.campaign.extra_squad, tuple(extras), 'the saved career comes back with its places')

        day = self.launch(desk)
        self.until(lambda: day.phase == 'before_results')
        self.key(Qt.Key.Key_Return)
        self.assertIsInstance(self.window.current(), MenuScreen)
        data = day.native._decision_data
        self.assertEqual(len(data['bench']), 11)
        self.assertEqual(data['bench'][9:], extras)
        self.assertEqual(len(data['national_squad']), 22)
        self.assertEqual(day.prematch.model.snapshot.bench, tuple(data['bench'][:9]))
        self.assertTrue(set(extras) <= set(day.prematch.model.snapshot.pool), 'the DOS pool still holds them')
        return desk, day, extras

    def test_prematch_squad_shows_selected_reserves_and_edits_a_named_mark(self):
        from goal2.tests.ui_assertions import assert_fits
        from goal2.ui.s08_squad import SquadScreen
        from goal2.ui.s09_player_tactics import LINES, PlayerTacticsScreen
        from goal2.ui.s10_team_tactics import LINES as TEAM_LINES
        from goal2.ui.squad_card import full_name

        _, day, extras = self.open_prematch_with_extras()
        held = day.prematch
        self.key(Qt.Key.Key_T)
        team = self.window.current()
        team.choose(next(i for i, (_, element) in enumerate(TEAM_LINES) if element == 8))
        if not held.model.team_tactics & 0x80:
            self.key(Qt.Key.Key_Return)
            self.until(lambda: held.controller.status == 'ready' and not team.pending)
        self.assertTrue(held.model.team_tactics & 0x80)
        self.key(Qt.Key.Key_Escape)
        self.key(Qt.Key.Key_Space)
        squad = self.window.current()
        self.assertIsInstance(squad, SquadScreen)
        self.assertEqual(squad.capacity(), 22)
        self.assertEqual([row['id'] for row in squad.rows()][20:], extras)
        self.assertEqual([row[1] for row in squad.strip.shown_texts()][20:],
                         [full_name(squad.model, word) for word in extras])
        assert_fits(self, self.window)

        view = held.model.snapshot
        word = next(word for word in view.eleven if view.can_mark(word) and view.marking_word(word))
        for _ in range(view.eleven.index(word)):
            self.key(Qt.Key.Key_Down)
        # [designed: owner playtest, 2026-12-20] the card names the marked opponent with his role code, as the strip prints it.
        from goal2.game import roles
        codes, _ = roles.tables(squad.model.state)

        def marked(opponent, protected=False):
            return full_name(squad.model, opponent) + f' ({codes[view.record(opponent)[6]]})' + (' P' if protected else '')

        self.assertEqual(squad.card.card['mark'], marked(view.marking_word(word)))
        self.key(Qt.Key.Key_M)
        editor = self.window.current()
        self.assertIsInstance(editor, PlayerTacticsScreen)
        self.assertEqual(editor.line, len(LINES))
        self.key(Qt.Key.Key_Return)
        self.until(lambda: held.controller.status == 'ready' and held.model.snapshot.marking_goal(word) == 0)
        target = held.model.snapshot.marking_targets[0]
        self.key(Qt.Key.Key_Return)
        self.until(lambda: held.controller.status == 'ready' and held.model.snapshot.marking_goal(word) == target)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), squad)
        self.assertEqual(squad.card.card['mark'], marked(target, True))

    def open_round_with_extras(self):
        """A saved 22-place career, played up to the pitch in quick mode."""
        from goal2.ui.native_half_time import NativeBenchStopScreen, NativeHalfTimeScreen
        from goal2.ui.native_review import NativeReviewScreen
        from goal2.ui.s16_choose import ChooseScreen

        desk, day, extras = self.open_prematch_with_extras()
        self.key(Qt.Key.Key_Return)
        self.assertIsInstance(self.window.current(), ChooseScreen)
        self.key(Qt.Key.Key_C)
        self.until(lambda: day.phase == 'playing')
        pitch = day.pitch
        driver = pitch.controller.driver
        self.key(Qt.Key.Key_R)
        pitch.timer.stop()
        self.assertTrue(driver.quick)

        def drive_stops(on_half_time=None):
            if not driver.pending or not driver.connection.replies.empty():
                pitch.tick()
            screen = self.window.current()
            if isinstance(screen, ChooseScreen):
                self.key(Qt.Key.Key_C)
            elif type(screen).__name__ in ('BoardScreen', 'MenuScreen'):
                from goal2.tests.native_interval import to_bench
                to_bench(self.window, self.key)   # [T379] half time: the board, S15's players, the bench
            elif isinstance(screen, NativeHalfTimeScreen) and screen.phase == 'ready' and on_half_time is not None:
                if on_half_time(screen):
                    return
                self.key(Qt.Key.Key_Space)
            elif isinstance(screen, NativeBenchStopScreen) and screen.phase == 'ready':
                self.key(Qt.Key.Key_Space)
            elif ((screen is pitch and pitch.stop_box.open)
                  or (isinstance(screen, NativeReviewScreen) and screen.phase == 'ready')):
                self.key(Qt.Key.Key_Return)
        return desk, day, pitch, driver, extras, drive_stops

    @requires.need(slow=True)
    def test_a_round_with_two_selected_extras_plays_and_publishes(self):
        desk, day, pitch, driver, extras, drive_stops = self.open_round_with_extras()
        self.until(lambda: day.phase == 'complete', step=drive_stops, limit=600)
        self.key(Qt.Key.Key_Return)
        self.until(lambda: day.phase == 'after_results', step=drive_stops)
        self.acknowledge(desk, day, 0)
        self.assertEqual(desk.model.campaign.squad_capacity, 22)
        self.assertEqual(len(desk.model.campaign.extra_squad), 2)


if __name__ == '__main__':
    unittest.main()
