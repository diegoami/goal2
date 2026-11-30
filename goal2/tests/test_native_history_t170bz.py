"""[designed: T170bz] Verify native History against actual original-key pages."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import views
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_core_continuation_t111 import ARTIFACTS as CONTINENTAL, loaded as continental
from goal2.tests.test_core_desktop_t105 import Oracle
from goal2.tests.test_core_team_t107 import start
from goal2.tests.test_core_world_t113 import ARTIFACTS as WORLD, loaded as world
from goal2.ui import saves


@requires.need(modules=('unicorn',), files=('e006-r0001-main.sav', CONTINENTAL[1]['name'],
                                           WORLD[1]['name'], 'GOAL.DAT'))
class History(Oracle, unittest.TestCase):
    def test_current_native_history_matches_the_original_and_named_save(self):
        from goal2.desktop.native_history import read

        for create in (start, lambda: continental(1), lambda: world(1)):
            driver = create()
            image = Image.from_memory_component(driver.wait.state.memory_component())
            owner = NativeSaveOwner(SeasonCampaign(image.state(engine_tables.load())))
            before = owner.campaign.committed_snapshot()
            with patch('goal2.game.engine_process.EngineProcess.__init__',
                       side_effect=AssertionError('History is a committed read')):
                history = read(owner.campaign)
            wait = driver.goto('history')
            with self.subTest(season=history['results'][-1]['season']):
                self.assertEqual(history, views.history(wait.state, history['country']))
                self.check_history(wait, history)
                with TemporaryDirectory() as directory:
                    path = saves.write(owner, Path(directory), 'Native History')
                    restored = saves.load(path, requires.CACHE / 'GOAL.DAT', native=True)
                    self.assertEqual(read(restored.campaign), history)
                self.assertEqual(owner.campaign.committed_snapshot(), before)

