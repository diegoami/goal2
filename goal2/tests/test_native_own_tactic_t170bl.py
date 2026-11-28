"""[designed: T170bl] Standalone original T/Enter and persisted personal tactics."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import Core
from goal2.core.driver import Driver
from goal2.core.screens import RETURN
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match import Image
from goal2.engine.original_match.image import COUNTRIES_PTR, COUNTRY_SIZE, PLAYERS_PTR, PLAYER_SIZE
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.pypy_engine import call
from goal2.tests.test_best_twenty_t183a import records
from goal2.tests.test_core_team_t107 import start
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.ui import saves


def native(state, player, element):
    from copy import deepcopy
    import io
    import sys
    from goal2.engine.original_match.machine import Uc
    from goal2.game.native_own_tactic import cycle_own_tactic

    assert sys.implementation.name == 'pypy' and Uc is None
    before = deepcopy(state)
    original_open = io.open

    def no_exe(file, *args, **kwargs):
        if str(file).lower().endswith('.exe'):
            raise AssertionError('the standalone tactic producer must not read GOAL.EXE')
        return original_open(file, *args, **kwargs)

    with patch('builtins.open', no_exe), patch('io.open', no_exe):
        result = cycle_own_tactic(state, player, element)
    assert before == state
    return result


class Guards(unittest.TestCase):
    def test_invalid_words_rows_and_held_mode_do_not_invoke_the_port(self):
        from goal2.game.native_own_tactic import cycle_own_tactic

        image = Image.from_bytes(reference_raw())
        tables = engine_tables.load()
        row = records(image)
        player = row['squad'][1]
        foreign = next(word for word in range(1, 3061) if word not in row['squad'] + row['pool'])
        state = image.state(tables)
        with patch('goal2.game.native_own_tactic.PortMachine', side_effect=AssertionError('port entered')):
            for pick in (0, True, 3061):
                with self.subTest(pick=pick), self.assertRaisesRegex(ValueError, 'player'):
                    cycle_own_tactic(state, pick, 1)
            for element in (0, True, 5, '1'):
                with self.subTest(element=element), self.assertRaisesRegex(ValueError, '1 through 4'):
                    cycle_own_tactic(state, player, element)
            with self.assertRaisesRegex(ValueError, 'current native squad or pool'):
                cycle_own_tactic(state, foreign, 1)
            for offset in (0xC1E, 0xC1F):
                held = Image.from_bytes(reference_raw())
                held.memory[held.DS * 16 + offset] = 1
                with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'manager boundary'):
                    cycle_own_tactic(held.state(tables), player, 1)


@requires.need(modules=('unicorn',), files=('e006-r0001-main.sav', 'GOAL.DAT'))
class Original(unittest.TestCase):
    def compare(self, driver, player, element):
        tables = engine_tables.load()
        source = Image.from_memory_component(driver.wait.state.memory_component())
        state = source.state(tables)
        answer = call(__name__ + ':native', state, player, element)
        wait = driver._own_tactics(player)
        self.assertEqual(wait.view['rows'], 4)
        for _ in range(4):
            if wait.view['row'] == element:
                break
            wait = driver._move(wait.view['row'], element, expect=('own-tactics',))
        self.assertEqual(wait.view['row'], element)
        driver.press(RETURN, expect=('own-tactics',))
        driver.to_menu()
        actual_image = Image.from_state(answer['state'], tables)
        for cursor in (0xC1B, 0xF38):
            self.assertEqual(actual_image.rd(cursor), source.rd(cursor))
        original = Image.from_memory_component(driver.wait.state.memory_component())
        actual, expected = records(actual_image), records(original)
        # [confirmed: E7D9, DDCB] The original browses to the player; the host owns those cursor words.
        source_game = records(source)['game']
        game = bytearray(expected['game'])
        manager = source_game[1]
        for offset in (0x52 + 2 * manager, 0x5E + 2 * manager):
            self.assertEqual(actual['game'][offset:offset + 2], source_game[offset:offset + 2])
            game[offset:offset + 2] = source_game[offset:offset + 2]
        expected['game'] = bytes(game)
        for key in expected:
            self.assertEqual(actual[key], expected[key], key)
        self.assertEqual(answer['player'], player)
        self.assertEqual(answer['element'], element)
        value = expected['players'][PLAYER_SIZE * player + 0x0F]
        option = bool(value & (1 << (element - 1))) if value & (1 << (element + 3)) else None
        self.assertIs(answer['setting'], option)
        return state, answer

    def test_all_four_lines_on_squad_and_pool_and_one_complete_cycle(self):
        driver = start()
        squad, pool = driver._team(), driver._pool()
        for player, element in ((squad[0], 1), (squad[12], 2), (pool[-3], 3), (squad[5], 4)):
            with self.subTest(player=player, element=element):
                self.compare(driver, player, element)
        driver = start()
        player = driver._team()[1]
        for setting in (False, True, None):
            state, answer = self.compare(driver, player, 3)
            self.assertIs(answer['setting'], setting)
        campaign = SeasonCampaign(state)
        row = campaign.publish_management(answer['state'], action='player-tactic', revision=0,
                                          input_hash=answer['input_hash'], output_hash=answer['output_hash'])
        with TemporaryDirectory() as directory:
            file = saves.write(NativeSaveOwner(campaign), directory, 'Personal tactics')
            loaded = saves.load(file, Path(directory) / 'unused', native=True)
            self.assertEqual(loaded.campaign.committed_snapshot(), (answer['state'], (row,)))

    def test_controlled_foreign_pool_record_inherits_its_own_country_bit(self):
        # [designed: T170bl control] Distinct defaults expose any managed-country substitution.
        for default in (0, 1):
            with self.subTest(default=default):
                driver = start()
                player = driver._pool()[2]
                image = Image.from_memory_component(driver.wait.state.memory_component())
                managed, = image.managed_countries()
                country = managed + 1
                player_at = image.far(PLAYERS_PTR) + PLAYER_SIZE * player
                countries_at = image.far(COUNTRIES_PTR)
                driver.core.m.write(player_at, bytes([country]))
                driver.core.m.write(player_at + 0x0F, b'\x11')
                for team, bit in ((managed, 1 - default), (country, default)):
                    at = countries_at + COUNTRY_SIZE * team + 0x2D
                    driver.core.m.write(at, bytes([(image.memory[at] & ~1) | bit]))
                driver = Driver(Core.load(driver.core.save(), goal_dat=requires.CACHE / 'GOAL.DAT'))
                _, answer = self.compare(driver, player, 1)
                self.assertIsNone(answer['setting'])
                candidate = Image.from_state(answer['state'], engine_tables.load())
                self.assertEqual(candidate.players()[player][0x0F] & 0x11, default)
