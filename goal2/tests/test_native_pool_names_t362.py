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
from goal2.game.match_board import recent_lines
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


class OnTheScreen(unittest.TestCase):
    """[#1236; T426] The lines the player reads, not the formatter's answer: they had the original's stock names again (*Barker*, *GOAL by Gillie*)."""

    def setUp(self):
        from goal2.tests.test_native_pitch_t170ad import WindowControls
        self.case = case = WindowControls()
        case.setUpClass()
        case.setUp()
        self.addCleanup(case.doCleanups)
        path = requires.CACHE / 'GOAL.DAT'
        holland = next(number for number, (country, *_) in table().items() if country == 'Holland')
        clock = native_new_game.clock(2028, datetime.datetime(2026, 12, 17, 15, 30))
        campaign = SeasonCampaign.new_career(native_new_game.new_game(path, clock, holland, 'K Ees'))
        image = Image.from_state(campaign.state, engine_tables.load())
        self.controller = case.screen.controller
        self.names = NativeEventNames(image, load(path.read_bytes()), SimpleNamespace(names_memory=None, name_intent={}))
        self.controller._event_names = self.names
        self.word = _NativeSquadModel(campaign, path).pool_view()['reserves'][0]['id']
        self.stock, self.shown = (name.partition(' ')[2] for name in self.names.names(self.word))
        self.assertNotEqual(self.stock, self.shown)

    def line(self, template, minute):
        from goal2.tests.test_native_driver_t170ac import event
        text = ' '.join(self.names.templates[template].replace('\x01', f' {self.stock} ').split())
        return dict(event('commentary', dict(template=template, players=[self.word, 0], text=text, team=0)), minute=minute, score=[0, 0])

    def test_the_commentary_and_the_band_say_the_names_of_the_career(self):
        from goal2.tests.test_season_pitch_t170ab import frame
        goal = next(i for i, text in enumerate(self.names.templates) if 'GOAL' in text and '\x01' in text)
        other = next(i for i, text in enumerate(self.names.templates) if '\x01' in text and '\x02' not in text and i != goal)
        sent = [self.line(other, 3), self.line(goal, 4)]
        self.case.tick()
        for total, line in enumerate(sent, 4):         # the pitch asks for one thing at a time
            self.case.owner.batch(events=[line], total=total)
            self.case.tick()
        self.case.owner.batch(frames=[frame(0, 5)], total=5)
        self.case.tick()
        self.case.app.processEvents()                 # the painted sample shows the events up to it
        self.case.tick()
        screen = self.case.screen
        screen.refresh()
        self.assertEqual(len(screen.lines), 2)
        for line, words in zip(screen.lines, screen.band.events):
            self.assertIn(self.shown, line)
            self.assertNotIn(self.stock, line)
            self.assertIn(words.text(), line)
        self.assertIn('GOAL', screen.lines[1])
        self.assertNotIn(self.stock, screen.commentary.text())
        # the board and the menu take their last lines from the same events; the engine's own stay as they came
        self.assertIn(self.shown, recent_lines(self.controller.shown())[-1][0])
        self.assertEqual([e['data']['text'] for e in self.controller._events if e['kind'] == 'commentary'], [e['data']['text'] for e in sent])

    def test_your_side_is_said_by_its_name_in_its_shirts_colour(self):
        screen = self.case.screen
        self.assertEqual(screen.side_tag.text(), 'YOUR SIDE: ONE')
        self.assertEqual(screen.side_tag.palette().color(screen.side_tag.foregroundRole()).name(), screen.kits.colour(0).lower())
