"""[designed: T183h/#1003] EngineProcess ownership of a staged native assistant."""
from copy import deepcopy
from io import BytesIO
import json
import queue
import threading
import unittest
from unittest.mock import Mock, patch

from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.engine_process import EngineProcess, _Life
from goal2.game.engine_server import ProtocolError, encode_packet
from goal2.game.season import canonical_hash
from goal2.game.session_save import _json_value
from goal2.tests.test_season_session_t170b import state


class Leases(unittest.TestCase):
    def setUp(self):
        self.engine = EngineProcess(Mock(), cancel_deadline=60)
        self.life = _Life(Mock())
        self.engine._life = self.life
        self.engine._season_active = True
        self.engine._send = Mock()
        self.before = state()
        self.digest = canonical_hash(self.before)
        self.selection = dict(allowed=True, refusal=None, changed=False, recruited=[], country=7, manager=1)
        self.observation = dict(call_number=1, status='complete', input_hash=self.digest, output_hash=self.digest,
                                played_fixtures=(), news_pages=(), rng_words=(1, 2))

    def reply(self, kind, value, candidate=None):
        data = b'' if candidate is None else json.dumps(candidate).encode()
        return self.engine._decode(self.life, dict(kind=kind, value=_json_value(value)), data)

    def offer(self, number, **fields):
        proposal = dict(id=1, worker='1' * 32, prepare_request=number,
                        input_hash=self.digest, output_hash=self.digest)
        return dict(request=number, action='prepare', proposal=proposal, selection=deepcopy(self.selection),
                    observation=deepcopy(self.observation), **fields)

    def test_owner_holds_lease_and_commits_the_private_binding(self):
        number = self.engine.prepare_season_assistant(self.digest)
        self.assertTrue(self.engine.busy)
        original = self.offer(number)
        kind, offered = self.reply('season_assistant', original, self.before)
        self.assertEqual(kind, 'season_assistant')
        self.assertTrue(self.engine.busy)
        with self.assertRaises(ValueError):
            self.engine.season_request('observe')
        with self.assertRaises(ValueError):
            self.engine.season_open(self.before)
        with self.assertRaises(ValueError):
            self.engine.assistant(self.before)
        errors = queue.Queue()

        def other_thread():
            try:
                self.engine.commit_season_assistant(number)
            except ValueError as exc:
                errors.put(str(exc))

        thread = threading.Thread(target=other_thread)
        thread.start()
        thread.join(5)
        self.assertIn('owner thread', errors.get_nowait())
        offered['proposal']['output_hash'] = 'edited'
        offered['selection']['recruited'].append(8)
        self.engine.commit_season_assistant(number)
        write = self.engine._send.call_args.args[0]
        self.assertEqual(write['proposal'], original['proposal'])
        self.assertFalse(self.engine.cancel_season_assistant(number))
        result = dict(original, request=write['request'], action='commit')
        kind, accepted = self.reply('season_assistant', result, self.before)
        self.assertEqual((kind, accepted['request'], accepted['state']), ('season_assistant', number, self.before))
        self.assertFalse(self.engine.busy)
        self.assertRaises(ValueError, self.engine.commit_season_assistant, number)

    def test_cancel_crossing_a_prepare_reply_holds_until_abort_ack(self):
        with patch('goal2.game.engine_process.threading.Timer') as timer:
            number = self.engine.prepare_season_assistant(self.digest)
            self.assertTrue(self.engine.cancel_season_assistant(number))
            self.assertEqual(self.engine._send.call_args.args[0], dict(op='season_assistant_cancel', request=number))
            original = self.offer(number)
            self.assertIsNone(self.reply('season_assistant', original, self.before))
            abort = self.engine._send.call_args.args[0]
            self.assertEqual((abort['action'], abort['proposal']), ('abort', original['proposal']))
            self.assertTrue(self.engine.busy)
            self.assertRaises(ValueError, self.engine.commit_season_assistant, number)
            self.assertEqual(self.reply('season_assistant', dict(request=abort['request'], action='abort',
                                                                proposal=abort['proposal'])),
                             ('season_assistant_cancelled', {'request': number}))
            self.assertFalse(self.engine.busy)
            timer.return_value.cancel.assert_called_once()

    def test_bad_reply_and_old_deadline_cannot_reach_a_replacement(self):
        with patch('goal2.game.engine_process.threading.Timer') as timer:
            number = self.engine.prepare_season_assistant(self.digest)
            self.engine.cancel_season_assistant(number)
            old = timer.call_args
            malformed = self.offer(number)
            malformed['proposal']['output_hash'] = '2' * 64
            self.life.process.stdout = BytesIO(encode_packet(
                dict(kind='season_assistant', value=_json_value(malformed)), json.dumps(self.before).encode()))
            self.engine._read(self.life)
            self.life.process.kill.assert_called_once()
            self.engine.on_reply.assert_called_once()
            kind, failure = self.engine.on_reply.call_args.args
            self.assertEqual(kind, 'death')
            self.assertIn('ProtocolError', failure['error'])
            self.assertFalse(self.engine.busy)
            self.assertRaises(ValueError, self.engine.prepare_season_assistant, self.digest)
            replacement = _Life(Mock())
            self.engine._life = replacement
            self.engine._season_active = True
            later = self.engine.prepare_season_assistant(self.digest)
            self.assertGreater(later, number)
            old.args[1](*old.kwargs['args'])
            replacement.process.kill.assert_not_called()
            self.assertIsNone(self.reply('season_assistant_cancelled', {'request': number}))

    def test_early_cancel_and_refusal_release_the_lease(self):
        with patch('goal2.game.engine_process.threading.Timer') as timer:
            number = self.engine.prepare_season_assistant(self.digest)
            self.assertTrue(self.engine.cancel_season_assistant(number))
            self.assertEqual(self.reply('season_assistant_cancelled', {'request': number}),
                             ('season_assistant_cancelled', {'request': number}))
            self.assertFalse(self.engine.busy)
            timer.return_value.cancel.assert_called_once()
        number = self.engine.prepare_season_assistant(self.digest)
        refused = self.offer(number)
        refused['proposal'] = None
        refused['selection'].update(allowed=False, refusal='finals')
        self.assertEqual(self.reply('season_assistant', refused), ('season_assistant', refused))
        self.assertFalse(self.engine.busy)

    def test_commit_must_echo_the_accepted_observation_and_state(self):
        number = self.engine.prepare_season_assistant(self.digest)
        original = self.offer(number)
        self.reply('season_assistant', original, self.before)
        self.engine.commit_season_assistant(number)
        committed = dict(original, request=self.engine._send.call_args.args[0]['request'], action='commit')
        corrupt = deepcopy(self.before)
        corrupt['header'] = 'changed'
        self.assertRaises(ProtocolError, self.reply, 'season_assistant', committed, corrupt)
        different = dict(committed, observation=dict(self.observation, rng_words=(3, 4)))
        self.assertRaises(ProtocolError, self.reply, 'season_assistant', different, self.before)
        self.assertTrue(self.engine.busy)


class Native(unittest.TestCase):
    def test_actual_pipe_abort_then_commit(self):
        from goal2.tests.test_best_twenty_t183a import OriginalAction, records

        driver = OriginalAction().source()
        before = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        expected = OriginalAction().compare(driver)
        queue_ = queue.Queue()
        engine = EngineProcess(lambda kind, value: queue_.put((kind, value)))
        self.addCleanup(engine.close)

        def next_reply(kind):
            found, value = queue_.get(timeout=45)
            self.assertEqual(found, kind, value)
            return value

        engine.season_open(before)
        self.assertEqual(next_reply('ready')['implementation'], 'PyPy')
        self.assertEqual(next_reply('season')['state'], before)
        pid = engine.pid
        first = engine.prepare_season_assistant(canonical_hash(before))
        tentative = next_reply('season_assistant')
        self.assertTrue(engine.cancel_season_assistant(first))
        self.assertEqual(next_reply('season_assistant_cancelled'), {'request': first})
        engine.season_request('observe')
        self.assertEqual(next_reply('season')['state'], before)
        second = engine.prepare_season_assistant(canonical_hash(before))
        next_reply('season_assistant')
        engine.commit_season_assistant(second)
        accepted = next_reply('season_assistant')
        self.assertEqual(accepted['request'], second)
        self.assertEqual(accepted['state'], tentative['state'])
        self.assertEqual(records(Image.from_state(accepted['state'], engine_tables.load())),
                         records(Image.from_state(expected['state'], engine_tables.load())))
        engine.season_request('observe')
        self.assertEqual(next_reply('season')['state'], accepted['state'])
        self.assertEqual(engine.pid, pid)

    def test_process_loss_drops_a_proposal_and_requires_explicit_open(self):
        from goal2.tests.test_best_twenty_t183a import OriginalAction

        driver = OriginalAction().source()
        value = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        replies = queue.Queue()
        engine = EngineProcess(lambda kind, reply: replies.put((kind, reply)))
        self.addCleanup(engine.close)
        engine.season_open(value)
        self.assertEqual(replies.get(timeout=45)[0], 'ready')
        self.assertEqual(replies.get(timeout=45)[0], 'season')
        old = engine.prepare_season_assistant(canonical_hash(value))
        self.assertEqual(replies.get(timeout=45)[0], 'season_assistant')
        engine.process.kill()
        self.assertEqual(replies.get(timeout=45)[0], 'death')
        self.assertFalse(engine.busy)
        self.assertRaises(ValueError, engine.commit_season_assistant, old)
        self.assertRaises(ValueError, engine.prepare_season_assistant, canonical_hash(value))
        engine.season_open(value)
        self.assertEqual(replies.get(timeout=45)[0], 'ready')
        kind, boundary = replies.get(timeout=45)
        self.assertEqual((kind, boundary['state']), ('season', value))
        self.assertEqual(engine.generation, 2)
