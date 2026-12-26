"""[designed: T170bb] The explicit native save opens the shared manager's Desk."""

from pathlib import Path
import time
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core.views import Memory
from goal2.desktop import data_setup
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import GAME_PTR, Image
from goal2.game import engine_tables
from goal2.game.season import SeasonSession
from goal2.game.season_publication import SeasonCampaign, SeasonPublication
from goal2.tests import requires
from goal2.tests.test_native_desk_t170ba import fixture_owner, reference_raw
from goal2.tests.test_season_publication_t170c2 import step
from goal2.ui import panels, saves

requires.require(modules=('PySide6',), **requires.HALFTIME)

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from goal2.ui.native_desk import NativeDeskScreen
from goal2.ui.s02_start import StartScreen
from goal2.ui.s03_new_game import NewGameScreen
from goal2.ui.s06_desk import ReimportScreen
from goal2.ui.s21_save import QuestionScreen, SaveScreen
from goal2.ui.s22_help import HelpScreen
from goal2.ui.window import Window


class Journey(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.target = data_setup.paths(Path(folder.name))
        self.target.data.mkdir()
        for name, _ in data_setup.TEMPLATE_MANIFEST:
            shutil.copyfile(requires.CACHE / name, self.target.data / name)
        self.owner = fixture_owner(reference_raw())
        self.window = Window(self.target)
        self.window.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.window.leave()
        self.window.deleteLater()
        self.app.processEvents()

    def key(self, key):
        QTest.keyClick(self.window, key)
        self.app.processEvents()

    def click(self, widget):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_continue_lands_on_shared_desk_with_original_fields_and_real_save(self):
        path = saves.write(self.owner, self.target.saves, 'Sweden next')
        start = self.window.start()
        self.assertEqual([entry.name for entry in start.entries], ['Sweden next'])   # [designed: T333] the window is native
        self.assertIsInstance(start, StartScreen)
        with patch('goal2.game.engine_process.EngineProcess.season_open',
                   side_effect=AssertionError('the Desk must not start a worker')):
            self.key(Qt.Key.Key_Return)
            desk = self.window.current()
            self.assertIsInstance(desk, NativeDeskScreen)
            self.assertEqual(len(self.window.stack), 1)
            self.assertIs(self.window.career, desk.model)
            self.assertIsNot(desk.model, self.owner)
            view = desk.model.desk_view()
            self.assertEqual(view, self.owner.desk_view())
            self.assertIn('2028', desk.banner.text())
            self.assertIn('European Championship', desk.banner.text())
            self.assertIn(view.stage_word, desk.banner.text())
            self.assertEqual(desk.manager['name'].text(), view.manager.name.strip())
            self.assertEqual(desk.manager['rating'].text(), view.rating)
            self.assertEqual(desk.team_name.text(), 'Denmark')
            self.assertEqual(desk.team_ranks['world'].text(), str(view.team.world_rank))
            self.assertEqual(desk.team_ranks['continent'].text(), str(view.team.continent_rank))
            self.assertEqual(desk.opponent_name.text(), 'Sweden')
            self.assertEqual(desk.opponent_kind.text(), 'friendly home')
            self.assertEqual(desk.opponent_ranks['world'].text(), str(view.fixture.opponent.world_rank))
            self.assertEqual(desk.opponent_ranks['continent'].text(), str(view.fixture.opponent.continent_rank))
            left_codes = {3: 'b', 7: 'm', 10: 'w'}
            self.assertTrue({3, 7} <= {row.position for row in view.squad})
            self.assertEqual([tuple(row) for row in desk.strip.shown_texts()],
                             [(left_codes.get(row.position, row.code), row.name) for row in view.squad])
            self.assertIs(desk.area.sheet, panels.desk(20))
            self.key(Qt.Key.Key_F1)
            self.assertIsInstance(self.window.current(), HelpScreen)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
            self.key(Qt.Key.Key_F7)
            self.assertIsInstance(self.window.current(), SaveScreen)
            self.assertEqual(self.window.current().field.text, 'Sweden next')
            self.key(Qt.Key.Key_Return)
            self.assertIs(self.window.current(), desk)
            self.assertEqual(desk.model.save_path, path)
            self.assertEqual(saves.load(path, self.target.goal_dat, native=True).desk_view(), view)

    def test_other_desk_actions_still_open_after_native_continue(self):
        saves.write(self.owner, self.target.saves, 'Sweden next')
        start = self.window.start()
        self.key(Qt.Key.Key_Y)   # [designed: owner, 2026-12-02, #1035; T292] Y opens the named list
        self.key(Qt.Key.Key_Y)
        desk = self.window.current()
        self.assertIsInstance(desk, NativeDeskScreen)
        self.assertIsNot(start, desk)
        original = desk.model.campaign.committed_snapshot()
        self.click(desk.options[-1])
        self.assertIsInstance(self.window.current(), ReimportScreen)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.click(desk.options[-2])
        self.assertIsInstance(self.window.current(), NewGameScreen)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F10)
        self.assertIsInstance(self.window.current(), QuestionScreen)
        self.key(Qt.Key.Key_N)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.model.campaign.committed_snapshot(), original)

    def test_select_squad_browses_saved_native_cards_and_pool_without_starting_a_worker(self):
        from goal2.core.views import player_card, pool, squad
        from goal2.ui.s08_squad import SquadScreen

        saves.write(self.owner, self.target.saves, 'Browse native players')
        self.window.start()
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        committed = desk.model.campaign.committed_snapshot()
        image = Image.from_state(committed[0], engine_tables.load())
        roster = squad(Memory(image), desk.model.desk_view().team.country)
        native_pool = [row for row in pool(image)['rows'] if row['player']]
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('browsing must not create a worker')):
            self.key(Qt.Key.Key_Space)
            page = self.window.current()
            self.assertIsInstance(page, SquadScreen)
            self.assertEqual([row['id'] for row in page.rows()], [row['player'] for row in roster])
            self.assertEqual(page.current(), roster[0]['player'])
            card = player_card(image, page.current())
            self.assertEqual(page.card.card['full_name'], card['name'])
            self.assertEqual(page.card.card['role'], card['code'])
            self.assertEqual(page.card.card['skills'], card['skills'])
            self.key(Qt.Key.Key_Down)
            self.assertEqual(page.current(), roster[1]['player'])
            self.key(Qt.Key.Key_Right)
            self.assertEqual([row['id'] for row in page.rows()], [row['player'] for row in native_pool])
            sides = {3: 'b', 4: 'B', 7: 'm', 8: 'M', 10: 'w', 11: 'W'}
            found = {row['position']: row['role'] for row in page.rows() if row['position'] in sides}
            self.assertTrue({3, 7} <= set(found))
            self.assertEqual(found, {position: sides[position] for position in found})
            self.assertEqual([row[0] for row in page.strip.shown_texts()],
                             [row['role'] for row in page.rows()[:page.strip.count]])
            from goal2.desktop.core_names import resolver_for

            resolve = resolver_for(image, self.target.goal_dat, desk.model.campaign.name_intent)
            first = native_pool[0]
            self.assertEqual(page.card.card['full_name'], resolve(first['player'], first['name']))
            self.click(page.strip.rows[1])
            self.assertEqual(page.current(), native_pool[1]['player'])
            self.key(Qt.Key.Key_P)
            self.assertEqual([row['id'] for row in page.rows()],
                             [row['player'] for row in native_pool if row['position'] == 0])
            self.key(Qt.Key.Key_Slash)
            QTest.keyClicks(self.window, 'zzzxzzzx')
            self.key(Qt.Key.Key_Return)
            self.assertEqual(page.rows(), [])
            self.assertFalse(page.card.isVisible())
            self.assertIsNone(page.current())
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.current(), roster[1]['player'])
            self.key(Qt.Key.Key_F2)
            # [designed: T342] F2 opens the name line on him (T328 answered "unavailable"); no worker starts before Enter,
            # which the patched EngineProcess above would refuse
            self.assertIs(self.window.current(), page)
            self.assertTrue(page.editing)
            self.assertIsNone(page.picked)
            self.key(Qt.Key.Key_Escape)                  # closes the line and stays on the squad
            self.assertFalse(page.editing)
            self.assertIs(self.window.current(), page)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
            self.click(next(option for option in desk.options if option.enter == 'Select squad'))
            self.assertIsInstance(self.window.current(), SquadScreen)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.model.campaign.committed_snapshot(), committed)

    def test_native_squad_assistant_key_saves_the_original_recommendation(self):
        from goal2.core.views import squad
        from goal2.tests.test_best_twenty_t183a import OriginalAction, records

        original = OriginalAction()
        driver = original.source()
        tables = engine_tables.load()
        initial = Image.from_memory_component(driver.wait.state.memory_component()).state(tables)
        expected = Image.from_state(original.compare(driver)['state'], tables)
        owner = NativeSaveOwner(SeasonCampaign(initial))
        path = saves.write(owner, self.target.saves, 'Recommended twenty')
        desk = self.window.open_career(owner)
        self.key(Qt.Key.Key_Space)
        page = self.window.current()
        country = owner.desk_view().team.country
        final_words = {row['player'] for row in squad(Memory(expected), country)}
        survivor = next(i for i, row in enumerate(page.rows()) if row['id'] in final_words)
        page.click_row(survivor)
        selected = page.current()
        self.assertTrue(page.browse_hint.isVisibleTo(page))
        self.key(Qt.Key.Key_A)
        job = page._assistant_token
        self.assertIsNotNone(job)
        self.assertIn('choosing', page.note.text())
        self.assertFalse(page.browse_hint.isVisibleTo(page))
        self.assertFalse(page.hint.isVisibleTo(page))
        self.key(Qt.Key.Key_F1)
        self.assertIsInstance(self.window.current(), HelpScreen)
        self.wait_for(lambda: job._replies.qsize() > 0)
        self.assertEqual(owner.campaign.committed_snapshot(), (initial, ()))
        self.key(Qt.Key.Key_Escape)
        self.wait_for(lambda: page._assistant_token is None)
        self.assertEqual(records(Image.from_state(owner.campaign.state, tables)), records(expected))
        self.assertEqual(page.current(), selected)
        self.assertTrue(owner.unsaved)
        self.assertEqual(owner.campaign.committed_snapshot()[1][0].action, 'select-twenty')
        self.assertIn('Recruited', page.note.text())
        self.assertTrue(page.browse_hint.isVisibleTo(page))
        self.assertTrue(page.hint.isVisibleTo(page))
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F7)
        self.key(Qt.Key.Key_Return)
        restored = saves.load(path, self.target.goal_dat, native=True)
        self.assertEqual(restored.campaign.committed_snapshot(), owner.campaign.committed_snapshot())

    def test_native_squad_assistant_defers_and_cancels_with_its_screen(self):
        desk = self.window.open_career(self.owner)
        before = self.owner.campaign.committed_snapshot()
        self.key(Qt.Key.Key_Space)
        page = self.window.current()
        with patch('goal2.ui.native_squad.NativeAssistantJob') as make, \
                patch('goal2.ui.native_squad.NativeSquadJob') as edit:
            job = make.return_value
            job.poll.return_value = None
            self.key(Qt.Key.Key_Right)
            self.key(Qt.Key.Key_Insert)
            make.assert_not_called()
            self.assertIn('show your squad', page.note.text())
            self.key(Qt.Key.Key_Left)
            self.key(Qt.Key.Key_Insert)
            page._assistant_timer.stop()
            self.assertIs(page._assistant_token, job)
            for key in (Qt.Key.Key_A, Qt.Key.Key_Insert, Qt.Key.Key_R, Qt.Key.Key_T, Qt.Key.Key_Return):
                self.key(key)
            self.assertIs(self.window.current(), page)
            self.assertIsNone(page.picked)
            make.assert_called_once_with(self.owner, self.owner.campaign.revision, prepared_page=False)
            edit.assert_not_called()
            self.key(Qt.Key.Key_F1)
            job.poll.reset_mock()
            page._poll_assistant()
            job.poll.assert_not_called()
            self.key(Qt.Key.Key_Escape)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
            job.cancel.assert_called_once()
            self.assertEqual(self.owner.campaign.committed_snapshot(), before)

            for outcome, message in ((('refused', {'refusal': 'finals'}), 'during finals'),
                                     (('error', 'The squad recommendation is stale.'), 'stale')):
                self.key(Qt.Key.Key_Space)
                page = self.window.current()
                job.poll.return_value = outcome
                self.key(Qt.Key.Key_Insert)
                self.wait_for(lambda: page._assistant_token is None)
                self.assertIn(message, page.note.text())
                self.assertEqual(self.owner.campaign.committed_snapshot(), before)
                self.key(Qt.Key.Key_Escape)

            self.key(Qt.Key.Key_Space)
            job.poll.return_value = None
            job.cancel.reset_mock()
            self.key(Qt.Key.Key_Insert)
            replacement = fixture_owner(reference_raw())
            self.window.open_career(replacement)
            job.cancel.assert_called_once()
            self.assertEqual(self.owner.campaign.committed_snapshot(), before)
            job.cancel.reset_mock()
            self.key(Qt.Key.Key_Space)
            self.key(Qt.Key.Key_Insert)
            self.window.leave()
            job.cancel.assert_called_once()
            self.assertEqual(replacement.campaign.committed_snapshot(), before)

    def test_native_squad_assistant_preparation_is_bound_to_the_campaign_revision(self):
        self.window.open_career(self.owner)
        self.key(Qt.Key.Key_Space)
        page = self.window.current()
        with patch('goal2.ui.native_squad.NativeAssistantJob') as make:
            job = make.return_value
            job.poll.return_value = ('committed', {'selection': {'recruited': []}})
            self.key(Qt.Key.Key_A)
            self.wait_for(lambda: page._assistant_token is None)
            make.assert_called_with(self.owner, 0, prepared_page=False)
            self.key(Qt.Key.Key_Insert)
            self.wait_for(lambda: page._assistant_token is None)
            make.assert_called_with(self.owner, 0, prepared_page=True)
            manager = self.owner.desk_view().manager.number
            self.owner.rename_manager('M Navarro', revision=0, manager=manager)
            page.reload_committed()
            self.key(Qt.Key.Key_Insert)
            self.wait_for(lambda: page._assistant_token is None)
            make.assert_called_with(self.owner, 1, prepared_page=False)

    def wait_for(self, predicate):
        from time import monotonic
        deadline = monotonic() + 30
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def test_native_desk_reads_frozen_goals_and_summaries_without_a_worker(self):
        from goal2.tests.test_ui_replay_t181 import frames
        from goal2.ui import replays
        from goal2.ui.s15_match_menu import SavedGoalMenu
        from goal2.ui.s20_board import BoardScreen, COUNTERS
        from goal2.ui.screen import Clickable

        path = saves.write(self.owner, self.target.saves, 'Native recordings')
        self.window.start()
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        owner = desk.model
        before = owner.campaign.committed_snapshot()
        saved_bytes = path.read_bytes()
        folder = self.target.root / 'recordings'
        samples = frames()
        common = {'countries': ['Recorded Home', 'Recorded Away'], 'kind': 'FRIENDLY',
                  'kits': {'shirt': [1, 2], 'keeper': [3, 4]}}
        fixture = dict(common, frames=samples, score=[0, 1], minute=3, scorer='A Recorded')
        replays.write(folder, 'goal', 'The goal', fixture)
        board = {'score': [0, 1], 'half_time': [0, 0], 'scorers': [[], [[900, 83]]],
                 'counters': {key: [i, i + 1] for i, (key, _) in enumerate(COUNTERS)},
                 'bars': [[3, 4], [5, 6]], 'man_of_the_match': 900, 'quick': False,
                 'scorer_names': [[], ['A Recorded']], 'motm_name': 'A Recorded'}
        replays.write(folder, 'summary', 'The summary', dict(common, board=board))
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('a saved recording must not start a worker')), \
             patch('goal2.ui.s20_board.full_name', side_effect=AssertionError('a saved name must be frozen')):
            self.key(Qt.Key.Key_F3)
            listing = self.window.current()
            self.assertIsNot(listing, desk)
            self.assertEqual([entry['name'] for entry in listing.entries], ['The goal'])
            self.key(Qt.Key.Key_Return)
            menu = self.window.current()
            self.assertIsInstance(menu, SavedGoalMenu)
            self.assertEqual(menu.record['data'], fixture)
            menu.press_enter()
            playback = self.window.current()
            playback.timer.stop()
            self.assertEqual(playback.replay.frames, samples)
            self.assertEqual(playback.controller.display.countries, fixture['countries'])
            for sample in samples:
                self.assertEqual(playback.replay.frame, sample)
                playback.replay.painted(sample['sequence'])
                playback.replay_tick(playback.replay.next_frame)
            self.assertIsNone(playback.replay)
            for under in (menu, listing, desk):
                self.key(Qt.Key.Key_Escape)
                self.assertIs(self.window.current(), under)

            f4 = next(widget for widget in desk.key_bar.findChildren(Clickable, 'keyItem')
                      if Qt.Key.Key_F4 in widget.binding.keys)
            self.click(f4)
            listing = self.window.current()
            self.assertIsNot(listing, desk)
            self.assertEqual([entry['name'] for entry in listing.entries], ['The summary'])
            self.click(listing.rows[0])
            opened = self.window.current()
            self.assertIsInstance(opened, BoardScreen)
            self.assertEqual(opened.data, board)
            self.assertEqual(opened.countries, common['countries'])
            self.assertIn('A Recorded', opened.motm.text())
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), listing)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)
        self.assertFalse(owner.unsaved)
        self.assertEqual(path.read_bytes(), saved_bytes)

    def test_native_recordings_keep_empty_and_changed_files_on_the_list(self):
        from goal2.tests.test_ui_replay_t181 import frames
        from goal2.ui import replays

        desk = self.window.open_career(self.owner)
        before = self.owner.campaign.committed_snapshot()
        for key, cue in ((Qt.Key.Key_F3, 'No saved goals'), (Qt.Key.Key_F4, 'No saved match summaries')):
            self.key(key)
            empty = self.window.current()
            self.assertIsNot(empty, desk)
            self.assertIn(cue, empty.note.text())
            self.key(Qt.Key.Key_Return)
            self.assertIs(self.window.current(), empty)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        data = {'frames': frames(), 'countries': ['One', 'Two'], 'score': [0, 1], 'minute': 3,
                'scorer': 'A Player', 'kits': {'shirt': [1, 2], 'keeper': [3, 4]}, 'kind': 'FRIENDLY'}
        path = replays.write(self.target.root / 'recordings', 'goal', 'The goal', data)
        self.key(Qt.Key.Key_F3)
        listing = self.window.current()
        self.assertEqual(len(listing.entries), 1)
        path.write_text('{damaged', encoding='utf-8')
        self.key(Qt.Key.Key_Return)
        self.assertIs(self.window.current(), listing)
        self.assertIn('could not be opened', listing.note.text())
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(self.owner.campaign.committed_snapshot(), before)

    def test_native_manager_name_is_committed_and_reloaded_through_the_desk(self):
        from goal2.desktop.native_team_info import read
        from goal2.game.native_manager_name import rename_manager

        path = saves.write(self.owner, self.target.saves, 'The native manager')
        self.window.start()
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        owner = desk.model
        campaign = owner.campaign
        before = campaign.committed_snapshot()
        option = desk.options[6]
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('naming must not launch an engine')):
            desk.highlight(desk.options.index(option))
            self.key(Qt.Key.Key_Return)
            self.assertTrue(desk.naming)
            QTest.keyClicks(self.window, owner.desk_view().manager.name.strip())
            self.key(Qt.Key.Key_Return)
            self.assertFalse(desk.naming)
            self.assertFalse(owner.unsaved)
            self.assertEqual(campaign.committed_snapshot(), before)
            self.click(option)
            self.assertTrue(desk.naming)
            QTest.keyClicks(self.window, 'M navarrox')
            self.key(Qt.Key.Key_Backspace)
            self.key(Qt.Key.Key_Return)
            self.assertFalse(desk.naming)
            self.assertTrue(owner.unsaved)
            expected = rename_manager(before[0], 'M navarro')
            self.assertEqual(campaign.state, expected['state'])
            self.assertEqual(campaign.committed_snapshot()[1][0].action, 'manager-name')
            self.assertEqual(desk.manager['name'].text(), 'M Navarro')
            self.assertEqual(owner.desk_view().managers[0].name, 'M Navarro')
            self.assertEqual(read(campaign).card(owner.desk_view().team.country)['manager'], 'M Navarro')
            self.key(Qt.Key.Key_F7)
            self.key(Qt.Key.Key_Return)
            self.assertIs(self.window.current(), desk)
            self.assertFalse(owner.unsaved)
            restored = saves.load(path, self.target.goal_dat, native=True)
            self.assertEqual(restored.campaign.committed_snapshot(), campaign.committed_snapshot())
            self.assertEqual(restored.desk_view().manager.name, 'M Navarro')

    def test_native_manager_name_fences_help_escape_staleness_and_replacement(self):
        desk = self.window.open_career(self.owner)
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        option = desk.options[6]
        self.click(option)
        QTest.keyClicks(self.window, 'M Name')
        self.key(Qt.Key.Key_F1)
        self.assertIsInstance(self.window.current(), HelpScreen)
        desk.give_name()
        self.assertEqual(campaign.committed_snapshot(), before)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.assertTrue(desk.naming)
        self.click(desk.options[0])
        self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.name_field.text, 'M Name')
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(campaign.committed_snapshot(), before)

        self.click(option)
        desk.name_field.set_text('É Name')
        self.key(Qt.Key.Key_Return)
        self.assertTrue(desk.naming)
        self.assertIn('ASCII', desk.note.text())
        owner = self.owner
        owner.rename_manager('A Newer', revision=0, manager=1)
        newer = campaign.committed_snapshot()
        desk.name_field.set_text('N Stale')
        self.key(Qt.Key.Key_Return)
        self.assertIn('stale', desk.note.text())
        self.assertEqual(campaign.committed_snapshot(), newer)
        self.key(Qt.Key.Key_Escape)
        self.click(option)
        QTest.keyClicks(self.window, 'R Replaced')
        replacement = fixture_owner(reference_raw())
        self.window.open_career(replacement)
        desk.give_name()
        self.assertEqual(campaign.committed_snapshot(), newer)
        self.assertEqual(replacement.campaign.committed_snapshot(), before)

        image = Image.from_bytes(reference_raw())
        memory = Memory(image)
        image.memory[image.far(GAME_PTR) + 0x47 + memory.game(1)] = 1
        dismissed = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
        desk = self.window.open_career(dismissed)
        self.click(desk.options[6])
        self.assertFalse(desk.naming)
        self.assertIn('dismissed', desk.note.text())
        self.assertEqual(dismissed.campaign.revision, 0)

    def test_native_desk_history_shows_committed_sections_from_keyboard_and_pointer(self):
        from PySide6.QtCore import QPoint

        from goal2.desktop.native_history import read
        from goal2.tests.test_core_world_t113 import ARTIFACTS, loaded
        from goal2.ui.native_history import SEASON_FIELDS
        from goal2.ui.s13_history import HistoryScreen

        requires.require(modules=('unicorn',), files=(ARTIFACTS[1]['name'],))
        owners = (self.owner, NativeSaveOwner(SeasonCampaign(Image.from_memory_component(
            loaded(1).wait.state.memory_component()).state(engine_tables.load()))))
        for pointer, owner in zip((False, True), owners):
            with self.subTest(pointer=pointer):
                desk = self.window.open_career(owner)
                campaign = owner.campaign
                before = campaign.committed_snapshot()
                expect = read(campaign, data_path=self.target.goal_dat)
                with patch('goal2.game.engine_process.EngineProcess.__init__',
                           side_effect=AssertionError('History is a committed read')):
                    if pointer:
                        self.click(desk.options[3])
                    else:
                        for _ in range(3):
                            self.key(Qt.Key.Key_Down)
                        self.key(Qt.Key.Key_Return)
                    page = self.window.current()
                    self.assertIsInstance(page, HistoryScreen)
                    self.assertIn(expect['name'], page.name_label.text())
                    self.assertEqual(page.shown_texts(), [tuple(str(row[key]) for key in SEASON_FIELDS)
                                                         for row in expect['results']])
                    self.assertEqual([tuple(row.texts()) for row in page.statistics],
                                     [(label, *map(str, counts)) for label, counts in expect['statistics'].items()])
                    self.assertEqual([tuple(row.texts()) for row in page.successes],
                                     [('WC', *map(str, expect['successes']['world_cup'])),
                                      ('CH', *map(str, expect['successes']['championship']))])
                    for rows, key in ((page.scorers, 'top_scorers'), (page.caps, 'top_caps')):
                        self.assertEqual([tuple(row.texts()) for row in rows],
                                         [(row['name'], str(row['count'])) for row in expect[key]])
                    venues = ('home', 'away', 'neutral')
                    for row, venue in zip(page.records, venues):
                        self.assertEqual(row.texts()[0], venue)
                        for text, kind in zip(row.texts()[1:], ('wins', 'defeats')):
                            record = expect['records'][kind][venue]
                            if record is None:
                                self.assertEqual(text, '—')
                            else:
                                self.assertIn(' '.join(record['opponents']), text)
                                if record['score'] is not None:
                                    self.assertIn('–'.join(map(str, record['score'])), text)
                    for width, height in ((900, 640), (1440, 900), (2110, 1213)):
                        self.window.resize(width, height)
                        self.app.processEvents()
                        for row in page.statistics + page.successes + page.season_rows + page.scorers + page.caps + page.records:
                            corner = row.mapTo(page, QPoint(row.width(), row.height()))
                            self.assertLessEqual(corner.x(), page.width())
                            self.assertLessEqual(corner.y(), page.height())
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), desk)
                self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_desk_tournament_shows_qualifying_with_read_only_navigation(self):
        from goal2.desktop.native_tournament import read
        from goal2.ui.s12_tournament import TournamentScreen

        desk = self.window.open_career(self.owner)
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        native = read(campaign)
        own = next(group for group in native.tournament()['groups'] if group['managed'])
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('Tournament cannot launch a worker')):
            for pointer in (False, True):
                with self.subTest(pointer=pointer):
                    if pointer:
                        self.click(desk.options[2])
                    else:
                        self.key(Qt.Key.Key_Down)
                        self.key(Qt.Key.Key_Down)
                        self.key(Qt.Key.Key_Return)
                    page = self.window.current()
                    self.assertIsInstance(page, TournamentScreen)
                    self.assertEqual(page.shown_group(), own)
                    self.assertEqual([row[0] for row in page.table()], [row['name'] for row in own['rows']])
                    self.assertEqual(len(page.matches()), 12)
                    self.assertIn('European Championship', page.banner.text())
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(page.shown_group()['group'], own['group'] + 1)
                    self.key(Qt.Key.Key_Space)
                    self.assertEqual(page.continent(), 3)
                    self.assertIn('African Championship', page.banner.text())
                    self.click(page.continent_tabs[2])
                    self.assertEqual(page.continent(), 2)
                    self.key(Qt.Key.Key_Right)
                    self.assertEqual(page.table(), [])
                    self.assertEqual(page.matches(), [])
                    self.assertFalse(page.ins_key.shown)
                    self.key(Qt.Key.Key_Insert)
                    self.assertEqual(page.message, '')
                    self.click(page.display_tabs[2])
                    self.assertIn('winner:group&nbsp;A', ''.join(row.text() for row in page.bracket_rows))    # [T403] its places, by name
                    self.click(page.display_tabs[0])
                    self.assertTrue(page.table())
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), desk)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_desk_tournament_explains_unavailable_qualifying_groups(self):
        from goal2.ui.s12_tournament import TournamentScreen

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        image.memory[image.far(GAME_PTR) + 0x3C] = 6
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(tables)))
        desk = self.window.open_career(self.owner)
        self.click(desk.options[2])
        page = self.window.current()
        self.assertIsInstance(page, TournamentScreen)
        self.assertEqual(page.table(), [])
        self.assertEqual(page.matches(), [])
        self.assertIn('unavailable for this stage', page.note.text())
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)

    def test_native_desk_tournament_opens_reached_finals_and_stored_scorers(self):
        from goal2.desktop.native_tournament import read
        from goal2.tests.test_core_continuation_t111 import ARTIFACTS as CONTINENTAL, loaded as continental
        from goal2.tests.test_core_world_t113 import ARTIFACTS as WORLD, loaded as world
        from goal2.ui.s12_tournament import TournamentScreen

        requires.require(modules=('unicorn',), files=(CONTINENTAL[1]['name'], CONTINENTAL[2]['name'],
                                                      WORLD[0]['name'], WORLD[1]['name']))
        cases = ((False, continental, 1, False), (False, continental, 2, True),
                 (True, world, 0, False), (True, world, 1, True))
        for is_world, load, index, scored in cases:
            with self.subTest(world=is_world, scored=scored):
                driver = load(index)
                image = Image.from_memory_component(driver.wait.state.memory_component())
                owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
                before = owner.campaign.committed_snapshot()
                desk = self.window.open_career(owner)
                with patch('goal2.game.engine_process.EngineProcess.__init__',
                           side_effect=AssertionError('viewing Finals must not launch a worker')):
                    self.click(desk.options[2])
                    page = self.window.current()
                    self.assertIsInstance(page, TournamentScreen)
                    if scored:
                        self.assertEqual(page.display, 2)
                        self.click(page.display_tabs[1])
                    self.assertEqual(page.display, 1)
                    self.assertEqual(len(page.table()), 4)
                    self.assertEqual(len(page.matches()), 6)
                    self.assertIn('finals', page.table_heading.text())
                    self.assertEqual(page.ins_key.shown, is_world)
                    source = read(owner.campaign)
                    scorers = source.top_scorers(page.continent())
                    self.assertEqual(bool(scorers), scored)
                    self.assertTrue(page.scorers.isVisible())
                    self.assertEqual(page.no_scorers.isVisible(), not scored)
                    self.assertEqual([row.texts() for row in page.scorer_rows if row.isVisible()],
                                     [[row['name'], str(row['goals'])] for row in scorers])
                    start = page.group
                    self.key(Qt.Key.Key_Down)
                    group = (start + 1) % source.finals_count
                    self.assertEqual(page.group, group)
                    region = page.continent()
                    table = page.table()
                    self.key(Qt.Key.Key_Space)
                    if is_world:
                        self.assertEqual(page.continent(), region)
                        self.assertEqual(page.table(), table)
                        self.assertFalse(page.continent_key.shown)
                        self.assertFalse(page.continent_hint.isVisibleTo(page))
                        self.assertFalse(any(tab.isEnabled() for tab in page.continent_tabs))
                    else:
                        self.assertNotEqual(page.continent(), region)
                        self.assertNotEqual(page.table(), table)
                    self.key(Qt.Key.Key_Left)
                    self.assertEqual(page.display, 0)
                    self.assertEqual(len(page.matches()), 12)
                    self.assertTrue(page.scorers.isHidden())
                    self.assertTrue(all(tab.isEnabled() for tab in page.continent_tabs))
                    self.assertTrue(page.continent_hint.isVisibleTo(page))
                    self.click(page.display_tabs[1])
                    self.assertEqual(page.display, 1)
                    self.assertEqual(len(page.matches()), 6)
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), desk)
                self.assertEqual(owner.campaign.committed_snapshot(), before)

    def test_native_desk_championship_draws_partial_and_historical_brackets(self):
        from PySide6.QtCore import QPoint

        from goal2.tests.test_core_world_t113 import ARTIFACTS, loaded
        from goal2.ui.cells import plain
        from goal2.ui.s12_tournament import TournamentScreen

        requires.require(modules=('unicorn',), files=(ARTIFACTS[1]['name'],))
        image = Image.from_memory_component(loaded(1).wait.state.memory_component())
        owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
        before = owner.campaign.committed_snapshot()
        desk = self.window.open_career(owner)
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('bracket viewing cannot launch a worker')):
            self.click(desk.options[2])
            page = self.window.current()
            self.assertIsInstance(page, TournamentScreen)
            self.assertEqual(page.display, 2)
            self.assertTrue(page.bracket_area.isVisible())
            self.assertFalse(page.table_panel.isVisible())
            canvas = '\n'.join(plain(row.text()).replace('\xa0', ' ') for row in page.bracket_rows)
            initial = page.model.bracket(page.continent())
            for match in initial['matches']:
                self.assertIn(match['first_name'], canvas)
                self.assertIn(match['second_name'], canvas)
                self.assertIsNone(match['score'])
            self.assertIn('............', canvas)
            # [designed: owner, 2026-12-05, #1077; T320] the scorers moved from the canvas to the bracket's TOP SCORERS box
            self.assertNotIn('TOP SCORERS', canvas)
            self.assertTrue(page.bracket_scorers.isVisible())
            self.assertEqual(page.ins_key.text, 'Championship results')
            def fits():
                for width, height in ((900, 640), (1440, 900), (1920, 1080), (2110, 1213)):
                    self.window.resize(width, height)
                    self.app.processEvents()
                    for row in page.bracket_rows:
                        corner = row.mapTo(page, QPoint(row.width(), row.height()))
                        self.assertLessEqual(corner.y(), page.height())
                        self.assertLessEqual(row.fontMetrics().horizontalAdvance(plain(row.text())), row.width())

            fits()
            self.key(Qt.Key.Key_Insert)
            self.assertEqual(page.display, 2)
            self.assertFalse(page.model.world)
            self.assertEqual(page.ins_key.text, 'World Cup results')
            self.assertTrue(page.bracket_area.isVisible())
            historical = '\n'.join(plain(row.text()).replace('\xa0', ' ') for row in page.bracket_rows)
            self.assertIn('Scotland', historical)
            self.assertIn('Yugoslavia', historical)
            self.assertIn('Germany', historical)
            previous = page.model.bracket(page.continent())
            for match in previous['matches']:
                self.assertIn('v'.join(map(str, match['score'])), historical)
                self.assertIn(match['first_name'] if match['winner'] == match['first'] else match['second_name'],
                              historical)
            self.assertIn(previous['winner_mark'], historical)
            fits()
            self.assertEqual(page.model.year, page.current_competition.year - 2)
            self.key(Qt.Key.Key_Left)
            self.assertEqual(page.display, 1)
            self.assertTrue(page.table_panel.isVisible())
            self.assertTrue(page.bracket_area.isHidden())
            self.key(Qt.Key.Key_Insert)
            self.assertEqual(page.display, 1)
            self.assertTrue(page.model.world)
            self.assertEqual(len(page.matches()), 6)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(owner.campaign.committed_snapshot(), before)

    def test_native_desk_fixture_list_opens_the_coming_round_by_keyboard_and_pointer(self):
        from goal2.ui.s11_fixtures import CHECK, FixturesScreen, OWN_WATCHED

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        cursor = image.far(GAME_PTR) + 0x26
        image.memory[cursor:cursor + 2] = (2).to_bytes(2, 'little')
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(tables)))
        desk = self.window.open_career(self.owner)
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('viewing the round cannot launch the worker')):
            for pointer in (False, True):
                with self.subTest(pointer=pointer):
                    if pointer:
                        self.click(desk.options[1])
                    else:
                        self.key(Qt.Key.Key_Down)
                        self.key(Qt.Key.Key_Return)
                    page = self.window.current()
                    self.assertIsInstance(page, FixturesScreen)
                    self.assertEqual(page.heading(), 'round 1, then the rest of the stage')      # [T406, #1229]
                    self.assertEqual([row['fixture_id'] for row in page.items if row['coming']], [2, 3, 4, 5])
                    self.assertEqual([row['fixture_id'] for row in page.items[:4]], [2, 3, 4, 5])
                    self.assertGreater(len(page.items), 100)
                    self.assertEqual([row[0] for row in page.shown_rows()[:4]], ['', '', '', CHECK])
                    # [designed: T356, #570] another country's match is ticked with Enter (below, with the worker)
                    self.assertEqual(page.enter_hint_text(), 'Watch match: Enter')
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(page.index, 1)
                    self.click(page.rows[3])
                    self.key(Qt.Key.Key_Return)
                    self.assertEqual(page.note.text(), OWN_WATCHED)
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), desk)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_desk_fixture_list_ticks_another_countrys_match_through_the_worker(self):
        """[designed: T356, #570] Enter on a computer row publishes one `fixture-watch` edit and the list shows the tick."""
        from PySide6.QtTest import QTest
        from goal2.ui.s11_fixtures import CHECK, FixturesScreen

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        cursor = image.far(GAME_PTR) + 0x26
        image.memory[cursor:cursor + 2] = (2).to_bytes(2, 'little')
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(tables)))
        desk = self.window.open_career(self.owner)
        campaign = self.owner.campaign
        revision = campaign.revision
        self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        page = self.window.current()
        self.assertIsInstance(page, FixturesScreen)
        self.key(Qt.Key.Key_Return)                      # fixture 2: a computer match
        deadline = time.monotonic() + 120
        while page.job is not None and time.monotonic() < deadline:
            QTest.qWait(20)
        self.assertIsNone(page.job)
        self.assertEqual(campaign.revision, revision + 1)
        self.assertEqual([row[0] for row in page.shown_rows()[:4]], [CHECK, '', '', CHECK])
        self.assertEqual(page.note.text(), 'You will watch this match.')
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)

    def test_native_desk_fixture_list_explains_dismissal(self):
        from goal2.ui.s11_fixtures import FixturesScreen

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        memory = Memory(image)
        image.memory[image.far(GAME_PTR) + 0x47 + memory.game(1)] = 1
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(tables)))
        desk = self.window.open_career(self.owner)
        self.click(desk.options[1])
        page = self.window.current()
        self.assertIsInstance(page, FixturesScreen)
        self.assertEqual(page.shown_rows(), [])
        self.assertIn('dismissed', page.empty.text())
        self.assertEqual(page.heading(), 'the coming matches')
        self.assertEqual(page.enter_hint_text(), '')
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)

    def open_team_info(self, *, pointer=False):
        from goal2.ui.s07_team_info import TeamInfoScreen

        desk = self.window.open_career(self.owner)
        if pointer:
            self.click(desk.options[0])
        else:
            self.key(Qt.Key.Key_Return)
        browser = self.window.current()
        self.assertIsInstance(browser, TeamInfoScreen)
        return desk, browser

    def test_native_team_info_browses_committed_rankings_from_keyboard_and_pointer(self):
        from goal2.desktop.native_team_info import read

        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        snapshot = read(campaign)
        opponent = snapshot.opponent
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('browsing cannot launch an engine')):
            for pointer in (False, True):
                with self.subTest(pointer=pointer):
                    desk, browser = self.open_team_info(pointer=pointer)
                    self.assertEqual(browser.chosen(), (opponent.country, opponent.name))
                    self.assertEqual(browser.card, snapshot.card(opponent.country))
                    self.assertEqual(browser.card_view.name.text(), opponent.name)
                    self.assertEqual(browser.card_view.ranks['world'].text(), str(opponent.world_rank))
                    self.assertEqual(browser.marks()[browser.index % 16], 'next opponent')
                    for continental in (False, True):
                        if continental:
                            self.key(Qt.Key.Key_Insert)
                        self.assertEqual(browser.chosen(), (opponent.country, opponent.name))
                        start = browser.index // 16 * 16
                        names = [row.name for row in snapshot.rankings(continental=continental)[start:start + 16]]
                        self.assertEqual(browser.visible_names(), names)
                    index = browser.index
                    direction = Qt.Key.Key_Left if index >= 112 else Qt.Key.Key_Right
                    self.key(direction)
                    self.assertEqual(browser.index, index - 16 if index >= 112 else index + 16)
                    ranking = snapshot.rankings(continental=True)
                    index = browser.index
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(browser.chosen()[0], ranking[min(index + 1, 127)].country)
                    page = browser.index // 16 * 16
                    self.click(browser.rows[0])
                    self.wait_for(lambda: browser.card['country'] == ranking[page].country)
                    self.assertEqual(browser.card_view.name.text(), ranking[page].name)
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), desk)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_team_info_enters_the_selected_countrys_fixtures(self):
        from goal2.ui.s11_fixtures import CHECK, FixturesScreen, LATER_FRIENDLY, LATER_WATCH

        desk, browser = self.open_team_info()
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        self.key(Qt.Key.Key_Insert)
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('viewing fixtures cannot launch a worker')):
            for pointer in (False, True):
                with self.subTest(pointer=pointer):
                    if pointer:
                        own = browser.snapshot.managed_country
                        target = next(i for i, row in enumerate(browser.order) if row[0] == own)
                        pages = target // 16 - browser.index // 16
                        for _ in range(abs(pages)):
                            self.key(Qt.Key.Key_Left if pages < 0 else Qt.Key.Key_Right)
                        self.click(browser.rows[target % 16])
                        self.click(browser.enter_hint)
                    else:
                        self.key(Qt.Key.Key_Return)
                    country, name = browser.chosen()
                    page = self.window.current()
                    self.assertIsInstance(page, FixturesScreen)
                    self.assertEqual(page.country, country)
                    self.assertIn(name, page.heading())
                    self.assertEqual(page.items, browser.snapshot.fixture_list(country)['rows'])
                    self.assertEqual(page.shown_rows()[0][:5], (CHECK, 'Denmark', 'v', 'Sweden', 'friendly'))
                    self.key(Qt.Key.Key_Return)
                    self.assertEqual(page.note.text(), LATER_FRIENDLY)
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(page.index, 1)
                    if not pointer:
                        self.assertEqual(page.shown_rows()[1][0], '')
                        self.click(page.rows[1])
                        self.assertEqual(page.note.text(), LATER_WATCH)
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), browser)
                    self.assertEqual(browser.chosen(), (country, name))
                    self.assertTrue(browser.continental)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_team_info_fixtures_show_a_country_specific_empty_state(self):
        from goal2.ui.s11_fixtures import FixturesScreen

        tables = engine_tables.load()
        image = Image.from_bytes(reference_raw())
        game = image.far(GAME_PTR)
        image.memory[game + 0x26:game + 0x28] = image.memory[game + 0x28:game + 0x2A]
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(tables)))
        _, browser = self.open_team_info()
        _, name = browser.chosen()
        self.key(Qt.Key.Key_Return)
        page = self.window.current()
        self.assertIsInstance(page, FixturesScreen)
        self.assertEqual(page.shown_rows(), [])
        self.assertEqual(page.empty.text(), f'No coming fixtures for {name}.')
        self.assertEqual(page.enter_hint_text(), '')
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), browser)

    def test_native_team_info_space_browses_both_squads_read_only(self):
        from goal2.core.views import player_card, squad
        from goal2.ui.s07_team_info import TeamPlayersScreen
        from goal2.ui.screen import Clickable

        desk, browser = self.open_team_info()
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        image = Image.from_state(before[0], engine_tables.load())
        self.key(Qt.Key.Key_Insert)
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('player browsing cannot launch an engine')), \
             patch('goal2.desktop.native_squad_model.pool', side_effect=AssertionError('player browsing cannot read the pool')):
            for pointer in (False, True):
                with self.subTest(pointer=pointer):
                    if pointer:
                        own = browser.snapshot.managed_country
                        target = next(i for i, row in enumerate(browser.order) if row[0] == own)
                        pages = target // 16 - browser.index // 16
                        for _ in range(abs(pages)):
                            self.key(Qt.Key.Key_Left if pages < 0 else Qt.Key.Key_Right)
                        self.click(browser.rows[target % 16])
                    country, name = browser.chosen()
                    self.assertEqual(country == browser.snapshot.managed_country, pointer)
                    rank_index = browser.index
                    if pointer:
                        control = next(w for w in browser.key_bar.findChildren(Clickable, 'keyItem')
                                       if Qt.Key.Key_Space in w.binding.keys)
                        self.click(control)
                    else:
                        self.key(Qt.Key.Key_Space)
                    page = self.window.current()
                    self.assertIsInstance(page, TeamPlayersScreen)
                    roster = squad(Memory(image), country)
                    self.assertEqual([c['id'] for c in page.cards], [r['player'] for r in roster])
                    self.assertEqual([tuple(row) for row in page.strip.shown_texts()],
                                     [(r['code'], r['name']) for r in roster])
                    self.assertTrue(page.strip.gap.isVisible())
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(page.index, 1)
                    self.click(page.strip.rows[19])
                    self.assertEqual(page.index, 19)
                    self.key(Qt.Key.Key_Up)
                    self.assertEqual(page.index, 18)
                    card = player_card(image, roster[18]['player'])
                    self.assertEqual(page.player_name.text(), card['name'])
                    for field in ('age', 'caps', 'goals', 'skills'):
                        self.assertEqual(page.card.card[field], card[field])
                    for key in (Qt.Key.Key_Return, Qt.Key.Key_R, Qt.Key.Key_C, Qt.Key.Key_T,
                                Qt.Key.Key_F2, Qt.Key.Key_Space):
                        self.key(key)
                        self.assertIs(self.window.current(), page)
                        self.assertEqual(page.index, 18)
                    self.key(Qt.Key.Key_Escape)
                    self.assertIs(self.window.current(), browser)
                    self.assertTrue(browser.continental)
                    self.assertEqual(browser.index, rank_index)
                    self.assertEqual(browser.chosen(), (country, name))
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_team_info_tactics_are_read_only_abroad_and_refresh_after_an_own_edit(self):
        from goal2.core.views import team_tactics
        from goal2.desktop.native_team_info import read
        from goal2.tests.pypy_engine import call
        from goal2.ui.s07_team_info import CountryTacticsScreen
        from goal2.ui.s10_team_tactics import TeamTacticsScreen

        desk, browser = self.open_team_info()
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        image = Image.from_state(before[0], engine_tables.load())
        opponent, _ = browser.chosen()
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('foreign tactics cannot launch an engine')):
            self.key(Qt.Key.Key_T)
            foreign = self.window.current()
            self.assertIsInstance(foreign, CountryTacticsScreen)
            expected = team_tactics(image, opponent)
            self.assertEqual(foreign.lines(), [(row['name'], row['word']) for row in expected['rows']])
            self.assertEqual([tuple(row) for row in foreign.strip.shown_texts()],
                             [(row['code'], row['name']) for row in browser.card['squad']])
            self.key(Qt.Key.Key_Return)
            self.click(foreign.rows[3])
            self.assertEqual(campaign.committed_snapshot(), before)
            self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), browser)

        self.key(Qt.Key.Key_Insert)
        snapshot = read(campaign)
        own = snapshot.managed_country
        own_index = next(i for i, row in enumerate(snapshot.rankings(continental=True)) if row.country == own)
        pages = own_index // 16 - browser.index // 16
        for _ in range(abs(pages)):
            self.key(Qt.Key.Key_Left if pages < 0 else Qt.Key.Key_Right)
        self.click(browser.rows[own_index % 16])
        self.key(Qt.Key.Key_T)
        editor = self.window.current()
        self.assertIsInstance(editor, TeamTacticsScreen)
        self.assertEqual(editor.escape_text, 'team info')
        expected = call('goal2.tests.test_native_team_tactic_t170bo:native', before[0], 5)
        self.key(Qt.Key.Key_Return)
        self.wait_for(lambda: campaign.revision == snapshot.revision + 1)
        self.assertEqual(campaign.state, expected['state'])
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), browser)
        self.assertTrue(browser.continental)
        self.assertEqual(browser.chosen()[0], own)
        self.assertEqual(browser.card, read(campaign).card(own))
        self.assertNotEqual(browser.card['team_tactics'], snapshot.card(own)['team_tactics'])
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)

    def open_team_tactics(self, *, pointer=False):
        from goal2.ui.s10_team_tactics import TeamTacticsScreen
        from goal2.ui.screen import Clickable

        desk = self.window.open_career(self.owner)
        if pointer:
            control = next(w for w in desk.key_bar.findChildren(Clickable, 'keyItem')
                           if Qt.Key.Key_T in w.binding.keys)
            self.click(control)
        else:
            self.key(Qt.Key.Key_T)
        editor = self.window.current()
        self.assertIsInstance(editor, TeamTacticsScreen)
        return desk, editor

    def test_native_desk_team_tactics_keyboard_pointer_and_named_save(self):
        from goal2.core.views import country_card, team_tactics
        from goal2.tests.pypy_engine import call

        campaign = self.owner.campaign
        for pointer, row in ((False, 1), (True, 7)):
            with self.subTest(pointer=pointer):
                image = Image.from_state(campaign.state, engine_tables.load())
                original = team_tactics(image)
                card = country_card(image, original['country'])
                desk, editor = self.open_team_tactics(pointer=pointer)
                self.assertEqual(editor.country.text(), card['name'])
                self.assertEqual(editor.team_header.team['manager'].text(), card['manager'])
                self.assertEqual(editor.team_header.shape['formation'].text(), card['formation'])
                self.assertEqual(editor.card['team_skills'], card['team_skills'])
                self.assertEqual(editor.card['characteristics'], card['characteristics'])
                self.assertTrue(editor.characteristics.isVisible())
                self.assertFalse(editor.performance.isVisible())
                self.assertEqual([tuple(r) for r in editor.strip.shown_texts()],
                                 [(r['code'], r['name']) for r in card['squad']])
                self.assertEqual(editor.lines(),
                                 [(r['name'], r['word'], r['words'][not r['on']]) for r in original['rows']])
                before, revision = campaign.state, campaign.revision
                element = original['rows'][row]['element']
                expected = call('goal2.tests.test_native_team_tactic_t170bo:native', before, element)
                if pointer:
                    self.click(editor.rows[row])
                    self.assertEqual(campaign.state, before)
                    self.click(editor.rows[row])
                else:
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(editor.line, row)
                    self.key(Qt.Key.Key_Return)
                self.wait_for(lambda: campaign.revision == revision + 1)
                self.assertEqual(campaign.state, expected['state'])
                self.assertEqual(campaign.committed_snapshot()[1][-1].action, 'team-tactic')
                updated = team_tactics(Image.from_state(campaign.state, engine_tables.load()))
                self.assertEqual(editor.lines()[row][1], updated['rows'][row]['word'])
                self.key(Qt.Key.Key_Escape)
                self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F7)
        QTest.keyClicks(self.window, 'Native team tactics')
        self.key(Qt.Key.Key_Return)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.model.save_name, 'Native team tactics')
        loaded = saves.load(desk.model.save_path, self.target.goal_dat, native=True)
        self.assertEqual(loaded.campaign.committed_snapshot(), campaign.committed_snapshot())

    def test_native_team_tactics_publishes_once_on_the_visible_owner_thread(self):
        from threading import get_ident
        from goal2.game.native_squad_job import NativeSquadJob

        _, editor = self.open_team_tactics()
        campaign = self.owner.campaign
        before = campaign.committed_snapshot()
        thread = get_ident()
        publish = campaign.publish_management

        def publish_on_ui(*args, **kwargs):
            self.assertEqual(get_ident(), thread)
            self.assertIs(self.window.current(), editor)
            return publish(*args, **kwargs)

        with patch.object(campaign, 'publish_management', side_effect=publish_on_ui) as spy:
            with patch.object(NativeSquadJob, 'poll', return_value=None):
                self.key(Qt.Key.Key_Return)
                job = editor.job
                self.assertIsNotNone(job)
                self.assertIs(job.owner, self.owner)
                self.key(Qt.Key.Key_Return)
                self.click(editor.rows[2])
                self.assertIs(editor.job, job)
                self.assertEqual(editor.line, 0)
                self.key(Qt.Key.Key_F1)
                self.assertIsInstance(self.window.current(), HelpScreen)
                self.wait_for(lambda: not job.results.empty())
            editor._poll()
            self.assertEqual(campaign.committed_snapshot(), before)
            spy.assert_not_called()
            self.key(Qt.Key.Key_Escape)
            self.wait_for(lambda: campaign.revision == 1)
            editor._poll()
            spy.assert_called_once()

    def test_native_team_tactics_discards_late_replies_after_departure(self):
        from threading import Event
        from goal2.game.native_squad_job import NativeSquadJob

        for departure in ('escape', 'replace', 'covered close'):
            with self.subTest(departure=departure):
                self.owner = fixture_owner(reference_raw())
                saves.write(self.owner, self.target.saves, f'Tactics {departure}')
                desk, editor = self.open_team_tactics()
                campaign = self.owner.campaign
                before = campaign.committed_snapshot()
                waiting, release = Event(), Event()
                put = NativeSquadJob.put

                def defer_tactic(job, kind, reply):
                    if kind == 'team_tactic':
                        waiting.set()
                        release.wait(30)
                    put(job, kind, reply)

                with patch.object(NativeSquadJob, 'put', defer_tactic):
                    try:
                        self.key(Qt.Key.Key_Return)
                        job = editor.job
                        self.wait_for(waiting.is_set)
                        if departure == 'escape':
                            self.key(Qt.Key.Key_Escape)
                            self.assertIs(self.window.current(), desk)
                            self.key(Qt.Key.Key_Space)
                            squad = self.window.current()
                            self.key(Qt.Key.Key_R)
                            self.assertIn('already running', squad.note.text())
                        elif departure == 'replace':
                            self.window.open_career(fixture_owner(reference_raw()))
                        else:
                            self.key(Qt.Key.Key_F1)
                            self.assertIsInstance(self.window.current(), HelpScreen)
                            self.window.close()
                            self.assertFalse(self.window.isVisible())
                        self.assertTrue(job.cancelled.is_set())
                        self.assertIs(job.shared.match, job)
                    finally:
                        release.set()
                    self.wait_for(lambda: not job.results.empty())
                    self.assertEqual(job.poll(), ('team_tactic_cancelled', None))
                self.assertIsNone(job.shared.match)
                self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_team_tactics_retains_newer_revision_and_read_only_refuses(self):
        from goal2.core.views import team_tactics
        from goal2.game.native_squad_job import NativeSquadJob
        from goal2.tests.pypy_engine import call

        _, editor = self.open_team_tactics()
        campaign = self.owner.campaign
        before = campaign.state
        rival = call('goal2.tests.test_native_team_tactic_t170bo:native', before, 8)
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_Return)
            job = editor.job
            self.wait_for(lambda: not job.results.empty())
            campaign.publish_management(rival['state'], action='team-tactic', revision=0,
                                        input_hash=rival['input_hash'], output_hash=rival['output_hash'])
        self.wait_for(lambda: editor.job is None)
        self.assertIn('stale', editor.message)
        self.assertEqual(campaign.state, rival['state'])
        image = Image.from_state(campaign.state, engine_tables.load())
        self.assertEqual(editor.lines()[-1][1], team_tactics(image)['rows'][-1]['word'])

        image.memory[image.DS * 16 + 0xC20] = 1
        self.owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
        _, editor = self.open_team_tactics()
        before = self.owner.campaign.committed_snapshot()
        with patch('goal2.ui.native_desk_tactics.NativeSquadJob',
                   side_effect=AssertionError('view-only tactics must not start a worker')):
            self.key(Qt.Key.Key_Return)
        self.assertIn('viewing only', editor.message)
        self.assertEqual(self.owner.campaign.committed_snapshot(), before)

    def open_position_screen(self):
        saves.write(self.owner, self.target.saves, 'Native positions')
        self.window.start()
        self.key(Qt.Key.Key_Return)
        desk = self.window.current()
        self.key(Qt.Key.Key_Space)
        return desk, self.window.current()

    def test_native_tactics_edit_squad_and_pool_and_restore_from_named_save(self):
        from goal2.tests.pypy_engine import call
        from goal2.ui.s09_player_tactics import LINES, PlayerTacticsScreen
        from goal2.ui.screen import Clickable

        desk, squad = self.open_position_screen()
        campaign = desk.model.campaign
        for pane in ('squad', 'pool'):
            with self.subTest(pane=pane):
                if pane == 'pool':
                    self.key(Qt.Key.Key_Right)
                player = squad.current()
                before, revision = campaign.state, campaign.revision
                if pane == 'squad':
                    self.key(Qt.Key.Key_T)
                else:
                    control = next(w for w in squad.key_bar.findChildren(Clickable, 'keyItem')
                                   if Qt.Key.Key_T in w.binding.keys)
                    self.click(control)
                editor = self.window.current()
                self.assertIsInstance(editor, PlayerTacticsScreen)
                self.assertEqual(editor.word, player)
                self.assertEqual(editor.card(), squad.card.card)
                self.assertEqual(tuple(row[0] for row in editor.lines()), LINES)
                self.assertFalse(editor.marks)
                if pane == 'squad':
                    self.key(Qt.Key.Key_Up)
                    self.assertEqual(editor.line, 3)
                    self.key(Qt.Key.Key_Down)
                    self.assertEqual(editor.line, 0)
                    self.key(Qt.Key.Key_Right)
                    self.assertEqual(editor.line, 1)
                else:
                    self.click(editor.rows[2])
                    self.assertEqual(editor.line, 2)
                    self.assertEqual(campaign.state, before)
                line = editor.line
                expected = call('goal2.tests.test_native_own_tactic_t170bl:native', before, player, line + 1)
                if pane == 'squad':
                    self.key(Qt.Key.Key_Return)
                else:
                    self.click(editor.rows[line])
                self.wait_for(lambda: campaign.revision == revision + 1)
                self.assertEqual(campaign.state, expected['state'])
                self.assertEqual(campaign.committed_snapshot()[1][-1].action, 'player-tactic')
                row = editor.card()['tactics'][line]
                self.assertEqual(editor.lines()[line], (row[0], row[1] + (' P' if row[2] else '')))
                edited_card = editor.card()
                self.key(Qt.Key.Key_Escape)
                self.assertIs(self.window.current(), squad)
                self.assertEqual(squad.side, pane)
                self.assertEqual(squad.current(), player)
                self.assertEqual(squad.card.card, edited_card)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F7)
        self.key(Qt.Key.Key_Return)
        restored = saves.load(desk.model.save_path, self.target.goal_dat, native=True)
        self.assertEqual(restored.campaign.committed_snapshot(), campaign.committed_snapshot())

    def test_native_tactic_waits_until_help_uncover_and_publishes_on_ui_thread(self):
        from threading import get_ident
        from goal2.game.native_squad_job import NativeSquadJob

        desk, squad = self.open_position_screen()
        self.key(Qt.Key.Key_T)
        editor = self.window.current()
        campaign = desk.model.campaign
        before = campaign.committed_snapshot()
        thread = get_ident()
        publish = campaign.publish_management

        def publish_on_ui(*args, **kwargs):
            self.assertEqual(get_ident(), thread)
            return publish(*args, **kwargs)

        with patch.object(campaign, 'publish_management', side_effect=publish_on_ui) as publish_spy:
            with patch.object(NativeSquadJob, 'poll', return_value=None):
                self.key(Qt.Key.Key_Return)
                job = editor.squad_job
                self.assertEqual(editor.enter_hint_text(), 'Please wait')
                self.assertFalse(editor.navigation_hint.isVisibleTo(editor))
                self.key(Qt.Key.Key_Return)
                self.assertIs(editor.squad_job, job)
                self.key(Qt.Key.Key_F1)
                self.assertIsInstance(self.window.current(), HelpScreen)
                self.wait_for(lambda: not job.results.empty())
            editor._poll_tactic()
            self.assertEqual(campaign.committed_snapshot(), before)
            publish_spy.assert_not_called()
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), editor)
            self.wait_for(lambda: campaign.revision == 1)
            publish_spy.assert_called_once()
            self.assertTrue(editor.navigation_hint.isVisibleTo(editor))
        self.assertIs(editor.model, squad.model)

    def test_native_tactic_departure_fences_late_delivery_on_all_paths(self):
        from threading import Event
        from goal2.game.native_squad_job import NativeSquadJob

        for departure in ('escape', 'replace', 'covered close'):
            with self.subTest(departure=departure):
                desk, squad = self.open_position_screen()
                campaign = desk.model.campaign
                before = campaign.committed_snapshot()
                self.key(Qt.Key.Key_T)
                editor = self.window.current()
                waiting, release = Event(), Event()
                original_put = NativeSquadJob.put

                def defer_tactic(job, kind, reply):
                    if kind == 'own_tactic':
                        waiting.set()
                        release.wait(30)
                    original_put(job, kind, reply)

                with patch.object(NativeSquadJob, 'put', defer_tactic):
                    try:
                        self.key(Qt.Key.Key_Return)
                        job = editor.squad_job
                        self.assertIsNotNone(job)
                        self.wait_for(waiting.is_set)
                        if departure == 'escape':
                            self.key(Qt.Key.Key_Escape)
                            self.assertIs(self.window.current(), squad)
                            self.key(Qt.Key.Key_R)
                            self.assertIn('already running', squad.note.text())
                        elif departure == 'replace':
                            self.window.open_career(fixture_owner(reference_raw()))
                        else:
                            self.key(Qt.Key.Key_F1)
                            self.assertIsInstance(self.window.current(), HelpScreen)
                            self.window.close()
                            self.assertFalse(self.window.isVisible())
                        self.assertTrue(job.cancelled.is_set())
                        self.assertIs(job.shared.match, job)
                    finally:
                        release.set()
                    self.wait_for(lambda: not job.results.empty())
                    self.assertEqual(job.poll(), ('own_tactic_cancelled', None))
                self.assertIsNone(job.shared.match)
                self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_tactic_stale_result_does_not_overwrite_a_newer_edit(self):
        from goal2.game.native_squad_job import NativeSquadJob
        from goal2.tests.pypy_engine import call

        desk, squad = self.open_position_screen()
        campaign = desk.model.campaign
        player = squad.current()
        other = squad.rows()[1]['id']
        rival = call('goal2.tests.test_native_position_t170bf:produce', campaign.state, other, 'R')
        self.key(Qt.Key.Key_T)
        editor = self.window.current()
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_Return)
            job = editor.squad_job
            self.assertIsNotNone(job)
            self.wait_for(lambda: not job.results.empty())
            campaign.publish_management(rival['state'], action='player-position', revision=0,
                                        input_hash=rival['input_hash'], output_hash=rival['output_hash'])
        self.wait_for(lambda: editor.squad_job is None)
        self.assertIn('stale', editor.message)
        self.assertEqual(campaign.state, rival['state'])
        self.assertEqual(campaign.revision, 1)
        self.assertIs(editor.model, squad.model)
        self.assertEqual(editor.word, player)
        self.key(Qt.Key.Key_Escape)
        self.assertEqual(squad.current(), player)

    def test_native_enter_moves_squad_and_exchanges_in_both_orders(self):
        from goal2.tests.pypy_engine import call

        desk, page = self.open_position_screen()
        campaign = desk.model.campaign
        self.assertEqual(page.enter_hint_text(), 'Move player')
        for first_side, second_side in (('squad', 'squad'), ('pool', 'squad'), ('squad', 'pool')):
            with self.subTest(order=(first_side, second_side)):
                before, revision = campaign.state, campaign.revision
                page.show_side(first_side)
                first = page.current()
                self.key(Qt.Key.Key_Return)
                self.wait_for(lambda: page.picked == (first_side, first))
                self.assertEqual(page.enter_hint_text(), 'Put here')
                self.assertEqual(campaign.state, before)
                if first_side == second_side:
                    self.key(Qt.Key.Key_Down)
                else:
                    self.key(Qt.Key.Key_Left if second_side == 'squad' else Qt.Key.Key_Right)
                second = page.current()
                expected = call('goal2.tests.test_native_roster_move_t170bi:native', before, first, second)
                self.click(page.strip.rows[page.cursor[second_side] - page.page() * page.strip.PAGE])
                self.wait_for(lambda: campaign.revision == revision + 1)
                self.assertEqual(campaign.state, expected['state'])
                if first_side == second_side:
                    self.assertEqual(page.current(), second)
                self.assertIsNone(page.picked)
                self.assertEqual(page.enter_hint_text(), 'Move player')
                self.assertEqual(campaign.committed_snapshot()[1][-1].action, 'squad-move')
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F7)
        self.key(Qt.Key.Key_Return)
        restored = saves.load(desk.model.save_path, self.target.goal_dat, native=True)
        self.assertEqual(restored.campaign.committed_snapshot(), campaign.committed_snapshot())

    def test_native_enter_clears_mark_before_escape_returns_to_desk(self):
        desk, page = self.open_position_screen()
        before = desk.model.campaign.committed_snapshot()
        first = page.current()
        with patch('goal2.game.engine_process.EngineProcess.__init__',
                   side_effect=AssertionError('a local squad mark must not open a worker')):
            self.key(Qt.Key.Key_Return)
            self.assertEqual(page.picked, ('squad', first))
            self.key(Qt.Key.Key_Return)
            self.assertIsNone(page.picked)
            self.key(Qt.Key.Key_Return)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), page)
            self.assertIsNone(page.picked)
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
        self.assertEqual(desk.model.campaign.committed_snapshot(), before)

    def test_native_enter_finals_gate_refuses_before_pool_mark_or_swap(self):
        import hashlib
        import json
        from goal2.core import Core
        from goal2.core.driver import Driver
        from goal2.tests.test_best_twenty_finals_t183d import FIXTURE, REPORT

        requires.require(modules=('unicorn',), files=(FIXTURE,))
        raw = (requires.CACHE / FIXTURE).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), json.loads(REPORT.read_text())['fixture']['sha256'])
        driver = Driver(Core.load(raw, goal_dat=requires.CACHE / 'GOAL.DAT'))
        image = Image.from_memory_component(driver.wait.state.memory_component())
        campaign = SeasonCampaign(image.state(engine_tables.load()))
        desk = self.window.open_career(NativeSaveOwner(campaign))
        page = desk.select_squad()
        before = campaign.committed_snapshot()
        self.key(Qt.Key.Key_Right)
        self.key(Qt.Key.Key_Return)
        self.wait_for(lambda: page.squad_job is None)
        self.assertIn('during finals', page.note.text())
        self.assertIsNone(page.picked)
        self.assertEqual(page.enter_hint_text(), 'Move player')
        self.key(Qt.Key.Key_Left)
        marked = ('squad', page.current())
        self.key(Qt.Key.Key_Return)
        self.assertEqual(page.picked, marked)
        self.key(Qt.Key.Key_Right)
        self.key(Qt.Key.Key_Return)
        self.wait_for(lambda: page.squad_job is None)
        self.assertIn('during finals', page.note.text())
        self.assertEqual(page.picked, marked)
        self.assertEqual(page.enter_hint_text(), 'Put here')
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_escape_drops_late_pool_permission_and_roster_candidate(self):
        from goal2.game.native_squad_job import NativeSquadJob

        desk, page = self.open_position_screen()
        before = desk.model.campaign.committed_snapshot()
        self.key(Qt.Key.Key_Right)
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_Return)
            job = page.squad_job
            self.assertEqual(job.operation, 'pool_pick')
            self.assertIsNone(page.picked)
            self.assertEqual(page.enter_hint_text(), 'Please wait')
            self.wait_for(lambda: not job.results.empty())
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), desk)
            self.assertTrue(job.cancelled.is_set())
        self.assertEqual(desk.model.campaign.committed_snapshot(), before)
        fresh = desk.select_squad()
        self.assertIsNone(fresh.picked)
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_Return)
            self.key(Qt.Key.Key_Down)
            self.key(Qt.Key.Key_Return)
            job = fresh.squad_job
            self.assertEqual(job.operation, 'roster_move')
            self.wait_for(lambda: not job.results.empty())
            self.key(Qt.Key.Key_Escape)
            self.assertIs(self.window.current(), fresh)
            self.assertTrue(job.cancelled.is_set())
            self.assertIsNone(fresh.picked)
        self.assertEqual(desk.model.campaign.committed_snapshot(), before)

    def test_roster_candidate_cannot_publish_over_a_newer_position(self):
        from goal2.game.native_squad_job import NativeSquadJob
        from goal2.tests.pypy_engine import call

        desk, page = self.open_position_screen()
        campaign = desk.model.campaign
        other = page.rows()[2]['id']
        rival = call('goal2.tests.test_native_position_t170bf:produce', campaign.state, other, 'R')
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_Return)
            self.key(Qt.Key.Key_Down)
            self.key(Qt.Key.Key_Return)
            job = page.squad_job
            self.assertEqual(job.operation, 'roster_move')
            self.wait_for(lambda: not job.results.empty())
            campaign.publish_management(rival['state'], action='player-position', revision=0,
                                        input_hash=rival['input_hash'], output_hash=rival['output_hash'])
        self.wait_for(lambda: page.squad_job is None)
        self.assertIn('stale', page.note.text())
        self.assertIsNone(page.picked)
        self.assertEqual(campaign.revision, 1)
        self.assertEqual(campaign.state, rival['state'])

    def test_native_squad_and_pool_positions_commit_from_keyboard_and_mouse(self):
        from goal2.core.views import pool
        from goal2.tests.pypy_engine import call
        from goal2.ui.screen import Clickable

        desk, page = self.open_position_screen()
        campaign = desk.model.campaign
        for key in (Qt.Key.Key_R, Qt.Key.Key_C):
            self.assertTrue(any(binding.shown and key in binding.keys for binding in page.bindings))
        self.key(Qt.Key.Key_Down)
        for side in ('squad', 'pool'):
            if side == 'pool':
                self.key(Qt.Key.Key_Right)
                # Choose a player for whom the native R edit visibly reorders the pool.
                initial = [row['id'] for row in page.rows()]
                for index, word in enumerate(initial):
                    candidate = call('goal2.tests.test_native_position_t170bf:produce', campaign.state, word, 'R')
                    edited = Image.from_state(candidate['state'], engine_tables.load())
                    after = [row['player'] for row in pool(edited)['rows'] if row['player']]
                    if after.index(word) != index:
                        page.move(index)
                        break
                else:
                    self.fail('no actual reorder from the original pool fixture')
            word = page.current()
            for letter in ('R', 'C'):
                before = campaign.revision
                result = call('goal2.tests.test_native_position_t170bf:produce', campaign.state, word, letter)
                if letter == 'R':
                    self.key(Qt.Key.Key_R)
                else:
                    item = next(widget for widget in page.key_bar.findChildren(Clickable, 'keyItem')
                                if Qt.Key.Key_C in widget.binding.keys)
                    self.click(item)
                self.wait_for(lambda: page.squad_job is None)
                self.assertEqual(campaign.state, result['state'])
                self.assertEqual(campaign.revision, before + 1)
                self.assertEqual(page.current(), word)
                self.assertEqual(page.model.state.players[word][6], result['position'])
                self.assertEqual(page.card.card['role'], page.current_row()['role'])
                if side == 'pool' and letter == 'R':
                    self.assertNotEqual(page.cursor['pool'], index)
        self.key(Qt.Key.Key_Escape)
        self.assertIs(self.window.current(), desk)
        self.key(Qt.Key.Key_F7)
        self.key(Qt.Key.Key_Return)
        restored = saves.load(desk.model.save_path, self.target.goal_dat, native=True)
        self.assertEqual(restored.campaign.committed_snapshot(), campaign.committed_snapshot())

    def test_native_position_discards_stale_candidate_and_reloads_current_roster(self):
        from goal2.game.native_squad_job import NativeSquadJob
        from goal2.tests.pypy_engine import call

        desk, page = self.open_position_screen()
        campaign = desk.model.campaign
        other = page.rows()[1]['id']
        rival = call('goal2.tests.test_native_position_t170bf:produce', campaign.state, other, 'R')
        with patch.object(NativeSquadJob, 'poll', return_value=None):
            self.key(Qt.Key.Key_R)
            job = page.squad_job
            self.assertIsNotNone(job)
            self.key(Qt.Key.Key_C)
            self.assertIs(page.squad_job, job)
            self.wait_for(lambda: not job.results.empty())
            self.assertEqual(campaign.revision, 0)
            campaign.publish_management(rival['state'], action='player-position', revision=0,
                                        input_hash=rival['input_hash'], output_hash=rival['output_hash'])
        self.wait_for(lambda: page.squad_job is None)
        self.assertIn('stale', page.note.text())
        self.assertEqual(campaign.revision, 1)
        self.assertEqual(campaign.state, rival['state'])
        self.assertEqual(page.model.state.players[other][6], rival['position'])

    def test_departure_fences_late_worker_delivery_and_keeps_shared_lease(self):
        from threading import Event
        from goal2.game.native_squad_job import NativeSquadJob

        for departure in ('escape', 'replace', 'close'):
            with self.subTest(departure=departure):
                desk, page = self.open_position_screen()
                campaign = desk.model.campaign
                before = campaign.committed_snapshot()
                waiting, release = Event(), Event()
                actual_put = NativeSquadJob.put

                def defer_position(job, kind, value):
                    if kind == 'position':
                        waiting.set()
                        release.wait(30)
                    actual_put(job, kind, value)

                with patch.object(NativeSquadJob, 'put', defer_position):
                    try:
                        self.key(Qt.Key.Key_R)
                        job = page.squad_job
                        self.assertIsNotNone(job)
                        self.wait_for(waiting.is_set)
                        self.assertIs(job.shared.match, job)
                        if departure == 'escape':
                            self.key(Qt.Key.Key_Escape)
                            self.assertIs(self.window.current(), desk)
                            desk.play_next_game()
                            self.assertIs(self.window.current(), desk)
                            self.assertIn('already running', desk.note.text())
                        elif departure == 'replace':
                            self.window.open_career(fixture_owner(reference_raw()))
                        else:
                            self.window.leave()
                            self.assertFalse(self.window.isVisible())
                        self.assertTrue(job.cancelled.is_set())
                        self.assertIs(job.shared.match, job)
                    finally:
                        release.set()
                    self.wait_for(lambda: not job.results.empty())
                    self.assertEqual(job.poll(), ('position_cancelled', None))
                self.assertIsNone(job.shared.match)
                self.assertEqual(campaign.committed_snapshot(), before)

    def test_native_position_refusal_keeps_the_committed_card(self):
        image = Image.from_bytes(reference_raw())
        memory = Memory(image)
        image.memory[image.far(GAME_PTR) + 0x47 + memory.game(1)] = 1
        campaign = SeasonCampaign(image.state(engine_tables.load()))
        desk = self.window.open_career(NativeSaveOwner(campaign))
        page = desk.select_squad()
        card = page.card.card
        before = campaign.committed_snapshot()
        self.key(Qt.Key.Key_R)
        self.wait_for(lambda: page.squad_job is None)
        self.assertIn('active native manager', page.note.text())
        self.assertEqual(page.card.card, card)
        self.assertEqual(campaign.committed_snapshot(), before)

    def test_committed_refresh_clears_previous_opponent_and_quit_can_save_the_new_revision(self):
        saves.write(self.owner, self.target.saves, 'Sweden next')
        desk = self.window.open_career(self.owner)
        self.assertEqual(desk.opponent_name.text(), 'Sweden')

        image = Image.from_bytes(reference_raw())
        memory = Memory(image)
        image.memory[image.far(GAME_PTR) + 0x47 + memory.game(1)] = 1
        output = image.state(engine_tables.load())
        session = SeasonSession(self.owner.campaign.state)
        with patch('goal2.game.season.route.play_round', return_value=step('complete', output)):
            observation = session.advance()
        publication = SeasonPublication(self.owner.campaign)
        token = publication.begin(observation).token
        prepared = publication.prepare_completion(token, session)
        prepared.run()
        desk.shown()
        self.assertEqual(desk.opponent_name.text(), 'Sweden')
        publication.publish_prepared(token, prepared)
        desk.shown()
        self.assertEqual(desk.opponent_name.text(), '')
        self.assertEqual(desk.opponent_name.text(), '')       # [T410] the original leaves the frame empty
        self.assertEqual(desk.opponent_ranks['continent'].text(), '')
        self.assertEqual(desk.opponent_ranks['continent'].caption.text(), '')
        self.assertEqual(desk.opponent_kind.text(), 'No scheduled match')
        self.assertIn('dismissed', desk.note.text())
        self.assertTrue(self.owner.unsaved)

        self.key(Qt.Key.Key_F10)
        self.key(Qt.Key.Key_Y)
        self.assertIsInstance(self.window.current(), QuestionScreen)
        self.key(Qt.Key.Key_Y)
        self.assertIsInstance(self.window.current(), SaveScreen)
        self.key(Qt.Key.Key_Return)
        self.assertFalse(self.window.isVisible())
        restored = saves.load(self.owner.save_path, self.target.goal_dat, native=True)
        self.assertEqual(restored.desk_view(), self.owner.desk_view())
        self.assertEqual(restored.campaign.revision, 1)

    def test_invalid_replacement_keeps_current_desk_and_career(self):
        desk = self.window.open_career(self.owner)
        replacement = NativeSaveOwner(SeasonCampaign(self.owner.campaign.state))
        with patch.object(replacement, 'desk_view', side_effect=ValueError('damaged boundary')):
            with self.assertRaisesRegex(ValueError, 'damaged boundary'):
                self.window.open_career(replacement)
        self.assertIs(self.window.current(), desk)
        self.assertEqual(self.window.stack, [desk])
        self.assertIs(self.window.career, self.owner)
