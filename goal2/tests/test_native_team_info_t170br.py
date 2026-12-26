"""[designed: T170br] Committed Team info reads compared with the original browser."""

from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import views
from goal2.core.runner import UnknownScreen
from goal2.core.screens import DOWN, ESCAPE, HOME, INSERT, RETURN, RIGHT, SPACE, UP
from goal2.engine.original_match.assets import REFERENCE
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season import canonical_hash
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_core_team_t107 import start, strip
from goal2.tests.test_native_desk_t170ba import fixture_owner, reference_raw
from goal2.ui import saves


@requires.need(files=(REFERENCE['asset'], 'GOAL.DAT'))
class Projection(unittest.TestCase):
    def test_country_schedule_keeps_its_order_and_excludes_rows_outside_the_coming_calendar(self):
        from goal2.desktop.native_team_info import read

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        memory = views.Memory(image)
        country = 27
        original = read(SeasonCampaign(image.state(tables))).fixture_list(country)['rows']
        old, played, cancelled, first, second = [row['fixture_id'] for row in original[:5]]
        cursor = memory.far(views.GAME) + 0x26
        image.memory[cursor:cursor + 2] = played.to_bytes(2, 'little')
        records = memory.far(views.FIXTURES)
        image.memory[records + 8 * (played - 1)] = 0
        image.memory[records + 8 * (cancelled - 1) + 2] = 0
        slots_at = memory.far(views.FIXTURE_LISTS) + 72 * country
        numbers = [memory.word(slots_at + 2 * i) for i in range(36)]
        for old_word, new_word in ((first, second), (second, first)):
            slot = slots_at + 2 * numbers.index(old_word)
            image.memory[slot:slot + 2] = new_word.to_bytes(2, 'little')
        campaign = SeasonCampaign(image.state(tables))
        before = campaign.committed_snapshot()
        rows = read(campaign).fixture_list(country)['rows']
        self.assertEqual([row['fixture_id'] for row in rows],
                         [second, first] + [row['fixture_id'] for row in original[5:]])
        self.assertNotIn(old, [row['fixture_id'] for row in rows])
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_cards_and_orders_are_detached_and_round_trip_the_named_save(self):
        from goal2.desktop.native_team_info import read

        owner = fixture_owner(reference_raw())
        committed = owner.campaign.committed_snapshot()
        image = Image.from_state(committed[0], engine_tables.load())
        memory = views.Memory(image)
        country = owner.desk_view().team.country
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('browsing cannot launch a worker')):
            snapshot = read(owner.campaign)
            self.assertEqual((snapshot.revision, snapshot.state_hash), (0, canonical_hash(committed[0])))
            self.assertEqual(snapshot.managed_country, country)
            self.assertEqual(snapshot.opponent, owner.desk_view().fixture.opponent)
            for continental, address in ((False, 0x9BFD), (True, 0x9C7E)):
                rows = snapshot.rankings(continental=continental)
                self.assertEqual(tuple(row.country for row in rows), tuple(memory.read_ds(address + 1, 128)))
                self.assertEqual(set(row.country for row in rows), set(range(1, 129)))
            for selected in (country, snapshot.opponent.country):
                card = snapshot.card(selected)
                self.assertEqual(card['top_world'], memory.country(selected, 0x29))
                self.assertEqual(card['top_continental'], memory.country(selected, 0x28))
                self.assertEqual(card['strips'], tuple(memory.read_ds(0x9D80 + 3 * selected, 3)))
                expected = views.country_card(image, selected)
                # [T381; owner #283, kept 2026-12-22] the line-up's left-side codes in lower case; every other field as read
                from goal2.desktop.core_roles import role_code
                eleven = views.squad(memory, selected)[:11]
                self.assertEqual([code.upper() for code in card['eleven']], expected['eleven'])
                expected['eleven'] = [role_code(row) for row in eleven]
                self.assertEqual({key: card[key] for key in expected}, expected)
                card['squad'].clear()
                self.assertEqual(snapshot.card(selected)['squad'], expected['squad'])
            with TemporaryDirectory() as directory:
                path = saves.write(owner, Path(directory), 'Team info')
                loaded = saves.load(path, requires.CACHE / 'GOAL.DAT', native=True)
                restored = read(loaded.campaign)
                self.assertEqual(restored.rankings(continental=True), snapshot.rankings(continental=True))
                self.assertEqual(restored.card(country), snapshot.card(country))
        self.assertEqual(owner.campaign.committed_snapshot(), committed)

    def test_old_view_retains_its_card_after_a_verified_edit_publishes(self):
        from goal2.desktop.native_team_info import read
        from goal2.tests.pypy_engine import call

        campaign = fixture_owner(reference_raw()).campaign
        before = read(campaign)
        country = before.managed_country
        original = before.card(country)
        result = call('goal2.tests.test_native_team_tactic_t170bo:native', campaign.state, 5)
        campaign.publish_management(result['state'], action='team-tactic', revision=before.revision,
                                    input_hash=result['input_hash'], output_hash=result['output_hash'])
        after = read(campaign)
        self.assertEqual((after.revision, after.state_hash), (before.revision + 1, result['output_hash']))
        self.assertEqual(before.card(country), original)
        self.assertNotEqual(after.card(country)['team_tactics'], original['team_tactics'])
        self.assertEqual(after.rankings(), before.rankings())

    def test_rank_tables_come_from_the_snapshot_and_reject_an_invalid_permutation(self):
        from goal2.desktop.native_team_info import read

        image = Image.from_bytes(reference_raw())
        world = image.DS * 16 + 0x9BFE
        first, second = image.memory[world:world + 2]
        before = read(SeasonCampaign(image.state(engine_tables.load())))
        image.memory[world:world + 2] = bytes((second, first))
        swapped = read(SeasonCampaign(image.state(engine_tables.load())))
        self.assertEqual(tuple(row.country for row in before.rankings()[:2]), (first, second))
        self.assertEqual(tuple(row.country for row in swapped.rankings()[:2]), (second, first))
        image.memory[world] = first
        campaign = SeasonCampaign(image.state(engine_tables.load()))
        with self.assertRaisesRegex(ValueError, 'world ranking order'):
            read(campaign)
        self.assertEqual(campaign.revision, 0)


@requires.need(modules=('unicorn',), files=('e006-r0001-main.sav', 'GOAL.DAT'))
class Original(unittest.TestCase):
    def test_own_and_competitor_upcoming_fixtures_match_the_original_enter_page(self):
        from goal2.desktop.native_team_info import read

        for own in (True, False):
            with self.subTest(own=own):
                driver = start()
                while driver.wait.view['item'] != 1:
                    driver.press(UP, expect=('manager-menu',))
                source = Image.from_memory_component(driver.wait.state.memory_component())
                snapshot = read(SeasonCampaign(source.state(engine_tables.load())))
                driver.press(RETURN, expect=('team-info',))
                wait = driver.core.press(HOME)
                for _ in range(128):
                    if (wait.view['country'] == snapshot.managed_country) == own:
                        break
                    wait = driver.press(DOWN, expect=('team-info',))
                country = wait.view['country']
                self.assertEqual(country == snapshot.managed_country, own)
                listing = snapshot.fixture_list(country)
                with self.assertRaises(UnknownScreen) as caught:
                    driver.core.press(RETURN)
                self.assertEqual(caught.exception.site, '1771:7D9F')
                observed = []
                for line in caught.exception.text.splitlines()[7:23]:
                    body, check = line.split('│')[1:3]
                    if body.strip():
                        first, details = body.split('   v   ')
                        second, kind = details.split('   ', 1)
                        observed.append((first.strip(' -'), second.strip(' -'), kind.strip(), check == '√'))
                expected = [(r['first_name'], r['second_name'], r['kind_name'].strip(), r['watch'])
                            for r in listing['rows'][:16]]
                self.assertEqual(observed, expected)

    def test_managed_and_competitor_player_cards_match_the_actual_space_view(self):
        from goal2.desktop.native_team_info import read

        for own in (True, False):
            with self.subTest(own=own):
                driver = start()
                while driver.wait.view['item'] != 1:
                    driver.press(UP, expect=('manager-menu',))
                source = Image.from_memory_component(driver.wait.state.memory_component())
                snapshot = read(SeasonCampaign(source.state(engine_tables.load())))
                driver.press(RETURN, expect=('team-info',))
                wait = driver.core.press(HOME)
                for _ in range(128):
                    if (wait.view['country'] == snapshot.managed_country) == own:
                        break
                    wait = driver.press(DOWN, expect=('team-info',))
                country = wait.view['country']
                self.assertEqual(country == snapshot.managed_country, own)
                cards = snapshot.players(country)
                # [confirmed: 1771:50F1] Core captures the actual page when
                # the viewer reads a key. Its catalogue has no kind for this child.
                with self.assertRaises(UnknownScreen) as caught:
                    driver.core.press(SPACE)
                self.assertEqual(caught.exception.site, '214B:157C')
                self.assertEqual(strip(caught.exception),
                                 [(card['full_name'].ljust(12), card['role'].upper()) for card in cards],
                                 'the letters of the original; the left side is in lower case (owner #283; T414)')
                line = caught.exception.text.splitlines()[7]
                first = cards[0]
                self.assertEqual(line[1:15].strip(), first['full_name'])
                self.assertEqual([int(line[a:b]) for a, b in ((16, 19), (20, 24), (25, 30))],
                                 [first['age'], first['caps'], first['goals']])

    def test_both_rank_orders_match_every_page_of_actual_team_info(self):
        from goal2.desktop.native_team_info import read

        driver = start()
        while driver.wait.view['item'] != 1:
            driver.press(UP, expect=('manager-menu',))
        source = Image.from_memory_component(driver.wait.state.memory_component())
        snapshot = read(SeasonCampaign(source.state(engine_tables.load())))
        wait = driver.press(RETURN, expect=('team-info',))
        seen = set()
        for _ in range(2):
            # [confirmed: 1771:26B9] Home resets row and page. Drive the
            # original directly because the high-level key catalogue omits it.
            wait = driver.core.press(HOME)
            self.assertEqual(wait.kind, 'team-info')
            expected = views.country_select(wait.state)['countries']
            continental = views.Memory(wait.state).ds_word(views.COUNTRY_ORDER) == 0x9C7E
            seen.add(continental)
            ranking = snapshot.rankings(continental=continental)
            self.assertEqual([asdict(row) for row in ranking], expected)
            for start_at in range(0, 128, 16):
                rows = ranking[start_at:start_at + 16]
                self.assertEqual(wait.view['country'], rows[0].country)
                displayed = [line[64:79].rstrip('- ') for line in wait.text.splitlines()[7:23]]
                self.assertEqual(displayed, [row.name[:15].rstrip('- ') for row in rows])
                card = snapshot.card(rows[0].country)
                self.assertIn(card['formation'], wait.text.splitlines()[11][:34])
                if start_at < 112:
                    wait = driver.press(RIGHT, expect=('team-info',))
            wait = driver.press(INSERT, expect=('team-info',))
        self.assertEqual(seen, {False, True})
        driver.press(ESCAPE, expect=('manager-menu',))
