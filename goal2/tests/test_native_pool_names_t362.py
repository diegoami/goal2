"""[designed: #1144] The native assistant's pool recruits keep their country's authored names."""

import datetime
import time
import unittest

from goal2.core.views import Memory
from goal2.desktop.core_names import resolver_for
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, native_new_game
from goal2.game.native_assistant_job import NativeAssistantJob
from goal2.game.pool_names import table
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from goal2.ui.native_squad import _NativeSquadModel  # noqa: E402
from goal2.ui.squad_card import full_name  # noqa: E402


class ItalianNames(unittest.TestCase):
    def test_pool_and_recruits_use_the_existing_italian_profile(self):
        path = requires.CACHE / 'GOAL.DAT'
        italy = next(number for number, (country, *_) in table().items() if country == 'Italy')
        clock = native_new_game.clock(2028, datetime.datetime(2026, 12, 17, 15, 30))
        state = native_new_game.new_game(path, clock, italy, 'R Rossi')
        campaign = SeasonCampaign.new_career(state)
        owner = NativeSaveOwner(campaign)
        pool = _NativeSquadModel(campaign, path)
        image = Image.from_state(state, engine_tables.load())
        memory = Memory(image)
        resolver = resolver_for(image, path)
        word = pool.pool_view()['reserves'][0]['id']
        self.assertNotEqual(full_name(pool, word), memory.raw_player_name(word))
        self.assertEqual(full_name(pool, word), resolver(word, memory.raw_player_name(word)))

        job = NativeAssistantJob(owner, campaign.revision)
        self.addCleanup(job.cancel)
        deadline = time.monotonic() + 180
        result = job.poll()
        while result is None and time.monotonic() < deadline:
            time.sleep(0.02)
            result = job.poll()
        self.assertIsNotNone(result, 'the assistant did not return')
        kind, reply = result
        self.assertEqual(kind, 'committed', reply)
        recruited = reply['selection']['recruited']
        self.assertTrue(recruited)
        selected = recruited + [word for word in campaign.extra_squad if word is not None]
        state, _ = campaign.committed_snapshot()
        image = Image.from_state(state, engine_tables.load())
        memory = Memory(image)
        resolver = resolver_for(image, path)
        squad = _NativeSquadModel(campaign, path)
        for word in selected:
            with self.subTest(player=word):
                self.assertEqual(full_name(squad, word), resolver(word, memory.raw_player_name(word)))
        desk = owner.desk_view(data_path=path)
        for player in desk.squad:
            if player.player in recruited:
                self.assertEqual(player.name, full_name(squad, player.player))
