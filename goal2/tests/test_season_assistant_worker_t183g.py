"""[designed: T183g/#1000] Worker binding, cancellation and retention over the real framing."""
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import queue
import subprocess
import threading
import unittest
from unittest.mock import patch

from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.engine_server import Server, read_packet, write_packet
from goal2.game.season import canonical_hash
from goal2.game.session_save import _restore_json_value
from goal2.tests import requires
from goal2.tests.test_season_assistant_t183e import reply
from goal2.tests.test_season_session_t170b import state


def request(action, number, **fields):
    return dict(op='season_assistant', request=number, action=action, **fields)


def prepare(number, value):
    return request('prepare', number, input_hash=canonical_hash(value))


class Cancellation(unittest.TestCase):
    def setUp(self):
        self.output = io.BytesIO()
        self.server = Server(io.BytesIO(), self.output)
        self.initial = state()
        self.server.season.dispatch(dict(op='season', action='open', request=1, state=self.initial))

    def test_only_the_current_well_formed_cancel_interrupts_preparation(self):
        for header, payload in (
            ({'op': 'season_assistant_cancel', 'request': 1}, b''),
            ({'op': 'season_assistant_cancel', 'request': 2, 'extra': True}, b''),
            ({'op': 'season_assistant_cancel', 'request': 2, 'size': 1}, b'x'),
            ({'op': 'season_assistant_cancel', 'request': 2}, b''),
        ):
            self.server.inbox.put((header, payload))

        def interrupted(value, *, check_cancel):
            value['header'] = 'private mutation'
            check_cancel()
            self.fail('the matching cancel must interrupt preparation')

        with patch('goal2.game.best_twenty.recommend', side_effect=interrupted):
            self.server._season_assistant(prepare(2, self.initial), b'')
        self.output.seek(0)
        header, payload = read_packet(self.output)
        self.assertEqual((header, payload), (dict(kind='season_assistant_cancelled', value={'request': 2}), b''))
        self.assertIsNone(read_packet(self.output))
        self.assertEqual(self.server.season.session.state, self.initial)
        with patch('goal2.game.best_twenty.recommend', return_value=reply(self.initial)):
            result = self.server.season.assistant(prepare(3, self.initial))
        self.assertIsNotNone(result['proposal'])

    def test_backend_error_leaves_live_season_and_releases_prepare(self):
        def fail(value, **_):
            value['header'] = 'private mutation'
            raise RuntimeError('failed copied operation')
        with patch('goal2.game.best_twenty.recommend', side_effect=fail):
            self.server._season_assistant(prepare(2, self.initial), b'')
        self.output.seek(0)
        header, payload = read_packet(self.output)
        self.assertEqual(header['kind'], 'season_assistant_error')
        self.assertEqual(header['value']['request'], 2)
        self.assertEqual(payload, b'')
        self.assertEqual(self.server.season.session.state, self.initial)
        with patch('goal2.game.best_twenty.recommend', return_value=reply(self.initial)):
            self.assertIsNotNone(self.server.season.assistant(prepare(3, self.initial))['proposal'])


class RawPipe:
    """A framed client with bounded reads on Linux and Windows."""
    def __init__(self):
        from goal2.game.engine_python import engine_python
        self.process = subprocess.Popen([engine_python(), '-m', 'goal2.game.engine_server'],
                                        cwd=Path(__file__).resolve().parents[2],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.replies = queue.Queue()
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        try:
            while (packet := read_packet(self.process.stdout)) is not None:
                self.replies.put(packet)
        except Exception as exc:
            self.replies.put(exc)
        finally:
            self.replies.put(None)

    def send(self, header, value=None):
        data = b'' if value is None else json.dumps(value).encode('utf-8')
        write_packet(self.process.stdin, header, data)

    def receive(self):
        packet = self.replies.get(timeout=60)
        if isinstance(packet, Exception):
            raise packet
        if packet is None:
            raise RuntimeError('native worker closed before its reply')
        header, payload = packet
        return header['kind'], _restore_json_value(header['value'], 'native assistant test'), (
            json.loads(payload) if payload else None)

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait(timeout=10)
        self.reader.join(10)
        self.process.stdin.close()
        self.process.stdout.close()


class Native(unittest.TestCase):
    def worker(self, value):
        pipe = RawPipe()
        self.addCleanup(pipe.close)
        kind, identity, _ = pipe.receive()
        self.assertEqual(kind, 'ready')
        self.assertEqual(identity['implementation'], 'PyPy')
        pipe.send(dict(op='season', action='open', request=1), dict(state=value, keys=None))
        kind, packet, restored = pipe.receive()
        self.assertEqual((kind, packet['request'], restored), ('season', 1, value))
        return pipe

    def opening(self):
        from goal2.tests.test_best_twenty_t183a import OriginalAction
        driver = OriginalAction().source()
        value = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        return value, OriginalAction().compare(driver)

    def test_opening_commit_abort_late_cancel_and_held_refusal_over_actual_pipe(self):
        from goal2.tests.test_best_twenty_t183a import records
        before, original = self.opening()
        pipe = self.worker(before)
        pipe.send(prepare(2, before))
        kind, offered, candidate = pipe.receive()
        self.assertEqual((kind, offered['request']), ('season_assistant', 2))
        token = offered['proposal']
        self.assertEqual(token['prepare_request'], 2)
        self.assertEqual(token['input_hash'], canonical_hash(before))
        self.assertEqual(token['output_hash'], canonical_hash(candidate))
        self.assertEqual(offered['observation']['output_hash'], token['output_hash'])
        self.assertEqual(records(Image.from_state(candidate, engine_tables.load())),
                         records(Image.from_state(original['state'], engine_tables.load())))

        pipe.send(dict(op='season_assistant_cancel', request=2))
        pipe.send(dict(op='season', action='observe', request=3))
        self.assertEqual(pipe.receive()[2], before)
        for number, action in enumerate(('open', 'discard', 'advance'), 4):
            payload = dict(state=before, keys=None) if action == 'open' else None
            pipe.send(dict(op='season', action=action, request=number), payload)
            kind, error, raw = pipe.receive()
            self.assertEqual((kind, error['lost'], raw), ('season_error', False, None))
        pipe.send(prepare(7, before))
        self.assertEqual(pipe.receive()[0], 'season_assistant_error')
        pipe.send(request('commit', 8, proposal=dict(token, output_hash='wrong')))
        self.assertEqual(pipe.receive()[0], 'season_assistant_error')
        pipe.send(dict(op='assistant', request=8, input_hash=canonical_hash(before)), before)
        self.assertEqual(pipe.receive()[0], 'assistant_error')
        pipe.send(request('abort', 8, proposal=token))
        self.assertEqual(pipe.receive()[0], 'season_assistant_error')
        pipe.send(request('abort', 9, proposal=token))
        self.assertEqual(pipe.receive(), ('season_assistant', dict(request=9, action='abort', proposal=token), None))

        pipe.send(prepare(10, before))
        kind, offered, second = pipe.receive()
        self.assertEqual((kind, second), ('season_assistant', candidate))
        self.assertGreater(offered['proposal']['id'], token['id'])
        pipe.send(dict(op='season_assistant_cancel', request=2))
        pipe.send(request('commit', 11, proposal=token))
        self.assertEqual(pipe.receive()[0], 'season_assistant_error')
        pipe.send(request('commit', 12, proposal=offered['proposal']))
        kind, committed, value = pipe.receive()
        self.assertEqual((kind, committed['proposal'], value), ('season_assistant', offered['proposal'], candidate))
        pipe.send(dict(op='season', action='observe', request=13))
        self.assertEqual(pipe.receive()[2], candidate)
        pipe.send(dict(op='season', action='advance', request=14))
        kind, boundary, value = pipe.receive()
        self.assertEqual((kind, boundary['observation']['status']), ('season', 'match'))
        pipe.send(prepare(15, value))
        self.assertEqual(pipe.receive()[0], 'season_assistant_error')

    def test_old_proposal_cannot_commit_in_replacement_process(self):
        before, _ = self.opening()
        prior = self.worker(before)
        prior.send(prepare(2, before))
        old = prior.receive()[1]['proposal']
        prior.send(dict(op='quit'))
        self.assertEqual(prior.process.wait(timeout=15), 0)

        current = self.worker(before)
        current.send(prepare(2, before))
        proposal = current.receive()[1]['proposal']
        self.assertEqual({key: value for key, value in old.items() if key != 'worker'},
                         {key: value for key, value in proposal.items() if key != 'worker'})
        self.assertNotEqual(proposal['worker'], old['worker'])
        current.send(request('commit', 3, proposal=old))
        self.assertEqual(current.receive()[0], 'season_assistant_error')
        current.send(request('abort', 4, proposal=proposal))
        self.assertEqual(current.receive()[0], 'season_assistant')

    def test_genuine_finals_refusal_returns_only_live_observation(self):
        from goal2.core import Core
        from goal2.core.driver import Driver
        from goal2.tests.test_best_twenty_finals_t183d import FIXTURE, REPORT
        from goal2.tests.test_best_twenty_t183a import OriginalAction
        requires.require(modules=('unicorn',), files=(FIXTURE, 'GOAL.DAT'))
        raw = (requires.CACHE / FIXTURE).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), json.loads(REPORT.read_text())['fixture']['sha256'])
        driver = Driver(Core.load(raw, goal_dat=requires.CACHE / 'GOAL.DAT'))
        before = Image.from_memory_component(driver.wait.state.memory_component()).state(engine_tables.load())
        expected = OriginalAction().compare(driver)
        pipe = self.worker(before)
        pipe.send(prepare(2, before))
        kind, refused, candidate = pipe.receive()
        self.assertEqual((kind, refused['selection']['refusal']), ('season_assistant', expected['refusal']))
        self.assertIsNone(refused['proposal'])
        self.assertIsNone(candidate)
        self.assertEqual(refused['observation']['output_hash'], canonical_hash(before))
        pipe.send(dict(op='season', action='observe', request=3))
        self.assertEqual(pipe.receive()[2], before)
