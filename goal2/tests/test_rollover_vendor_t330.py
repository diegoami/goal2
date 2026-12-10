"""T330: the year rollover vendored (upstream T144, goal2-archaeology #748, merged at c6421600).

[confirmed: goal2-archaeology docs/handover/T144.md, E042 at c6421600] The press that plays stage 4's or stage 8's last
round goes on through stage_end 1771:8208, yearly_ageing's year branch, run_stage 76B1 and 60CB, and returns
`complete`: there is no `deferred-rollover` stop any more. E042 proved the crossing press equal to the original on the
whole state and both seasons press by press; T170d/e/f prove goal2's sealed season against the Core.

This module checks that goal2's season runs on across the year:

- `Crossing` (the T111 knockout save, CASES[2], Unicorn only to read the save): two presses in a PyPy child cross
  stage 4 into stage 5, the year word +1, both `complete`, and a third press plays on. On `main` the second press
  returns `deferred-rollover` and the third repeats it.
- `CrossedDesk`: the window opens the crossed career's save on the native desk, and its Play starts a round; an old
  save that ends with the deferred row is refused with OLD_BOUNDARY, the control being the same save one press
  earlier, which loads.
- `Seasons` (a milestone proof, GOAL2_SLOW=1 and GOAL2_MILESTONE=1, about 40 minutes): under PyPy with Unicorn and
  every open of GOAL.EXE denied, a native career from `route.new_game` is played by `SeasonSession.press()` to its
  crossing, 4 -> 5 from the DOS 1990 start (season 1992) and 8 -> 2 from the DOS 1992 start (season 1994), with E042's
  harness policy for a refused eleven (the vendored route_team.choose_eleven, answered at the pre-match decision),
  and one press more plays on.
"""
import io
import json
import os
import shutil
import subprocess
import time
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from goal2.game.engine_python import engine_python
from goal2.tests import pypy_engine, requires
from goal2.tests import test_season_1992_t170e as stage_two

ROOT = Path(__file__).resolve().parents[2]
GAME, CURSOR, COUNT, YEAR, SEASON, STAGE = 0xA923, 0x26, 0x28, 0x38, 0x3A, 0x3C    # [confirmed: views.py, route.py]


def facts(state, tables):
    """The game record's stage, year word (+0x38), season (+0x3A), cursor and count."""
    from goal2.engine.original_match.image import Image
    image = Image.from_state(state, tables)
    game = image.far(GAME)
    word = lambda offset: int.from_bytes(image.memory[game + offset:game + offset + 2], 'little')
    return dict(stage=image.memory[game + STAGE], year=word(YEAR), season=word(SEASON), cursor=word(CURSOR),
                count=word(COUNT))


def crossing_presses(state, presses):
    """[PyPy child] `presses` presses of SeasonSession.press() from `state`, each held match played with the default
    answers; returns [(status, call number, facts before, facts after, input state, output state)]."""
    import sys
    assert sys.implementation.name == 'pypy'
    from goal2.game import engine_tables, watched_match
    from goal2.game.season import SeasonSession
    tables = engine_tables.load()
    session = SeasonSession(state, tables)
    out = []
    for _ in range(presses):
        before, start = facts(session.state, tables), session.state
        step = session.press()
        while step.status == 'match':
            watched_match.consume_match(session.pending_match)
            step = session.resume(session.pending_match)
        out.append((step.status, step.call_number, before, facts(session.state, tables), start, session.state))
    return out


_CROSSING = {}


def crossed():
    """The T111 knockout case (stage 4 from its second-to-last round), pressed three times in PyPy."""
    if 'presses' not in _CROSSING:
        from goal2.tests.season_oracle import component_of
        from goal2.tests.test_season_oracle_t170d import CASES, GOAL_DAT, checkpoint
        from goal2.engine.original_match.image import Image
        from goal2.game import engine_tables
        state = Image.from_bytes(component_of(checkpoint(CASES[2]), GOAL_DAT)).state(engine_tables.load())
        _CROSSING['presses'] = pypy_engine.call(__name__ + ':crossing_presses', state, 3)
    return _CROSSING['presses']


def campaign_after(presses, count):
    """The committed campaign after the first `count` presses, its ledger the published calls."""
    from goal2.game.season import canonical_hash
    from goal2.game.season_publication import PublishedCall, SeasonCampaign
    ledger = tuple(PublishedCall(call, status, canonical_hash(start), canonical_hash(end))
                   for status, call, _, _, start, end in presses[:count])
    return SeasonCampaign.from_committed(presses[count - 1][5], ledger)


def t111_needs():
    from goal2.tests.test_season_oracle_t170d import ARTIFACTS
    return dict(modules=('unicorn',), files=(ARTIFACTS[2]['name'], 'GOAL.DAT'))


@requires.need(**t111_needs())
class Crossing(unittest.TestCase):
    def test_the_last_knockout_round_crosses_into_stage_5_and_the_next_press_plays_on(self):
        presses = crossed()
        statuses = [status for status, *_ in presses]
        print('T330_CROSSING ' + json.dumps([(s, c, b, a) for s, c, b, a, _, _ in presses], sort_keys=True), flush=True)
        self.assertEqual(statuses[:2], ['complete', 'complete'])
        (_, _, b1, a1, _, _), (_, call, b2, a2, _, crossing), (status, after_call, b3, a3, start3, end3) = presses
        self.assertEqual((b1['stage'], a1['stage']), (4, 4))
        self.assertEqual((b2['stage'], a2['stage']), (4, 5))
        self.assertEqual(a2['year'], b2['year'] + 1)
        self.assertLess(b2['cursor'], a2['cursor'])
        self.assertEqual(call, 2)
        # the next press is a new call from the crossed state, and it changes it
        self.assertEqual((after_call, b3), (3, a2))
        self.assertIs(type(status), str)
        self.assertNotEqual(status, 'deferred-rollover')
        self.assertEqual(start3, crossing)
        self.assertNotEqual(end3, crossing)
        self.assertEqual(a3['stage'], 5)


@requires.need(**dict(t111_needs(), modules=('unicorn', 'PySide6')))
class CrossedDesk(unittest.TestCase):
    def setUp(self):
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.ui.window import Window
        self.app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.target.data.mkdir()
        for name, _ in data_setup.TEMPLATE_MANIFEST:
            shutil.copyfile(requires.CACHE / name, self.target.data / name)
        self.window = Window(self.target)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def key(self, key):
        from PySide6.QtTest import QTest
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def test_the_crossed_career_opens_on_the_desk_and_plays(self):
        from PySide6.QtCore import Qt
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.ui import saves
        from goal2.ui.native_desk import NativeDeskScreen
        from goal2.ui.native_match_day import NativeMatchOpening
        from goal2.ui.s02_start import StartScreen
        owner = NativeSaveOwner(campaign_after(crossed(), 2))
        saves.write(owner, self.target.saves, 'Crossed')
        self.assertIsInstance(self.window.start_native(), StartScreen)
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        self.assertIsInstance(desk, NativeDeskScreen)
        view = desk.model.desk_view()
        self.assertEqual((view.status, view.stage, view.revision), ('complete', 5, 2))
        self.assertNotIn('Annual rollover', desk.note.text())
        option = next(o for o in desk.options if o.enter == 'Play next game')
        self.assertTrue(option.isEnabled())
        desk.highlight(desk.options.index(option))
        self.key(Qt.Key.Key_Return)
        self.assertIsInstance(self.window.current(), NativeMatchOpening)
        day = desk.native_round
        self.assertIsNotNone(day)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        end = time.monotonic() + 15
        while not day.native.disposed:
            self.assertLess(time.monotonic(), end, 'the round did not close')
            self.app.processEvents()
            time.sleep(.01)
        self.assertEqual(desk.model.desk_view(), view)


@requires.need(**t111_needs())
class OldBoundarySave(unittest.TestCase):
    def test_an_old_save_at_the_boundary_is_refused_and_the_same_save_a_press_earlier_loads(self):
        """[designed: T330 Scope 3] A save written before T330 can end with a same-state 'deferred-rollover' row (the
        last knockout round, then the stop before stage_end): the original never returns to the menu there, so it is
        refused at load with OLD_BOUNDARY. The control is that save without the row, one press earlier, which loads."""
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season import canonical_hash
        from goal2.game.season_publication import OLD_BOUNDARY
        from goal2.ui import saves
        from goal2.tests.test_season_oracle_t170d import GOAL_DAT
        with TemporaryDirectory() as folder:
            control = saves.write(NativeSaveOwner(campaign_after(crossed(), 1)), Path(folder), 'Before')
            loaded = saves.load(control, GOAL_DAT, native=True)
            self.assertEqual(loaded.campaign.revision, 1)
            old = Path(folder) / ('Old' + control.suffix)
            with zipfile.ZipFile(control) as source, zipfile.ZipFile(old, 'w') as target:
                for item in source.infolist():
                    data = source.read(item)
                    if item.filename == saves.NATIVE_SESSION:
                        document = json.loads(data)
                        last = document['published'][-1]
                        document['published'].append(dict(last, call_number=last['call_number'] + 1,
                                                          status='deferred-rollover',
                                                          input_hash=last['output_hash']))
                        document.pop('sha256')
                        data = json.dumps(dict(document, sha256=canonical_hash(document))).encode('ascii')
                    target.writestr(item, data)
            with self.assertRaises(saves.SaveError) as caught:
                saves.load(old, GOAL_DAT, native=True)
            self.assertIn(OLD_BOUNDARY, str(caught.exception))


# --- the milestone proof: two native careers from route.new_game to their crossings ----------------------------------

SEASON_CHILD = r'''
import builtins, io, json, os, sys, time
from pathlib import Path
assert sys.implementation.name == 'pypy' and sys.version_info[:2] == (3, 11)
root = Path(sys.argv[1]); sys.path.insert(0, str(root))
original_import = builtins.__import__
def deny_import(name, *args, **kw):
    if name == 'unicorn' or name.startswith('unicorn.'):
        raise ImportError('Unicorn denied (T330)')
    return original_import(name, *args, **kw)
builtins.__import__ = deny_import
refused = []
real_open, real_os_open = builtins.open, os.open
def guard(path):
    if isinstance(path, (str, bytes, os.PathLike)) and os.path.basename(os.fsdecode(path)).upper() == 'GOAL.EXE':
        refused.append(os.fsdecode(path)); raise PermissionError('GOAL.EXE denied (T330)')
def b_open(file, *a, **k):
    guard(file); return real_open(file, *a, **k)
def o_open(path, *a, **k):
    guard(path); return real_os_open(path, *a, **k)
builtins.open = io.open = b_open
os.open = o_open
from goal2.engine.original_match import route
from goal2.engine.original_match.route_team import choose_eleven
from goal2.game import engine_tables
from goal2.game.season import SeasonSession, canonical_hash
from goal2.engine.original_match.image import Image
def facts(state, tables):
    image = Image.from_state(state, tables)
    game = image.far(0xA923)
    word = lambda offset: int.from_bytes(image.memory[game + offset:game + offset + 2], 'little')
    return dict(stage=image.memory[game + 0x3C], year=word(0x38), season=word(0x3A), cursor=word(0x26),
                count=word(0x28))
tables = engine_tables.load()
began = time.monotonic()
state = route.new_game(Path(sys.argv[2]).read_bytes(), tables, date=sys.argv[3], time=(10, 37, 12, 34), country=7,
                       manager_name='b')
session = SeasonSession(state, tables, route.Keys(dict(route.DEFAULT_KEYS)))
rows, crossing = [dict(press=0, facts=facts(state, tables), seconds=round(time.monotonic() - began, 1))], None
for number in range(1, int(sys.argv[4]) + 1):
    began = time.monotonic()
    before, start = facts(session.state, tables), canonical_hash(session.state)
    step = session.press()
    matches, swaps = 0, []
    while step.status == 'match':
        match = session.pending_match
        match.configure_route_entry(pre_match_edits=True)
        for event in match.events():
            if event.kind == 'decision' and event.data.get('context') == 'pre_match':
                squad = match._squad(match.opts['managed'])
                chosen = choose_eleven(squad, match._player)
                swaps.append([list(pair) for pair in chosen])
                match.answer(substitutions=chosen)
        matches += 1
        step = session.resume(match)
    after = facts(session.state, tables)
    rows.append(dict(press=number, status=step.status, call=step.call_number, matches=matches, swaps=swaps,
                     before=before, after=after, input_hash=start, output_hash=canonical_hash(session.state),
                     seconds=round(time.monotonic() - began, 1)))
    print(json.dumps(rows[-1], sort_keys=True), file=sys.stderr, flush=True)
    if crossing is not None:
        break
    if before['stage'] in (4, 8) and after['stage'] != before['stage']:
        crossing = number
try:
    import unicorn
    unicorn_denied = False
except ImportError:
    unicorn_denied = True
print(json.dumps(dict(rows=rows, crossing=crossing, goal_exe_opens=refused, unicorn_denied=unicorn_denied,
                      unicorn_loaded='unicorn' in sys.modules, python=sys.version.split()[0]), sort_keys=True))
'''
# [confirmed: goal2-archaeology E042 at c6421600] DOS 1990 starts the 1992 season at stage 2 and its season crosses
# stage 4 -> 5 (press 25 of the original's); DOS 1992 starts 1994 at stage 5 and crosses 8 -> 2 (press 22).
CAREERS = (('1990-10-04', 1992, 2, (4, 5)), ('1992-10-04', 1994, 5, (8, 2)))
BOUND = 60
_SEASONS = {}


def seasons():
    """Both careers, in two PyPy children beside each other; played once."""
    if 'outcome' not in _SEASONS:
        children = [subprocess.Popen([engine_python(), '-B', '-c', SEASON_CHILD, str(ROOT),
                                      str(requires.CACHE / 'GOAL.DAT'), date, str(BOUND)], cwd=ROOT,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    for date, *_ in CAREERS]
        results = [child.communicate(timeout=4 * 3600) + (child.returncode,) for child in children]
        _SEASONS['outcome'] = results
    return _SEASONS['outcome']


@stage_two.season_gate
@requires.need(files=('GOAL.DAT',), slow=True)
class Seasons(unittest.TestCase):
    def test_both_native_careers_cross_the_year_and_play_on(self):
        receipt = []
        for (date, season, stage, crossing), (out, err, code) in zip(CAREERS, seasons()):
            with self.subTest(date=date):
                self.assertEqual(code, 0, err[-3000:])
                result = json.loads(out.splitlines()[-1])
                receipt.append(dict(date=date, **result))
                rows = result['rows']
                self.assertEqual((result['goal_exe_opens'], result['unicorn_denied'], result['unicorn_loaded']),
                                 ([], True, False))
                self.assertEqual((rows[0]['facts']['season'], rows[0]['facts']['stage'], rows[0]['facts']['year']),
                                 (season, stage, 0))
                number = result['crossing']
                self.assertIsNotNone(number, 'the season did not cross within the bound')
                cross = rows[number]
                self.assertEqual(cross['status'], 'complete')
                self.assertEqual((cross['before']['stage'], cross['after']['stage']), crossing)
                self.assertEqual(cross['after']['year'], cross['before']['year'] + 1)
                self.assertTrue(all(r['status'] != 'deferred-rollover' for r in rows[1:]))
                # one press more: a new call from the crossed state, which plays on
                after = rows[number + 1]
                self.assertEqual((after['call'], after['before'], after['input_hash']),
                                 (cross['call'] + 1, cross['after'], cross['output_hash']))
                self.assertNotEqual(after['output_hash'], after['input_hash'])
                self.assertEqual(len(rows), number + 2)
        print('T330_SEASONS ' + json.dumps(receipt, sort_keys=True), flush=True)


if __name__ == '__main__':
    unittest.main()
