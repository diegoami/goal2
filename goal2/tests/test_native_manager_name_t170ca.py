"""[designed: T170ca] Exact manager-name bytes against an actual original Desk F2."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import screens, views
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.assets import REFERENCE
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season import canonical_hash
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_core_team_t107 import start
from goal2.tests.test_prematch_preview_t170s import reference_raw
from goal2.ui import saves


def original_keys(driver, text, terminator=screens.RETURN):
    classify = screens._name_entry

    def desk_editor(frame, bp):
        # [confirmed: 000E:77F1/77F6 and 1771:0A1D/0A22] The same line
        # editor has its own Desk caller, which the Core catalogue omits.
        if frame.far_caller(bp) == '1771:0A22' and frame.far_caller(frame.up(bp)) == '000E:77F6':
            return 'country-select-name-entry'
        return classify(frame, bp)

    with patch.object(screens, '_name_entry', desk_editor):
        for key in (*map(ord, text), terminator):
            driver.core.queue('country-select-name-entry', key)
        return driver.core.press(screens.F2)


def fields(image):
    memory = views.Memory(image)
    index = 0x80 + memory.game(1)
    initial = memory.far(views.MANAGER_INITIALS) + index
    surname = memory.far(views.MANAGER_NAMES) + 13 * index
    return initial, surname


@requires.need(modules=('unicorn',), files=('e006-r0001-main.sav', 'GOAL.DAT'))
class Original(unittest.TestCase):
    def test_actual_f2_names_match_the_detached_records(self):
        from goal2.game.native_manager_name import rename_manager

        tables = engine_tables.load()
        for typed in ('Mira Novak', 'n lower', 'x', 'Al', 'abcdefghijklmn', 'B Ob'):
            with self.subTest(name=typed):
                driver = start()
                source = Image.from_memory_component(driver.wait.state.memory_component())
                state = source.state(tables)
                before = deepcopy(state)
                canonical = Image.from_state(state, tables)
                result = rename_manager(state, typed, manager=1)
                edited = Image.from_state(result['state'], tables)
                wait = original_keys(driver, typed)
                self.assertEqual(wait.kind, 'manager-menu')
                name = views.desk(wait.state)['manager']
                self.assertEqual(result['name'], name)
                self.assertEqual(result['manager'], 1)
                self.assertEqual(result['input_hash'], canonical_hash(state))
                self.assertEqual(result['output_hash'], canonical_hash(result['state']))
                actual = views.Memory(wait.state)
                initial, surname = fields(source)
                for address, length in ((initial, 1), (surname, 13)):
                    self.assertEqual(bytes(edited.memory[address:address + length]), actual.read_bytes(address, length))
                allowed = {initial, *range(surname, surname + 13)}
                unexpected = next((i for i, (a, b) in enumerate(zip(canonical.memory, edited.memory))
                                   if a != b and i not in allowed), None)
                self.assertIsNone(unexpected)
                self.assertEqual(state, before)
                if typed == 'B Ob':
                    self.assertEqual(result['state'], state)

    def test_escape_keeps_the_initial_and_whole_surname(self):
        driver = start()
        source = views.Memory(driver.wait.state)
        initial, surname = fields(source.image)
        wait = original_keys(driver, 'X Name', screens.ESCAPE)
        self.assertEqual(wait.kind, 'manager-menu')
        after = views.Memory(wait.state)
        for address, length in ((initial, 1), (surname, 13)):
            self.assertEqual(source.read_bytes(address, length), after.read_bytes(address, length))


@requires.need(files=(REFERENCE['asset'], 'GOAL.DAT'))
class Boundary(unittest.TestCase):
    def test_publication_rejects_other_bytes_and_a_stale_name(self):
        from goal2.game.native_manager_name import rename_manager

        tables = engine_tables.load()
        campaign = SeasonCampaign(Image.from_bytes(reference_raw()).state(tables))
        original = campaign.committed_snapshot()
        edit = rename_manager(original[0], 'M Name')
        forged = Image.from_state(edit['state'], tables)
        forged.memory[forged.DS * 16 + 0xC1A] ^= 1
        extra = forged.state(tables)
        with self.assertRaisesRegex(ValueError, 'other career bytes'):
            campaign.publish_management(extra, action='manager-name', revision=0,
                                        input_hash=edit['input_hash'], output_hash=canonical_hash(extra))
        self.assertEqual(campaign.committed_snapshot(), original)
        ledger = campaign.publish_management(edit['state'], action='manager-name', revision=0,
                                             input_hash=edit['input_hash'], output_hash=edit['output_hash'])
        self.assertEqual(ledger.action, 'manager-name')
        committed = campaign.committed_snapshot()
        with self.assertRaisesRegex(ValueError, 'stale'):
            campaign.publish_management(edit['state'], action='manager-name', revision=0,
                                        input_hash=edit['input_hash'], output_hash=edit['output_hash'])
        self.assertEqual(campaign.committed_snapshot(), committed)

    def test_invalid_text_or_manager_and_inactive_state_refuse(self):
        from goal2.game.native_manager_name import rename_manager

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        state = image.state(tables)
        for text in ('', ' ', 'a' * 15, 'É Smith', 'a\x07b', None):
            with self.subTest(text=text), self.assertRaises(ValueError):
                rename_manager(state, text)
        for manager in (True, '1', 2):
            with self.subTest(manager=manager), self.assertRaisesRegex(ValueError, 'current native manager'):
                rename_manager(state, 'M Name', manager=manager)
        image.memory[image.DS * 16 + 0xC1E] = 1
        with self.assertRaisesRegex(ValueError, 'manager boundary'):
            rename_manager(image.state(tables), 'M Name')
        image.memory[image.DS * 16 + 0xC1E] = 0
        memory = views.Memory(image)
        image.memory[memory.far(views.GAME) + 0x47 + memory.game(1)] = 1
        with self.assertRaisesRegex(ValueError, 'active native manager'):
            rename_manager(image.state(tables), 'M Name')
        self.assertEqual(state, Image.from_bytes(reference_raw()).state(tables))

    def test_empty_or_overlapping_name_arrays_refuse_before_writing(self):
        from goal2.game.native_manager_name import rename_manager

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        _, surname = fields(image)
        image.memory[surname] = 0
        with self.assertRaisesRegex(ValueError, 'initialised surname'):
            rename_manager(image.state(tables), 'M Name')
        image = Image.from_bytes(reference_raw())
        ds = image.DS * 16
        image.memory[ds + views.MANAGER_INITIALS:ds + views.MANAGER_INITIALS + 4] = (
            image.memory[ds + views.MANAGER_NAMES:ds + views.MANAGER_NAMES + 4])
        with self.assertRaisesRegex(ValueError, 'name arrays'):
            rename_manager(image.state(tables), 'M Name')

    def test_detached_name_is_visible_after_named_save_reload(self):
        from goal2.game.native_manager_name import rename_manager

        state = Image.from_bytes(reference_raw()).state(engine_tables.load())
        changed = rename_manager(state, '  M navarro  ')
        owner = NativeSaveOwner(SeasonCampaign(changed['state']))
        with TemporaryDirectory() as directory:
            path = saves.write(owner, Path(directory), 'Manager rename')
            restored = saves.load(path, requires.CACHE / 'GOAL.DAT', native=True)
            self.assertEqual(restored.desk_view().manager.name, 'M Navarro')
            self.assertEqual(restored.campaign.state, changed['state'])
