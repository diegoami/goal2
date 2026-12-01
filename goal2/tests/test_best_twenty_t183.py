"""[designed: T183k/#1012] Native S08 on original later-career and refusal fixtures."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from goal2.tests import requires
from goal2.tests.test_best_twenty_finals_t183d import FIXTURE, REPORT
from goal2.tests import test_best_twenty_t183a as oracle

requires.require(modules=('PySide6', 'unicorn'), files=('GOAL.DAT',))

from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.core import Core
from goal2.core.driver import Driver
from goal2.desktop import data_setup
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.engine_python import engine_python
from goal2.game.season_publication import SeasonCampaign
from goal2.ui import saves
from goal2.ui.screen import Clickable
from goal2.ui.native_squad import NativeSquadScreen
from goal2.ui.window import Window


BUNDLE = 'g16-proof-279904b6-private.zip'
BUNDLE_HASH = '2332459f7bf64be1afd2e92fc61d81f3b9489bf9d01208a3e6ad8edb469d4cd9'

# [designed: T183k] Fence the actual child used by the native screen. The
# original oracle stays in the test parent and uses its normal inputs.
GUARDED_WORKER = """
import builtins
import io
import os
from pathlib import Path
import sys

assert sys.implementation.name == 'pypy' and sys.version_info[:2] == (3, 11)
real_import = builtins.__import__
real_open = io.open

def check_import(name, *args, **kwargs):
    if name == 'unicorn' or name.startswith('unicorn.'):
        raise ImportError('T183k Unicorn denial')
    return real_import(name, *args, **kwargs)

def check_open(file, *args, **kwargs):
    if isinstance(file, (str, bytes, os.PathLike)) and os.fsdecode(file).lower().endswith('.exe'):
        raise AssertionError('T183k executable-read denial')
    return real_open(file, *args, **kwargs)

builtins.__import__ = check_import
io.open = builtins.open = check_open
try:
    import unicorn
except ImportError as exc:
    assert str(exc) == 'T183k Unicorn denial'
else:
    raise AssertionError('Unicorn denial inactive')
for filename in ('GOAL.EXE', b'GOAL.EXE', Path('GOAL.EXE')):
    try:
        builtins.open(filename, 'rb')
    except AssertionError as exc:
        assert str(exc) == 'T183k executable-read denial'
    else:
        raise AssertionError('Executable-read denial inactive')
from goal2.engine.original_match.machine import Uc
assert Uc is None
from goal2.game.engine_server import main
raise SystemExit(main())
"""


class NativeSquadAcceptance(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.window = Window(self.target)
        self.window.resize(1440, 900)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def driver(self, raw):
        driver = Driver(Core.load(raw, goal_dat=requires.CACHE / 'GOAL.DAT'))
        self.assertEqual(driver.wait.kind, 'manager-menu')
        return driver

    def annual(self, number):
        bundle = requires.CACHE / BUNDLE
        self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), BUNDLE_HASH)
        with ZipFile(bundle) as archive:
            return archive.read(f'.cache/T123-proof-r2/annual-{number}.g2core')

    def native_state(self, driver):
        return Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())

    def open_squad(self, initial):
        owner = NativeSaveOwner(SeasonCampaign(initial))
        self.window.open_career(owner)
        QTest.keyClick(self.window, Qt.Key.Key_Space)
        page = self.window.current()
        self.assertIsInstance(page, NativeSquadScreen)
        return owner, page

    def ask(self, page, *, pointer=False):
        with patch('goal2.game.engine_python.worker_command', return_value=[engine_python(), '-c', GUARDED_WORKER]):
            if pointer:
                key = next(item for item in page.key_bar.findChildren(Clickable, 'keyItem')
                           if item.binding.text == 'assistant')
                QTest.mouseClick(key, Qt.MouseButton.LeftButton)
            else:
                QTest.keyClick(self.window, Qt.Key.Key_Insert)
            self.assertIsNotNone(page._assistant_token)
            pulses = []
            pulse = QTimer()
            pulse.timeout.connect(lambda: pulses.append(True))
            pulse.start(5)
            try:
                deadline = time.monotonic() + 40
                while page._assistant_token is not None and time.monotonic() < deadline:
                    QTest.qWait(5)
                self.assertIsNone(page._assistant_token, 'native assistant did not settle')
                self.assertTrue(pulses, 'Qt timer did not run during the assistant request')
            finally:
                pulse.stop()

    def capture(self, name):
        folder = os.environ.get('GOAL2_ASSISTANT_EVIDENCE_DIR')
        if folder:
            self.app.processEvents()
            self.assertTrue(self.window.grab().save(str(Path(folder) / name)))

    @requires.need(slow=True, files=(BUNDLE,))
    def test_later_career_same_page_repeat_keeps_original_order(self):
        from goal2.core.screens import INSERT, LEFT, RIGHT

        driver = self.driver(self.annual(1))
        owner, page = self.open_squad(self.native_state(driver))
        driver.goto('select-squad')
        for action in ('pointer', 'repeat', 'after browsing the pool'):
            with self.subTest(action=action):
                if action == 'after browsing the pool':
                    # [confirmed: T183l] The pane round trip preserves the original roster.
                    driver.press(RIGHT, expect=('select-squad-pool',))
                    driver.press(LEFT, expect=('select-squad',))
                    QTest.keyClick(self.window, Qt.Key.Key_Right)
                    QTest.keyClick(self.window, Qt.Key.Key_Left)
                driver.press(INSERT, expect=('select-squad',))
                expected = oracle.records(Image.from_memory_component(driver.wait.state.memory_component()))
                self.ask(page, pointer=action == 'pointer')
                self.assertIs(self.window.current(), page)
                actual = oracle.records(Image.from_state(owner.campaign.state, engine_tables.load()))
                for field in expected:
                    self.assertTrue(actual[field] == expected[field], field)
                self.assertEqual([row['id'] for row in page.rows('squad')], expected['squad'])
        self.assertIn('No stronger players found', page.note.text())

    @requires.need(slow=True, files=(BUNDLE,))
    def test_later_career_pointer_and_reopened_insert_equal_original_records(self):
        raw = self.annual(1)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         'f3edb478fb566c7a4437cba570b8719ab0510ec022f285fa056bdb7591173d48')
        driver = self.driver(raw)
        tables = engine_tables.load()
        for pointer in (True, False):
            with self.subTest(pointer=pointer):
                # [confirmed: T183k/#1013] Leaving the reference page changes pool order.
                # Start each action from the same boundary and keep same-page repeat separate.
                initial = self.native_state(driver)
                expected = oracle.OriginalAction().compare(driver)
                self.assertTrue(expected['allowed'])
                owner, page = self.open_squad(initial)
                self.ask(page, pointer=pointer)
                actual = oracle.records(Image.from_state(owner.campaign.state, tables))
                self.assertEqual(actual, oracle.records(Image.from_state(expected['state'], tables)))
                self.assertEqual([row['id'] for row in page.rows('squad')], expected['squad'])
                self.assertEqual([row['id'] for row in page.rows('pool')], expected['pool'])
                self.assertEqual(len(set(actual['squad'] + actual['pool'])), 100)
                if pointer:
                    self.capture('native-assistant-later.png')
                else:
                    self.assertEqual(expected['recruited'], [])
                    self.assertIn('No stronger players found', page.note.text())

    @requires.need(files=(FIXTURE,))
    def test_finals_insert_refusal_preserves_committed_native_career(self):
        raw = (requires.CACHE / FIXTURE).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), json.loads(REPORT.read_text())['fixture']['sha256'])
        self.check_refusal(self.driver(raw), 'finals', 'Cannot alter squad during finals.')
        self.capture('native-assistant-finals.png')

    @requires.need(slow=True, files=(BUNDLE,))
    def test_tour_pointer_refusal_preserves_committed_native_career(self):
        from goal2.tests.eleven_repair import fix_eleven

        driver = self.driver(self.annual(3))
        oracle.OriginalAction().compare(driver)
        driver.play_round(fix_eleven=fix_eleven, on_taker=lambda *_: 13, on_replay=lambda *_: False)
        self.check_refusal(driver, 'tour', 'Cannot alter squad whilst on tour.', pointer=True)
        self.capture('native-assistant-tour.png')

    def check_refusal(self, driver, reason, message, *, pointer=False):
        initial = self.native_state(driver)
        expected = oracle.OriginalAction().compare(driver)
        self.assertFalse(expected['allowed'])
        self.assertEqual(expected['refusal'], reason)
        owner, page = self.open_squad(initial)
        saves.write(owner, self.target.saves, f'{reason} refusal')
        self.assertFalse(owner.unsaved)
        self.ask(page, pointer=pointer)
        self.assertIn(message, page.note.text())
        self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))
        self.assertFalse(owner.unsaved)
