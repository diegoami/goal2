"""[designed: #1144] The native assistant's pool recruits keep their country's authored names."""

import datetime
import time
from types import SimpleNamespace
import unittest

from goal2.core.views import Memory
from goal2.data import load
from goal2.desktop.core_names import resolver_for
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, native_new_game, native_season_save
from goal2.game.memory_names import overlay
from goal2.game.native_assistant_job import NativeAssistantJob
from goal2.game.pool_names import table
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import pypy_engine, requires

requires.require(modules=('PySide6',), files=('GOAL.DAT',))

from goal2.ui.native_pitch import NativeEventNames  # noqa: E402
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
        names = NativeEventNames(image, load(path.read_bytes()), SimpleNamespace(names_memory=None, name_intent={}))
        template = next(i for i, text in enumerate(names.templates) if '\x01' in text and '\x02' not in text)
        raw_surname = memory.raw_player_name(word).partition(' ')[2]
        for unused in (0, 0xFFFF):
            with self.subTest(unused=unused):
                commentary = {'kind': 'commentary', 'data': {
                    'template': template, 'players': [word, unused], 'text': raw_surname}}
                presented = names.event(commentary)
                self.assertIn(full_name(pool, word).partition(' ')[2], presented['data']['text'])
                self.assertEqual(commentary['data']['text'], raw_surname)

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

    def test_explicit_name_from_the_original_bank_wins_after_reload(self):
        path = requires.CACHE / 'GOAL.DAT'
        italy = next(number for number, (country, *_) in table().items() if country == 'Italy')
        clock = native_new_game.clock(2028, datetime.datetime(2026, 12, 17, 15, 30))
        state = native_new_game.new_game(path, clock, italy, 'R Rossi')
        campaign = SeasonCampaign.new_career(state)
        pool = _NativeSquadModel(campaign, path)
        word = pool.pool_view()['reserves'][0]['id']
        image = Image.from_state(state, engine_tables.load())
        original = Memory(image).raw_player_name(word)
        initial, surname = original.split(' ', 1)
        chosen = f"{'Z' if initial != 'Z' else 'Y'} {surname}"
        edit = pypy_engine.call('goal2.game.native_player_name:rename_player', state, word, chosen)
        campaign.publish_management(edit['state'], action='player-name', revision=0,
                                    input_hash=edit['input_hash'], output_hash=edit['output_hash'])
        restored = native_season_save.decode(native_season_save.encode(campaign))
        self.assertEqual(full_name(_NativeSquadModel(restored, path), word), chosen)
        image = Image.from_state(restored.state, engine_tables.load())
        live = overlay(load(path.read_bytes()), image.memory_component(), explicit=restored.name_intent)
        self.assertEqual(f'{live.player_initials[word]} {live.player_names[word]}', chosen)
