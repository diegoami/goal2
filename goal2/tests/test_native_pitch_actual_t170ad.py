"""[designed: T170ad/#814] Actual retained PyPy Match through real S17."""
import copy
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.tests import requires,pypy_engine
requires.require(modules=('PySide6',))
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from goal2.data.goaldat import load
from goal2.desktop import data_setup
from goal2.desktop.model import DesktopModel
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.native_season import NativeSeasonOwner
from goal2.game.season import canonical_hash
from goal2.tests import test_native_driver_actual_t170ac as driver_proof
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.tests.test_season_news_wire_t170t import digest
from goal2.ui import theme
from goal2.ui.native_pitch import NativePitchScreen
from goal2.ui.screen import Screen
from goal2.ui.window import Window
from goal2.tests.ui_assertions import assert_fits

ROOT=Path(__file__).resolve().parents[2]


@requires.need(files=('GOAL.DAT',))
class NativeWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([]);theme.install(cls.app)

    def test_held_widgets_to_native_pitch_pause_reading_and_covered_close(self):
        from goal2.tests.test_native_season_window_t170aa import Screens
        Screens.setUpClass()
        case=Screens('test_actual_owner_enters_widgets_edits_current_xi_and_transfers_captain_once')
        self.addCleanup(case.doCleanups)
        with patch('goal2.tests.test_native_season_window_t170aa.NativeSeasonOwner',
                   side_effect=lambda owner,state:NativeSeasonOwner(owner,state,frames=True)):
            case.setUp()
        seen=[];failures=[]
        def decision(s,d):
            seen.append(d['event']['data']['context'])
            s.answer_native(d['decision'],{'taker':None} if seen[-1]=='set_piece' else {})
        screens=[];original_handoff=case.flow.on_handoff
        def handoff(flow,packet,prefs):
            original_handoff(flow,packet,prefs)
            screen=NativePitchScreen(case.win,case.owner,case.native,connection=case.handoffs[0][0],
                on_decision=decision,on_goal=lambda s,e:s.release_goal(),on_complete=lambda s:None,
                on_failure=lambda s,e:failures.append(e))
            screens.append(screen);case.win.push(screen)
        case.flow.on_handoff=handoff
        case.test_actual_owner_enters_widgets_edits_current_xi_and_transfers_captain_once()
        screen=screens[0];self.addCleanup(screen.closing)
        def responsive():
            self.app.processEvents();self.assertEqual(failures,[])
        case.until(lambda:screen.controller.driver.painted_sequence>=9,responsive)
        assert_fits(self,case.win);self.assertTrue(screen.pitch.painted)
        QTest.keyClick(case.win,Qt.Key.Key_Space);self.app.processEvents()
        count=len(screen.controller.driver.frames)
        for _ in range(20):screen.tick();self.app.processEvents()
        self.assertEqual(len(screen.controller.driver.frames),count)
        QTest.keyClick(case.win,Qt.Key.Key_Return);self.app.processEvents()
        self.assertTrue(screen.controller.request_bench())
        case.until(lambda:'pause' in seen,responsive)
        self.assertEqual(failures,[]);self.assertEqual(case.native.pid,case.pid)
        self.assertEqual(case.native.shared.engine.generation,1);self.assertEqual(case.owner.state,case.before)
        case.win.push(Screen(case.win));case.win.leaving=True;case.win.close()
        case.until(lambda:case.native.disposed,limit=15)
        self.assertEqual(case.owner.state,case.before);case.owner.confirm.assert_not_called()

    @requires.need(slow=True)
    def test_full_painted_native_ui_consumer_matches_sdk_and_explicit_resume(self):
        self.play_to_resume()

    @requires.need(slow=True)
    def test_native_goal_recording_preserves_the_full_match_and_resume(self):
        # [confirmed: T170ce] Uninterrupted play from this fixture scores in the second half.
        self.play_to_resume(goal_seed=12345)

    def play_to_resume(self, *, goal_seed=None):
        from goal2.core.views import Memory
        from goal2.tests.test_native_desk_t170ba import fixture_owner
        from goal2.ui.native_desk import NativeDeskScreen
        from goal2.ui.s15_match_menu import SavedGoalMenu

        raw = reference_raw()
        image = Image.from_bytes(raw)
        if goal_seed is not None:
            # [confirmed: F004] DS:7B62 is the match seed word.
            offset = image.DS * 16 + 0x7B62
            image.memory[offset:offset + 2] = goal_seed.to_bytes(2, 'little')
        expected = pypy_engine.call('goal2.tests.test_native_driver_actual_t170ac:direct',
                                    image.memory_component(), pause_at_start=goal_seed is None)
        tmp=tempfile.TemporaryDirectory(prefix='goal2-native-pitch-');self.addCleanup(tmp.cleanup)
        model=DesktopModel(load((ROOT/'.cache/GOAL.DAT').read_bytes()),raw,Path(tmp.name)/'unused')
        before=copy.deepcopy(model.state)
        helper=driver_proof.Actual('test_complete_pause_edit_paced_driver_and_resume_equal_direct_sdk')
        self.addCleanup(helper.doCleanups)
        native,driver,prefix,boundary=helper.prepare(model,image.state(engine_tables.load()))
        win=Window(data_setup.paths(Path(tmp.name)/'data'));win.resize(1440,1080);win.push(Screen(win));win.show()
        def close():win.leaving=True;win.close();win.deleteLater();self.app.processEvents()
        self.addCleanup(close)
        answers=driver_proof.Answers();decisions=[];failures=[];completed=[]
        def decision(s,d):
            decisions.append(d['decision']);s.answer_native(d['decision'],answers(d['event']['data']))
        def complete(s):completed.append(True);s.resume_native()
        def release_goal(s, _): s.release_goal()
        on_goal = NativeDeskScreen._goal if goal_seed is not None else release_goal
        with patch('goal2.ui.native_pitch.NativeMatchDriver',return_value=driver):
            screen=NativePitchScreen(win,model,native,on_decision=decision,
                on_goal=on_goal,on_complete=complete,
                on_failure=lambda s,e:failures.append(e),connection=driver.connection,
                replay_auto=goal_seed is not None)   # [T377] Ins on: the goal questions are asked, in the original's order
        win.push(screen);screen.timer.stop();self.addCleanup(screen.closing)
        requested=[]
        def painted(seq):
            screen.painted(seq)
            if not requested:
                self.assertTrue(screen.controller.request_bench());requested.append(True)
        if goal_seed is None:
            screen.pitch.on_drawn = painted
        beats=[];timer=QTimer();timer.setInterval(2);timer.timeout.connect(lambda:beats.append(True));timer.start()
        self.addCleanup(timer.stop)
        now = time.monotonic()
        from goal2.tests.stall_guard import StallGuard, driver_progress
        guard = StallGuard(120, lambda: driver_progress(driver), clock=time.monotonic)   # [T390] a hang, not a slow machine
        goal_record = None
        played = []
        held_paint = None
        with patch('goal2.ui.native_pitch.time',SimpleNamespace(monotonic=lambda:now)):
            while not guard.stalled() and driver.status not in ('resumed','lost','closed'):
                now+=1.;screen.tick();self.app.processEvents();time.sleep(.0005)
                if screen.replay is not None:
                    sample = screen.replay.frame
                    if not played or sample['sequence'] != played[-1]['sequence']:
                        played.append(copy.deepcopy(sample))
                    self.assertEqual(driver.painted_sequence, held_paint)
                if not screen.stop_box.open:
                    continue
                if screen.stop_box.kind == 'replay':
                    if goal_record is not None:
                        screen.answer_stop_box(Qt.Key.Key_N)
                        continue
                    goal_record = copy.deepcopy(screen.goal_record)
                    held_paint = driver.painted_sequence
                    self.assertEqual(goal_record['frames'][-1]['sequence'], held_paint)
                    first = goal_record['frames'][0]['sequence']
                    self.assertEqual(goal_record['frames'], driver.frames[first:held_paint + 1])
                    self.assertEqual(goal_record['scorer'],
                                     Memory(image).raw_player_name(screen.controller.goal['data']['player']))
                    screen.answer_stop_box(Qt.Key.Key_Y)
                    # [T377; confirmed: 0791:0C65, T156-R1 step 176] the save question comes before the replay
                    self.assertIsNone(screen.replay)
                    self.assertEqual(screen.stop_box.kind, 'save-goal')
                elif screen.stop_box.kind == 'save-goal':
                    self.assertEqual(driver.painted_sequence, held_paint)
                    self.assertEqual(played, [])
                    screen.answer_stop_box(Qt.Key.Key_Y)
                    QTest.keyClicks(win, 'Native winner')
                    QTest.keyClick(win, Qt.Key.Key_Return)
                    self.assertIs(win.current(), screen)
                    played.append(copy.deepcopy(screen.replay.frame))
                else:
                    screen.answer_stop_box(Qt.Key.Key_Return)
        self.assertEqual(failures,[]);self.assertEqual(driver.status,'resumed',driver.error)
        self.assertEqual(completed,[True]);self.assertEqual(len(decisions),len(set(decisions)))
        self.assertGreater(len(beats),2);self.assertEqual(driver.painted_sequence,len(driver.frames)-1)
        observations=native.take_observations()
        self.assertEqual(len(observations),1)
        self.assertEqual((driver.boundary_status,native.status),('boundary','boundary'))
        actual=dict(events_hash=digest(prefix+driver.events),frames_hash=digest(driver.frames),
            events=len(prefix+driver.events),frames=len(driver.frames),state_hash=canonical_hash(native.boundary_state),
            observation_hash=digest(observations[0]['observation']),status=observations[0]['observation']['status'],
            pauses=driver.pause_requests,edited=answers.edited)
        for key,value in actual.items():self.assertEqual(value,expected[key],key)
        self.assertEqual(model.state,before);self.assertEqual(native.shared.engine.generation,1)
        self.assertFalse(screen.timer.isActive());self.assertEqual(native.take_observations(),[])
        print('T170AD_FULL '+json.dumps(actual,sort_keys=True),flush=True)
        if goal_seed is None:
            return
        self.assertIsNotNone(goal_record, 'the reference match must produce a watched goal')
        self.assertEqual(played, goal_record['frames'], 'the replay shows every recorded frame')
        desk = win.open_career(fixture_owner(raw))
        QTest.keyClick(win, Qt.Key.Key_F3)
        QTest.keyClick(win, Qt.Key.Key_Return)
        menu = win.current()
        self.assertIsInstance(menu, SavedGoalMenu)
        self.assertEqual(menu.record['data'], goal_record)
        QTest.keyClick(win, Qt.Key.Key_Return)
        self.assertEqual(win.current().replay.frames, played)
        for _ in range(3):
            QTest.keyClick(win, Qt.Key.Key_Escape)
        self.assertIs(win.current(), desk)
