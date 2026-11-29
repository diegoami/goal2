"""[designed: T170bo] The original Desk team editor versus a detached PyPy toggle."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import views
from goal2.core.screens import ESCAPE, RETURN
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match import Image, port
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.pypy_engine import call
from goal2.tests.test_best_twenty_t183a import records
from goal2.tests.test_core_team_t107 import start
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.ui import saves


def native(state, element, wrong_bit=False):
    from copy import deepcopy
    import io
    import sys
    from goal2.engine.original_match.machine import Uc
    from goal2.game.native_team_tactic import toggle_team_tactic

    assert sys.implementation.name == 'pypy' and Uc is None
    before = deepcopy(state)
    original_open = io.open
    original_load = port.load

    def no_exe(file, *args, **kwargs):
        if str(file).lower().endswith('.exe'):
            raise AssertionError('the native team tactic must not read GOAL.EXE')
        return original_open(file, *args, **kwargs)

    def load(specs):
        if wrong_bit and specs == ['all']:
            return original_load(['all', 'menus.tactics-adjacent-bit'])
        return original_load(specs)

    with patch('builtins.open', no_exe), patch('io.open', no_exe), patch.object(port, 'load', load):
        result = toggle_team_tactic(state, element)
    assert before == state
    return result


class Guards(unittest.TestCase):
    def test_invalid_elements_and_inactive_contexts_are_pure_refusals(self):
        from goal2.game.native_team_tactic import toggle_team_tactic

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        state = image.state(tables)
        with patch('goal2.game.native_team_tactic.PortMachine', side_effect=AssertionError('port entered')):
            for element in (True, 0, 9, '1', 1.0, None):
                with self.subTest(element=element), self.assertRaisesRegex(ValueError, '1 through 8'):
                    toggle_team_tactic(state, element)
            for offset, reason in ((0xC1E, 'manager boundary'), (0xC1F, 'manager boundary'),
                                   (0xC20, 'viewing only')):
                altered = Image.from_bytes(reference_raw())
                altered.memory[altered.DS * 16 + offset] = 1
                with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, reason):
                    toggle_team_tactic(altered.state(tables), 1)
            game = image.far(0xA923)
            image.memory[game + 0x47 + image.memory[game + 1]] = 1
            with self.assertRaisesRegex(ValueError, 'active native manager'):
                toggle_team_tactic(image.state(tables), 1)

    def test_wrong_original_toggle_target_cannot_be_acknowledged(self):
        image = Image.from_bytes(reference_raw())
        with self.assertRaisesRegex(RuntimeError, 'original team tactic did not toggle the selected element'):
            call(__name__ + ':native', image.state(engine_tables.load()), 1, wrong_bit=True)


@requires.need(modules=('unicorn',), files=('e006-r0001-main.sav', 'GOAL.DAT'))
class Original(unittest.TestCase):
    def test_all_eight_direct_desk_tactics_match_and_publish_named_save(self):
        driver = start()
        tables = engine_tables.load()
        for element in range(1, 9):
            with self.subTest(element=element):
                source = Image.from_memory_component(driver.wait.state.memory_component())
                state = source.state(tables)
                source_records = records(source)
                initial = views.team_tactics(driver.wait.state)
                answer = call(__name__ + ':native', state, element)
                # [confirmed: 000E:7628–7667, T156-R1 step 33] Drive the retained direct
                # Desk shortcut. Driver's catalogue omits this key; Core receives it directly.
                wait = driver.core.press(ord('t'))
                self.assertEqual(wait.kind, 'team-tactics')
                target = next(row['row'] for row in initial['rows'] if row['element'] == element)
                for _ in range(8):
                    if wait.view['row'] == target:
                        break
                    wait = driver._move(wait.view['row'], target, expect=('team-tactics',))
                self.assertEqual(wait.view['row'], target)
                wait = driver.press(RETURN, expect=('team-tactics',))
                changed = views.team_tactics(wait.state)
                self.assertEqual(changed['byte'], initial['byte'] ^ (1 << (element - 1)))
                driver.press(ESCAPE, expect=('manager-menu',))

                original = Image.from_memory_component(driver.wait.state.memory_component())
                candidate = Image.from_state(answer['state'], tables)
                actual = records(candidate)
                self.assertEqual(actual, records(original))
                for key in ('squad', 'pool', 'players', 'managers', 'game', 'seeds'):
                    self.assertEqual(actual[key], source_records[key], key)
                self.assertEqual(candidate.rd(0xD8E), source.rd(0xD8E))
                self.assertEqual(candidate.rd(0xC1A, 1), original.rd(0xC1A, 1))
                self.assertEqual((answer['country'], answer['element']), (initial['country'], element))
                self.assertIs(answer['enabled'], not next(row['on'] for row in initial['rows']
                                                          if row['element'] == element))

        campaign = SeasonCampaign(state)
        row = campaign.publish_management(answer['state'], action='team-tactic', revision=0,
                                          input_hash=answer['input_hash'], output_hash=answer['output_hash'])
        with TemporaryDirectory() as directory:
            file = saves.write(NativeSaveOwner(campaign), directory, 'Team tactics')
            loaded = saves.load(file, Path(directory) / 'unused', native=True)
            self.assertEqual(loaded.campaign.committed_snapshot(), (answer['state'], (row,)))
