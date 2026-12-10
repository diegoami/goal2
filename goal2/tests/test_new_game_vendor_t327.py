"""T327: the vendored native new game (upstream T143, goal2-archaeology #743 at 8255673f), no activation.

Under PyPy 3.11, with Unicorn and every open of GOAL.EXE denied, the vendored `route.new_game` builds a one-manager
Denmark game at its first manager menu from GOAL.DAT and the vendored tables, and the sealed `play_action` takes that
state to its pending match. [confirmed: goal2-archaeology F040, E041 Amendments 8-9, docs/handover/T143.md at
8255673f: the state equals the original's menu outside F040's excluded ranges, and its first three presses equal the
original's on the seven fields] This test checks only that the vendored copy runs here as upstream proved it."""
import json
import subprocess
import unittest
from pathlib import Path

from goal2.game.engine_python import engine_python
from goal2.tests import requires

ROOT = Path(__file__).resolve().parents[2]
DENMARK = 7         # [confirmed: goal2-archaeology tests/test_port_new_game.py at 8255673f] GOAL.DAT's country 7
# [confirmed: goal2-archaeology tests/test_port_new_game.py ThroughTitleStructure at 8255673f] the game record's word
# +0x3A is the season, the DOS year + 1 made even: DOS 1992 starts the 1994 season (stage 5)

CHILD = r'''
import builtins, io, json, os, sys
from pathlib import Path
assert sys.implementation.name == 'pypy' and sys.version_info[:2] == (3, 11)
root = Path(sys.argv[1]); sys.path.insert(0, str(root))
original_import = builtins.__import__
def deny_import(name, *args, **kw):
    if name == 'unicorn' or name.startswith('unicorn.'):
        raise ImportError('Unicorn denied (T327)')
    return original_import(name, *args, **kw)
builtins.__import__ = deny_import
refused = []
real_open, real_os_open = builtins.open, os.open
def guard(path):
    if isinstance(path, (str, bytes, os.PathLike)) and os.path.basename(os.fsdecode(path)).upper() == 'GOAL.EXE':
        refused.append(os.fsdecode(path)); raise PermissionError('GOAL.EXE denied (T327)')
def b_open(file, *a, **k):
    guard(file); return real_open(file, *a, **k)
def o_open(path, *a, **k):
    guard(path); return real_os_open(path, *a, **k)
builtins.open = io.open = b_open
os.open = o_open
from goal2.engine.original_match import route
from goal2.engine.original_match.image import Image
from goal2.engine.original_match.port.tables import load
tables = load(root / 'goal2/engine/tables')
state = route.new_game(Path(sys.argv[2]).read_bytes(), tables, date='1992-10-04', time=(10, 37, 12, 34),
                       country=int(sys.argv[3]), manager_name='Olsen')
image = Image.from_state(state, tables)
step = route.play_action(state, tables, route.Keys(dict(route.DEFAULT_KEYS)))
try:
    import unicorn
    unicorn_denied = False
except ImportError:
    unicorn_denied = True
game = image.far(0xA923)
season = int.from_bytes(image.memory[game + 0x3A:game + 0x3C], 'little')
print(json.dumps({'schema': state['schema'], 'managed': image.managed_countries(), 'season': season,
                  'step': step.status, 'goal_exe_opens': refused, 'unicorn_denied': unicorn_denied,
                  'unicorn_loaded': 'unicorn' in sys.modules}))
'''


@requires.need(files=("GOAL.DAT",))
class VendoredNewGame(unittest.TestCase):
    def test_new_game_runs_on_pypy_with_unicorn_and_goal_exe_denied(self):
        result = subprocess.run([engine_python(), '-B', '-c', CHILD, str(ROOT), str(requires.CACHE / 'GOAL.DAT'),
                                 str(DENMARK)], cwd=ROOT, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr[-3000:])
        observed = json.loads(result.stdout.splitlines()[-1])
        self.assertEqual(observed, {'schema': 'original_match.state/2', 'managed': [DENMARK],
                                    'season': 1994, 'step': 'match', 'goal_exe_opens': [],
                                    'unicorn_denied': True, 'unicorn_loaded': False})
        print('T327_NEW_GAME ' + json.dumps(observed, sort_keys=True), flush=True)


if __name__ == '__main__':
    unittest.main()
