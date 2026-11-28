"""[designed: T170bm] Native personal-tactic wire binding and actual PyPy candidates."""

import json
import queue
import sys
import unittest

from goal2.engine.original_match import Image
from goal2.engine.original_match.image import COUNTRIES_PTR, COUNTRY_SIZE, PLAYERS_PTR, PLAYER_SIZE
from goal2.game import engine_tables
from goal2.game.engine_process import EngineProcess
from goal2.game.engine_server import read_packet, write_packet
from goal2.game.native_own_tactic import next_tactics, tactic_context
from goal2.game.season import canonical_hash
from goal2.game.season_publication import SeasonCampaign
from goal2.tests.pypy_engine import call
from goal2.tests.test_best_twenty_t183a import records
from goal2.tests.test_prematch_preview_t170s import reference_raw


def controlled_worker():
    """A host control for individual malformed packets, with no port started."""
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer
    mode = sys.argv[-1]
    header, raw = read_packet(incoming)
    if mode == 'dead':
        return
    write_packet(outgoing, {'kind': 'ready', 'value': {}})
    if mode == 'timeout':
        read_packet(incoming)
        return

    tables = engine_tables.load()
    state = json.loads(raw)
    image = Image.from_state(state, tables)
    player, element = header['player'], header['element']
    _, _, player_at, country_at = tactic_context(image, player)
    expected, setting = next_tactics(image.memory[player_at + 0x0F], image.memory[country_at + 0x2D], element)
    image.memory[player_at + 0x0F] = expected
    if mode == 'byte':
        image.memory[player_at + 0x0F] ^= 0x80
    elif mode == 'record':
        image.memory[player_at + 1] ^= 1
    elif mode == 'country':
        image.memory[player_at] += 1
    candidate = image.state(tables)
    binding = {key: header[key] for key in ('request', 'revision', 'input_hash', 'player', 'element')}
    reply = dict(binding, setting=setting, output_hash=canonical_hash(candidate))
    data = json.dumps(candidate, separators=(',', ':')).encode('utf8')
    if mode == 'request':
        reply['request'] += 1
    elif mode == 'revision':
        reply['revision'] = False
    elif mode == 'player':
        reply['player'] += 1
    elif mode == 'element':
        reply['element'] += 1
    elif mode == 'input_hash':
        reply['input_hash'] = 'wrong'
    elif mode == 'output_hash':
        reply['output_hash'] = 'wrong'
    elif mode == 'numeric_setting':
        reply['setting'] = int(setting) if setting is not None else 0
    elif mode == 'setting':
        reply['setting'] = not setting
    elif mode == 'payload':
        data = b'{'
    elif mode == 'missing_state':
        reply['output_hash'] = None
        data = b''
    write_packet(outgoing, {'kind': 'own_tactic', 'value': reply}, data)
    read_packet(incoming)


class Worker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = Image.from_bytes(reference_raw())
        source = records(image)
        cls.squad = tuple(source['squad'])
        cls.pool = tuple(word for word in source['pool'] if word)
        cls.state = image.state(engine_tables.load())

    def engine(self, command=None, **options):
        replies = queue.Queue()
        worker = EngineProcess(lambda kind, value: replies.put((kind, value)), command=command, **options)
        self.addCleanup(worker.close)
        return worker, replies

    def reply(self, replies, kind):
        actual, value = replies.get(timeout=30)
        if actual == 'ready' and kind != 'ready':
            actual, value = replies.get(timeout=30)
        self.assertEqual(actual, kind, value)
        return value

    def submit(self, worker, player=None, element=1, *, state=None, revision=0):
        return worker.cycle_own_tactic(self.state if state is None else state, revision=revision,
                                       player=self.squad[1] if player is None else player, element=element)

    def test_actual_cycles_equal_direct_producer_and_publish_once(self):
        worker, replies = self.engine()
        campaign = SeasonCampaign(self.state)
        for player, element in ((self.squad[1], 3), (self.pool[2], 4)):
            observed = []
            for _ in range(3):
                state, revision = campaign.state, campaign.revision
                direct = call('goal2.tests.test_native_own_tactic_t170bl:native', state, player, element)
                request = self.submit(worker, player, element, state=state, revision=revision)
                candidate = self.reply(replies, 'own_tactic')
                self.assertEqual(candidate, dict(direct, request=request, revision=revision))
                self.assertEqual(campaign.state, state)
                self.assertEqual(worker.ready['implementation'], 'PyPy')
                self.assertEqual(worker.generation, 1)
                observed.append(candidate['setting'])
                binding = {field: candidate[field] for field in ('input_hash', 'output_hash', 'revision')}
                row = campaign.publish_management(candidate['state'], action='player-tactic', **binding)
                self.assertEqual(row.action, 'player-tactic')
                self.assertEqual(campaign.revision, revision + 1)
                with self.assertRaisesRegex(ValueError, 'stale'):
                    campaign.publish_management(candidate['state'], action='player-tactic', **binding)
            self.assertEqual(set(observed), {None, False, True})

    def test_foreign_pool_inheritance_uses_player_default_over_pipe(self):
        tables = engine_tables.load()
        worker, replies = self.engine()
        player = self.pool[0]
        for default in (0, 1):
            with self.subTest(default=default):
                image = Image.from_state(self.state, tables)
                managed, = image.managed_countries()
                country = managed + 1
                at = image.far(PLAYERS_PTR) + PLAYER_SIZE * player
                image.memory[at] = country
                image.memory[at + 0x0F] = 0x11
                countries = image.far(COUNTRIES_PTR)
                for team, bit in ((managed, 1 - default), (country, default)):
                    address = countries + COUNTRY_SIZE * team + 0x2D
                    image.memory[address] = (image.memory[address] & ~1) | bit
                state = image.state(tables)
                request = self.submit(worker, player, state=state)
                candidate = self.reply(replies, 'own_tactic')
                direct = call('goal2.tests.test_native_own_tactic_t170bl:native', state, player, 1)
                self.assertEqual(candidate, dict(direct, request=request, revision=0))
                self.assertIsNone(candidate['setting'])
                saved = Image.from_state(candidate['state'], tables)
                self.assertEqual(saved.memory[at + 0x0F] & 0x11, default)

    def test_invalid_input_refuses_before_start_and_held_worker_is_excluded(self):
        worker, replies = self.engine()
        self.assertRaises(ValueError, self.submit, worker, 0)
        self.assertRaises(ValueError, self.submit, worker, self.squad[0], True)
        self.assertRaises(ValueError, self.submit, worker, self.squad[0], 5)
        foreign = next(word for word in range(1, 3061) if word not in self.squad + self.pool)
        self.assertRaisesRegex(ValueError, 'current native squad or pool', self.submit, worker, foreign)
        self.assertIsNone(worker.pid)
        worker.season_open(self.state)
        self.reply(replies, 'season')
        self.assertRaisesRegex(ValueError, 'held season', self.submit, worker)
        worker.season_request('discard')
        self.reply(replies, 'season')
        self.submit(worker)
        self.reply(replies, 'own_tactic')
        self.assertEqual(worker.generation, 1)

    def test_cancellation_fences_candidate_and_blocks_other_management(self):
        worker, replies = self.engine()
        with worker._lock:
            request = self.submit(worker)
            self.assertFalse(worker.cancel_position(request))
            self.assertFalse(worker.cancel_own_tactic(request + 1))
            self.assertTrue(worker.cancel_own_tactic(request))
            self.assertTrue(worker.busy)
            with self.assertRaisesRegex(ValueError, 'pending'):
                worker.move_roster(self.state, revision=0, first=self.squad[2], second=self.pool[0])
        self.assertEqual(self.reply(replies, 'own_tactic_cancelled'), {'request': request})
        again = self.submit(worker)
        self.assertGreater(again, request)
        self.assertEqual(self.reply(replies, 'own_tactic')['request'], again)
        self.assertEqual(worker.generation, 1)

    def test_bad_replies_are_rejected_and_restart_never_replays(self):
        modes = ('request', 'revision', 'player', 'element', 'input_hash', 'output_hash',
                 'numeric_setting', 'setting', 'payload', 'missing_state', 'byte', 'record', 'country', 'dead')
        for mode in modes:
            with self.subTest(mode=mode):
                worker, replies = self.engine([sys.executable, '-m', __name__, mode])
                request = self.submit(worker)
                death = self.reply(replies, 'death')
                if mode != 'dead':
                    self.assertIn('own_tactic', death['error'])
                self.assertFalse(worker.busy)
                self.assertFalse(worker.cancel_own_tactic(request))
                self.assertIsNone(worker.pid)
        worker.command = None
        again = self.submit(worker)
        self.assertGreater(again, request)
        self.assertEqual(self.reply(replies, 'own_tactic')['request'], again)
        self.assertEqual(worker.generation, 2)

    def test_unresponsive_cancellation_holds_slot_through_death(self):
        worker, replies = self.engine([sys.executable, '-m', __name__, 'timeout'], cancel_deadline=1)
        request = self.submit(worker)
        self.reply(replies, 'ready')
        self.assertTrue(worker.cancel_own_tactic(request))
        self.assertTrue(worker.busy)
        self.reply(replies, 'death')
        self.assertFalse(worker.busy)


if __name__ == '__main__':
    controlled_worker()
