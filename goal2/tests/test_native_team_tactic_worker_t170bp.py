"""[designed: T170bp] Actual PyPy team tactics and malformed standalone replies."""

import json
import queue
import sys
import unittest

from goal2.engine.original_match import Image
from goal2.game import engine_tables
from goal2.game.engine_process import EngineProcess
from goal2.game.engine_server import read_packet, write_packet
from goal2.game.native_team_tactic import team_tactic_context
from goal2.game.season import canonical_hash
from goal2.game.season_publication import SeasonCampaign
from goal2.tests.pypy_engine import call
from goal2.tests.test_prematch_preview_t170s import reference_raw


def controlled_worker():
    """[designed: T170bp] A host-side malformed reply control without a PortMachine."""
    incoming, outgoing = sys.stdin.buffer, sys.stdout.buffer
    mode = sys.argv[-1]
    header, raw = read_packet(incoming)
    if mode == 'dead':
        return
    write_packet(outgoing, {'kind': 'ready', 'value': {}})
    if mode == 'timeout':
        read_packet(incoming)
        return

    state = json.loads(raw)
    tables = engine_tables.load()
    image = Image.from_state(state, tables)
    (country, _, _, country_at), row = team_tactic_context(image, header['element'], header['country'])
    bit = 1 << (header['element'] - 1)
    address = country_at + 0x2D
    image.memory[address] ^= bit
    enabled = bool(image.memory[address] & bit)
    if mode == 'byte':
        image.memory[address] ^= 1 << (header['element'] % 8)
    elif mode == 'record':
        image.memory[country_at] ^= 1
    elif mode == 'row':
        mapped = image.DS * 16 + 0x6BBF
        other = 1 if row != 1 else 2
        image.memory[mapped + row], image.memory[mapped + other] = (
            image.memory[mapped + other], image.memory[mapped + row])
    elif mode == 'viewing_only':
        image.memory[image.DS * 16 + 0xC20] = 1
    candidate = image.state(tables)
    binding = {key: header[key] for key in ('request', 'revision', 'input_hash', 'country', 'element')}
    reply = dict(binding, enabled=enabled, output_hash=canonical_hash(candidate))
    data = json.dumps(candidate, separators=(',', ':')).encode('utf8')
    if mode == 'request':
        reply['request'] += 1
    elif mode == 'revision':
        reply['revision'] = False
    elif mode == 'country':
        reply['country'] = country + 1
    elif mode == 'element':
        reply['element'] += 1
    elif mode == 'input_hash':
        reply['input_hash'] = 'wrong'
    elif mode == 'output_hash':
        reply['output_hash'] = 'wrong'
    elif mode == 'numeric_outcome':
        reply['enabled'] = int(enabled)
    elif mode == 'outcome':
        reply['enabled'] = not enabled
    elif mode == 'payload':
        data = b'{'
    elif mode == 'missing_state':
        reply['output_hash'] = None
        data = b''
    write_packet(outgoing, {'kind': 'team_tactic', 'value': reply}, data)
    read_packet(incoming)


class Worker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = Image.from_bytes(reference_raw())
        cls.country, = image.managed_countries()
        cls.squad = image.squad(cls.country)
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

    def submit(self, worker, element=1, *, state=None, revision=0):
        return worker.toggle_team_tactic(self.state if state is None else state, revision=revision,
                                         country=self.country, element=element)

    def test_actual_eight_toggles_equal_direct_and_publish_once(self):
        campaign = SeasonCampaign(self.state)
        worker, replies = self.engine()
        for element in range(1, 9):
            with self.subTest(element=element):
                state, revision = campaign.state, campaign.revision
                expected = call('goal2.tests.test_native_team_tactic_t170bo:native', state, element)
                request = self.submit(worker, element, state=state, revision=revision)
                candidate = self.reply(replies, 'team_tactic')
                self.assertEqual(candidate, dict(expected, request=request, revision=revision))
                self.assertEqual(worker.ready['implementation'], 'PyPy')
                self.assertEqual(worker.generation, 1)
                self.assertEqual(campaign.state, state)
                binding = {field: candidate[field] for field in ('input_hash', 'output_hash', 'revision')}
                row = campaign.publish_management(candidate['state'], action='team-tactic', **binding)
                self.assertEqual(row.action, 'team-tactic')
                self.assertEqual(campaign.revision, revision + 1)
                with self.assertRaisesRegex(ValueError, 'stale'):
                    campaign.publish_management(candidate['state'], action='team-tactic', **binding)

    def test_invalid_input_and_held_season_refuse_before_mutation(self):
        worker, replies = self.engine()
        for country in (False, None, self.country + 1):
            with self.subTest(country=country), self.assertRaisesRegex(ValueError, 'current native manager'):
                worker.toggle_team_tactic(self.state, revision=0, country=country, element=1)
        for element in (False, 0, 9):
            with self.subTest(element=element), self.assertRaisesRegex(ValueError, '1 through 8'):
                self.submit(worker, element)
        self.assertIsNone(worker.pid)
        worker.season_open(self.state)
        self.reply(replies, 'season')
        with self.assertRaisesRegex(ValueError, 'held season'):
            self.submit(worker)
        worker.season_request('discard')
        self.reply(replies, 'season')
        self.submit(worker)
        self.reply(replies, 'team_tactic')
        self.assertEqual(worker.generation, 1)

    def test_cancel_fences_team_candidate_and_blocks_other_management(self):
        worker, replies = self.engine()
        with worker._lock:
            request = self.submit(worker)
            self.assertFalse(worker.cancel_own_tactic(request))
            self.assertFalse(worker.cancel_team_tactic(request + 1))
            self.assertTrue(worker.cancel_team_tactic(request))
            self.assertTrue(worker.busy)
            with self.assertRaisesRegex(ValueError, 'pending'):
                worker.edit_position(self.state, revision=0, player=self.squad[1], key='R')
        self.assertEqual(self.reply(replies, 'team_tactic_cancelled'), {'request': request})
        again = self.submit(worker)
        self.assertGreater(again, request)
        self.assertEqual(self.reply(replies, 'team_tactic')['request'], again)
        self.assertEqual(worker.generation, 1)

    def test_bad_replies_end_the_child_without_replay(self):
        modes = ('request', 'revision', 'country', 'element', 'input_hash', 'output_hash', 'numeric_outcome',
                 'outcome', 'payload', 'missing_state', 'byte', 'record', 'row', 'viewing_only', 'dead')
        for mode in modes:
            with self.subTest(mode=mode):
                worker, replies = self.engine([sys.executable, '-m', __name__, mode])
                request = self.submit(worker)
                death = self.reply(replies, 'death')
                if mode != 'dead':
                    self.assertIn('team_tactic', death['error'])
                self.assertFalse(worker.busy)
                self.assertFalse(worker.cancel_team_tactic(request))
                self.assertIsNone(worker.pid)
        worker.command = None
        again = self.submit(worker)
        self.assertGreater(again, request)
        self.assertEqual(self.reply(replies, 'team_tactic')['request'], again)
        self.assertEqual(worker.generation, 2)

    def test_unresponsive_cancel_holds_slot_through_worker_death(self):
        worker, replies = self.engine([sys.executable, '-m', __name__, 'timeout'], cancel_deadline=1)
        request = self.submit(worker)
        self.reply(replies, 'ready')
        self.assertTrue(worker.cancel_team_tactic(request))
        self.assertTrue(worker.busy)
        self.reply(replies, 'death')
        self.assertFalse(worker.busy)


if __name__ == '__main__':
    controlled_worker()
