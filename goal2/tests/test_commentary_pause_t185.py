"""[designed: owner #597] Commentary reading pauses presentation and bridge acknowledgements."""
import copy
import os
import time
import unittest

from goal2.tests import requires
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


@requires.need(modules=('PySide6', 'pygame'), **requires.HALFTIME)
class CommentaryPause(unittest.TestCase):
    def setUp(self):
        from goal2.tests.test_ui_replay_t181 import ReplayScreens
        ReplayScreens.setUp(self)

    def space(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.keyClick(self.window, Qt.Key.Key_Space)
        self.app.processEvents()

    def mouse_space(self):
        from PySide6.QtCore import Qt
        from goal2.ui.screen import Clickable
        item = next(w for w in self.pitch.key_bar.findChildren(Clickable, 'keyItem')
                    if Qt.Key.Key_Space in w.binding.keys)
        item.clicked.emit()
        self.app.processEvents()

    def test_space_holds_bridge_poll_events_and_acknowledgements(self):
        self.controller.drawn = 7
        before = (self.bridge.polls, list(self.bridge.acks), self.controller.released)
        self.space()
        self.assertTrue(getattr(self.controller, 'commentary_paused', False))
        for _ in range(3):
            self.controller.tick(time.monotonic() + 100)
            self.pitch.tick()
        self.assertEqual((self.bridge.polls, self.bridge.acks, self.controller.released), before)
        # [owner playtest, 2026-12-03, #1058; T306] reading holds the match without a notice box over the pitch
        self.assertTrue(self.pitch.commentary_reader.isVisible())
        self.assertFalse(self.pitch.wait_box.isVisible())

    def test_mouse_resume_rebases_clock_and_restores_controls(self):
        self.space()
        self.controller.display.next_frame = 0
        # [#1047; T308] the clock frozen at the resume: the next frame is rebased to it plus one frame, exactly (comparing
        # with a later monotonic() raced Windows' coarse clock)
        from unittest.mock import patch
        with patch.object(time, 'monotonic', return_value=5000.0):
            self.mouse_space()
        self.assertFalse(getattr(self.controller, 'commentary_paused', False))
        self.assertAlmostEqual(self.controller.display.next_frame, 5000.0 + 1 / self.controller.display.pitch_rate)
        self.assertEqual(self.pitch.enter_text.text(), 'Bench')
        self.assertTrue(self.pitch.wait_box.isHidden())

    def test_space_opens_a_commentary_that_scrolls_back_through_the_whole_match(self):
        """[confirmed: match-commentary.png, `↑↓,Pgup,Pgdn,Home,End-view commentary` and `Esc-play`; owner playtest,
        2026-12-03, #1058; T306] Reading keeps every line of the match: ↑↓ a line, PgUp/PgDn a page, Home the first,
        End the newest; Esc plays on; no notice box covers the pitch while reading."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from goal2.tests.ui_assertions import assert_fits
        self.pitch.lines = [f"{i // 10}′ line {i}" for i in range(200)]
        long_line = "19′ " + "A long commentary line " * 4
        self.pitch.lines[-2] = long_line
        self.pitch.line_teams = [i % 2 for i in range(200)]
        self.space()
        panel = self.pitch.commentary_reader
        self.assertEqual(panel.geometry().top(), self.pitch.pitch.geometry().top())
        self.assertEqual(panel.geometry().bottom(), self.pitch.pitch.geometry().bottom())
        self.assertGreater(panel.width(), self.pitch.live_commentary.width())
        newest = [label.text() for label in self.pitch.commentary_entries]
        self.assertEqual(newest[-1], "19′ line 199", "opens at the newest line")
        self.assertEqual(newest, self.pitch.lines[-len(newest):], "one uninterrupted entry per row")
        assert_fits(self, self.window)
        self.assertFalse(self.pitch.wait_box.isVisible(), "no PAUSED box over the pitch")
        texts = self.pitch.key_texts()
        self.assertIn((("↑↓,PgUp,PgDn,Home,End",), "view commentary"), texts)
        self.assertIn((("Esc",), "play"), texts)
        self.assertNotIn("display", [text for _, text in texts], "↑↓ scroll while reading")
        page = len(newest)
        def key(k):
            QTest.keyClick(self.window, k)
            self.app.processEvents()
            return [label.text() for label in self.pitch.commentary_entries]
        self.assertEqual(key(Qt.Key.Key_Up)[-1], long_line)
        # a page keeps one line of the last for context
        self.assertEqual(key(Qt.Key.Key_PageUp)[-1], f"{(199 - page) // 10}′ line {199 - page}")
        self.assertEqual(key(Qt.Key.Key_Home)[0], "0′ line 0", "Home: the match's first line")
        self.assertEqual(key(Qt.Key.Key_End)[-1], "19′ line 199")
        self.assertEqual(key(Qt.Key.Key_Down)[-1], "19′ line 199", "never past the newest")
        self.assertIn(self.pitch.side_tone(1), self.pitch.commentary_entries[-1].styleSheet())
        self.assertEqual(self.bridge.pauses, 0)
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.app.processEvents()
        self.assertFalse(getattr(self.controller, 'commentary_paused', False), "Esc plays on")
        texts = self.pitch.key_texts()
        self.assertIn((("Esc",), "bench"), texts, "after reading, Esc is the bench again")
        self.assertIn("display", [text for _, text in texts])

    def test_enter_resumes_and_live_game_actions_do_not_bypass_reading_pause(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        self.space()
        self.pitch.request_bench()
        self.pitch.quick_result()
        self.assertEqual(self.bridge.pauses, 0)
        self.assertFalse(self.controller.quick)
        self.assertEqual(self.pitch.enter_text.text(), 'Resume match')
        QTest.keyClick(self.window, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertFalse(getattr(self.controller, 'commentary_paused', False))

    def test_replay_pause_holds_the_sample_and_resumes_in_order(self):
        from goal2.tests.test_ui_replay_t181 import frames
        rows = frames(4)
        done = []
        self.pitch.start_replay(rows, lambda: done.append(True))
        first = copy.deepcopy(self.pitch.replay.frame)
        self.pitch.painted(first['sequence'])
        self.space()
        for offset in (10, 20, 30): self.pitch.replay_tick(time.monotonic() + offset)
        self.assertEqual(self.pitch.replay.frame, first)
        self.assertEqual(self.bridge.acks, [])
        self.space()
        drawn = [first]
        while self.pitch.replay is not None:
            self.pitch.replay_tick(time.monotonic() + len(drawn) + 1)
            if self.pitch.replay is not None:
                row = copy.deepcopy(self.pitch.replay.frame)
                drawn.append(row)
                self.pitch.painted(row['sequence'])
        self.assertEqual(drawn, rows)
        self.assertEqual(done, [True])
        self.assertEqual(self.bridge.acks, [])

    def test_space_mouse_cannot_bypass_a_goal_question(self):
        from goal2.tests.test_ui_replay_t181 import ReplayScreens
        ReplayScreens.goal(self)
        self.assertEqual(self.pitch.stop_box.kind, 'replay')
        self.mouse_space()
        self.assertFalse(getattr(self.controller, 'commentary_paused', False))
        self.assertTrue(self.pitch.stop_box.open)
        self.assertIsNotNone(self.controller.goal)

    def test_quick_result_reading_pause_also_holds_publication_polling(self):
        self.controller.quick = True
        self.space()
        polls = self.bridge.polls
        self.controller.tick(time.monotonic() + 100)
        self.assertEqual(self.bridge.polls, polls)
        self.assertFalse(self.controller.finished)
        self.space()
        self.assertTrue(self.controller.quick)


@requires.need(modules=('PySide6', 'pygame'), slow=True, **requires.HALFTIME)
class ActualMatchPause(unittest.TestCase):
    def test_reading_pause_preserves_actual_match_state_events_and_rng(self):
        from PySide6.QtCore import Qt
        from goal2.tests.test_ui_pitch_t166 import (app, career, open_desk, play_next,
                                                   pump, key, to_the_desk, reference,
                                                   as_shown, WAIT, pypy)
        application = app()
        pypy()
        model = career()
        window, desk = open_desk(model)
        try:
            pitch = play_next(window, desk)
            controller = pitch.controller
            fixture = model.state.campaign.next_fixture
            pump(lambda: controller.drawn >= 0, 120, 'no initial sample')
            for _ in range(2):
                key(window, Qt.Key.Key_Space)
                self.assertTrue(controller.commentary_paused)
                frozen = (controller.drawn, controller.released, controller.acked,
                          copy.deepcopy(controller.shown()), model.state.match_count)
                until = time.monotonic() + .1
                pump(lambda: time.monotonic() >= until, 5, 'reading pause')
                self.assertEqual((controller.drawn, controller.released, controller.acked,
                                  controller.shown(), model.state.match_count), frozen)
                # [owner playtest, 2026-12-03, #1058; T306, T345] reading holds the match without a notice box over the pitch
                self.assertTrue(pitch.commentary_reader.isVisible())
                self.assertFalse(pitch.wait_box.isVisible())
                key(window, Qt.Key.Key_Space)
                self.assertFalse(controller.commentary_paused)
            key(window, Qt.Key.Key_R)
            to_the_desk(window, pitch, WAIT)
            self.assertIsNone(controller.error)
            outcome = controller.outcome
            self.assertIsNotNone(outcome)
            other, uninterrupted = reference(controller.given._snapshot, controller.choices, fixture)
            self.assertEqual(outcome.result, uninterrupted.result)  # includes recorded RNG draws/digest
            self.assertEqual(outcome.memory, uninterrupted.memory)
            self.assertEqual([as_shown(e) for e in outcome.events],
                             [as_shown(e) for e in uninterrupted.events])
            self.assertEqual(model.state, other.state)
        finally:
            window.close()
            window.deleteLater()
            application.processEvents()


if __name__ == '__main__':
    unittest.main()
