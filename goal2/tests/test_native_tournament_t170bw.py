"""[designed: T170bw] Native qualifying projections compared with original-key pages."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import views
from goal2.core.screens import DOWN, INSERT, LEFT, SPACE
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_core_continuation_t111 import ARTIFACTS as CONTINENTAL, loaded as continental
from goal2.tests.test_core_desktop_t105 import pair
from goal2.tests.test_core_world_t113 import ARTIFACTS as WORLD, bracket_oracle, group_oracle, loaded as world
from goal2.ui import saves


@requires.need(modules=('unicorn',), files=(CONTINENTAL[0]['name'], WORLD[0]['name'], 'GOAL.DAT'))
class Qualifying(unittest.TestCase):
    def test_regional_groups_and_world_tables_match_original_pages_and_saved_state(self):
        from goal2.desktop.native_tournament import read

        for is_world, load in ((False, continental), (True, world)):
            with self.subTest(world=is_world):
                driver = load(0)
                source = Image.from_memory_component(driver.wait.state.memory_component())
                owner = NativeSaveOwner(SeasonCampaign(source.state(engine_tables.load())))
                before = owner.campaign.committed_snapshot()
                with patch('goal2.game.engine_process.EngineProcess.__init__',
                           side_effect=AssertionError('qualifying cannot launch a worker')):
                    view = read(owner.campaign)
                self.assertIs(view.world, is_world)
                self.assertEqual(view.year, owner.desk_view().year)
                driver.goto('tournament')
                if is_world:
                    driver.press(LEFT, expect=('tournament',))
                regions = set()
                groups = view.tournament()['groups']
                for _ in range(4):
                    for key in (None, DOWN):
                        if key is not None:
                            driver.press(key, expect=('tournament',))
                        wait = driver.wait
                        info = wait.view
                        country = info['country']
                        region = views.Memory(wait.state).country(country, 0x2C)
                        regions.add(region)
                        expected = views.tournament(wait.state, country=country, world=info['world'],
                                                    display='qualifying')
                        actual = next(group for group in groups
                                      if group['continent'] == region and group['group'] == info['group'])
                        raw = next(group for group in expected['groups'] if group['number'] == info['group'])
                        self.assertEqual(actual['matches'], raw['fixtures'])
                        self.assertEqual(actual['rows'],
                                         [dict(row, goals_for=row['for'], goals_against=row['against'])
                                          for row in raw['rows']])
                        text = wait.text.splitlines()
                        self.assertIn(f"Group {raw['group']}", text[8])
                        seen = [re.search(r'│(.{15})║(\d+)│(\d+)│(\d+)│(\d+)║\s*(\d+)│\s*(\d+)║\s*(\d+)│', line)
                                for line in text[10:14]]
                        stats = ('played', 'won', 'drawn', 'lost', 'goals_for', 'goals_against', 'points')
                        self.assertEqual([(row[1].rstrip('-'), *map(int, row.groups()[1:])) for row in seen],
                                         [(row['name'], *(row[key] for key in stats)) for row in actual['rows']])
                        self.assertEqual([pair(line[38:76]) for line in text[7:19] if line[38:76].strip()],
                                         [(f['first_name'], *(map(str, f['score']) if f['played'] else ('', '')),
                                           f['second_name']) for f in actual['matches']])
                    driver.press(SPACE, expect=('tournament',))
                self.assertEqual(regions, {1, 2, 3, 4})
                self.assertTrue(any(row['played'] for group in groups for row in group['rows']))
                groups[0]['rows'].clear()
                self.assertEqual(len(view.tournament()['groups'][0]['rows']), 4)
                with TemporaryDirectory() as directory:
                    path = saves.write(owner, Path(directory), 'Qualifying')
                    restored = saves.load(path, requires.CACHE / 'GOAL.DAT', native=True)
                    self.assertEqual(read(restored.campaign), view)
                self.assertEqual(owner.campaign.committed_snapshot(), before)


@requires.need(modules=('unicorn',), files=tuple(a['name'] for a in CONTINENTAL + WORLD) + ('GOAL.DAT',))
class Finals(unittest.TestCase):
    def test_finals_groups_and_scorers_match_original_pages_and_named_saves(self):
        from goal2.desktop.native_tournament import read

        for is_world, load, indices in ((False, continental, (1, 2)), (True, world, (0, 1))):
            for index in indices:
                with self.subTest(world=is_world, checkpoint=index):
                    driver = load(index)
                    source = Image.from_memory_component(driver.wait.state.memory_component())
                    owner = NativeSaveOwner(SeasonCampaign(source.state(engine_tables.load())))
                    before = owner.campaign.committed_snapshot()
                    with patch('goal2.game.engine_process.EngineProcess.__init__',
                               side_effect=AssertionError('viewing Finals must not launch a worker')):
                        view = read(owner.campaign)
                    driver.goto('tournament')
                    if driver.wait.view['display'] == 'championship':
                        driver.press(LEFT, expect=('tournament',))
                    groups = view.finals()['groups']
                    self.assertEqual(view.finals_count, 8 if is_world else 2)
                    self.assertEqual(len(groups), 8)
                    for _ in range(1 if is_world else 4):
                        wait = driver.wait
                        country = wait.view['country']
                        region = views.Memory(wait.state).country(country, 0x2C)
                        expected = views.tournament(wait.state, country=country, world=is_world, display='finals')
                        actual = [group for group in groups if group['continent'] == region]
                        self.assertEqual(len(actual), view.finals_count)
                        for group, raw in zip(actual, expected['groups']):
                            self.assertEqual(group['group'], raw['number'])
                            self.assertEqual(group['rows'],
                                             [dict(row, goals_for=row['for'], goals_against=row['against'])
                                              for row in raw['rows']])
                            self.assertEqual(group['matches'], raw['fixtures'])
                            self.assertEqual(len(group['matches']), 6)
                            group_oracle(self, driver.wait, expected)
                            driver.press(DOWN, expect=('tournament',))
                        scorers = tuple(expected['top_scorers'])
                        self.assertEqual(view.top_scorers(region), scorers)
                        if is_world:
                            self.assertEqual(view.top_scorers(4), scorers)
                        driver.press(SPACE, expect=('tournament',))
                    self.assertEqual(bool(view.top_scorers(1)), index == (1 if is_world else 2))
                    with TemporaryDirectory() as directory:
                        saved = saves.write(owner, Path(directory), 'Finals groups')
                        restored = saves.load(saved, requires.CACHE / 'GOAL.DAT', native=True)
                        self.assertEqual(read(restored.campaign), view)
                    self.assertEqual(owner.campaign.committed_snapshot(), before)

    def test_before_finals_even_old_scorer_bytes_do_not_make_it_available(self):
        from goal2.desktop.native_tournament import read

        driver = continental(2)
        image = Image.from_memory_component(driver.wait.state.memory_component())
        self.assertTrue(views.competition_scorers(views.Memory(image), 1))
        image.memory[image.far(views.GAME) + 0x3C] = 2
        view = read(SeasonCampaign(image.state(engine_tables.load())))
        self.assertEqual(view.finals_count, 0)
        self.assertEqual(view.finals()['groups'], ())
        self.assertEqual(view.top_scorers(1), ())


@requires.need(modules=('unicorn',), files=(CONTINENTAL[2]['name'], WORLD[1]['name'], 'GOAL.DAT'))
class Championship(unittest.TestCase):
    def test_brackets_and_insert_match_the_original_competition_for_each_display(self):
        from goal2.desktop.native_tournament import read

        for is_world, load, index in ((False, continental, 2), (True, world, 1)):
            with self.subTest(world=is_world):
                driver = load(index)
                image = Image.from_memory_component(driver.wait.state.memory_component())
                owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
                before = owner.campaign.committed_snapshot()
                saved = read(owner.campaign)
                self.assertEqual(bool(saved.alternate), is_world)
                driver.goto('tournament')
                for display in ('championship', 'finals', 'qualifying'):
                    for candidate in (saved, saved.alternate) if is_world else (saved,):
                        wait = driver.wait
                        self.assertEqual(wait.view['display'], display)
                        self.assertEqual(wait.view['world'], candidate.world)
                        region = views.Memory(wait.state).country(wait.view['country'], 0x2C)
                        if display == 'championship':
                            bracket = candidate.bracket(region)
                            original = views.bracket(wait.state, wait.view['country'], world=candidate.world)
                            self.assertEqual(bracket, dict(original, country=bracket['country']))
                            bracket_oracle(self, wait, bracket)
                            self.assertEqual(len(bracket['slots']), 16 if candidate.world else 4)
                            if is_world:
                                self.assertEqual(len(bracket['matches']), 8 if candidate.world else 4)
                                self.assertEqual(len(bracket['places']), 0 if candidate.world else 3)
                        else:
                            rows = (candidate.finals() if display == 'finals' else candidate.tournament())['groups']
                            expected = views.tournament(wait.state, country=wait.view['country'],
                                                        world=candidate.world, display=display)
                            self.assertEqual([g['matches'] for g in rows if g['continent'] == region],
                                             [g['fixtures'] for g in expected['groups']])
                        self.assertIn(str(candidate.year), wait.text)
                        after = driver.core.press(INSERT)
                        self.assertEqual(after.view['display'], display)
                        self.assertEqual(after.view['world'], not candidate.world if is_world else candidate.world)
                        if not is_world:
                            self.assertEqual(after.text, wait.text)
                    if display != 'qualifying':
                        driver.press(LEFT, expect=('tournament',))
                self.assertEqual(owner.campaign.committed_snapshot(), before)
                with TemporaryDirectory() as directory:
                    path = saves.write(owner, Path(directory), 'Championship')
                    restored = saves.load(path, requires.CACHE / 'GOAL.DAT', native=True)
                    self.assertEqual(read(restored.campaign), saved)

