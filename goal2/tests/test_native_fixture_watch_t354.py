"""[designed: T354, #570] Watching another country's match: the fixture list's tick as a one-byte state edit, host-checked.

[confirmed: goal2-archaeology T146, F041 A, E044] The tick is the first byte of the fixture record, 0xFF (an auto result) to 0xFE
(to be watched); it is for a pending fixture of two unmanaged countries in the coming call's list and never for a managed one. This
module holds the op, the host's one-byte check, the campaign's publication check and the process round trip, over the reference state
moved to its second round (fixtures 2 to 4 are computer matches; fixture 5 is the managed slot that ends the call). No PySide6: the
PyPy child imports this module by name.
"""
import queue
import unittest

from goal2.core.views import Memory, native_round_fixtures
from goal2.engine.original_match import Image
from goal2.engine.original_match.image import GAME_PTR
from goal2.game import engine_tables
from goal2.game.engine_process import EngineProcess
from goal2.game.native_fixture_watch import AUTO, WATCH, toggle_fixture_watch, verify_fixture_watch_edit, watch_context
from goal2.game.native_management_wire import fixture_watch_check
from goal2.game.season import canonical_hash
from goal2.game.season_publication import PublishedManagementEdit, SeasonCampaign
from goal2.tests import requires
from goal2.tests.test_prematch_preview_t170s import reference_raw


def second_round():
    """The reference state with the calendar at fixture 2: the coming call lists the computer fixtures 2 to 4 and the managed 5."""
    image = Image.from_bytes(reference_raw())
    at = image.far(GAME_PTR) + 0x26
    image.memory[at:at + 2] = (2).to_bytes(2, 'little')
    return image.state(engine_tables.load())


def rows(state):
    image = Image.from_state(state, engine_tables.load())
    return {row['fixture_id']: row for row in native_round_fixtures(image, image.managed_countries()[0])}


def tamper(state, change):
    image = Image.from_state(state, engine_tables.load())
    change(image)
    return image.state(engine_tables.load())


class Op(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = second_round()

    def test_the_round_lists_the_computer_matches_unticked_and_the_managed_one_watched(self):
        listed = rows(self.state)
        self.assertEqual(sorted(listed), [2, 3, 4, 5])
        self.assertEqual([listed[n]['own'] for n in (2, 3, 4, 5)], [False, False, False, True])
        self.assertEqual([listed[n]['watch'] for n in (2, 3, 4, 5)], [False, False, False, True])

    def test_a_tick_is_one_byte_and_the_list_reports_it(self):
        result = toggle_fixture_watch(self.state, 3)
        self.assertEqual((result['fixture'], result['watch']), (3, True))
        before = Image.from_state(self.state, engine_tables.load())
        after = Image.from_state(result['state'], engine_tables.load())
        changed = [at for at, (a, b) in enumerate(zip(before.memory, after.memory)) if a != b]
        self.assertEqual(len(changed), 1)
        self.assertEqual((before.memory[changed[0]], after.memory[changed[0]]), (AUTO, WATCH))
        listed = rows(result['state'])
        self.assertEqual([listed[n]['watch'] for n in (2, 3, 4, 5)], [False, True, False, True])
        verify_fixture_watch_edit(before, after)
        # unticking is the same edit back, to the byte
        back = toggle_fixture_watch(result['state'], 3)
        self.assertEqual((back['watch'], back['output_hash']), (False, canonical_hash(self.state)))

    def test_the_managed_slot_a_fixture_outside_the_round_and_a_played_one_cannot_be_ticked(self):
        for number in (5, 1, 6, 0, -1, 99999, True, '3', None):
            with self.subTest(number=number), self.assertRaises(ValueError):
                toggle_fixture_watch(self.state, number)
        played = tamper(self.state, lambda image: image.memory.__setitem__(
            image.far(0xA92B) + 8 * 2 - 8 + 0, 0x01))
        with self.assertRaises(ValueError):
            toggle_fixture_watch(played, 3 - 1)

    def test_the_campaign_installs_one_tick_and_nothing_else_under_the_fixture_watch_action(self):
        campaign = SeasonCampaign(self.state)
        result = toggle_fixture_watch(campaign.state, 4)
        record = campaign.publish_management(result['state'], action='fixture-watch', revision=campaign.revision,
                                             input_hash=result['input_hash'], output_hash=result['output_hash'])
        self.assertEqual(record, PublishedManagementEdit('fixture-watch', result['input_hash'], result['output_hash']))
        self.assertTrue(rows(campaign.state)[4]['watch'])
        # a name edit is not a tick; a tick of two fixtures is not one; the managed slot is not tickable
        from goal2.core.views import PLAYER_INITIALS
        campaign = SeasonCampaign(self.state)
        named = {'state': tamper(self.state, lambda image: image.memory.__setitem__(
            Memory(image).far(PLAYER_INITIALS) + 125, image.memory[Memory(image).far(PLAYER_INITIALS) + 125] ^ 1))}
        two = tamper(toggle_fixture_watch(self.state, 2)['state'],
                     lambda image: image.memory.__setitem__(image.far(0xA92B) + 8 * 3 - 8, WATCH))
        managed = tamper(self.state, lambda image: image.memory.__setitem__(image.far(0xA92B) + 8 * 5 - 8, AUTO))
        for label, state in (('a name', named['state']), ('two ticks', two), ('the managed slot', managed)):
            with self.subTest(change=label), self.assertRaises(ValueError):
                campaign.publish_management(state, action='fixture-watch', revision=campaign.revision,
                                            input_hash=canonical_hash(self.state), output_hash=canonical_hash(state))
        with self.assertRaises(ValueError):
            campaign.publish_management(toggle_fixture_watch(self.state, 2)['state'], action='player-name',
                                        revision=campaign.revision, input_hash=canonical_hash(self.state),
                                        output_hash=toggle_fixture_watch(self.state, 2)['output_hash'])


class Check(unittest.TestCase):
    """The host's check of a worker's reply."""

    @classmethod
    def setUpClass(cls):
        cls.state = second_round()
        cls.result = toggle_fixture_watch(cls.state, 3)
        cls.fields = {'watch': True}

    def verify(self, state, fields=None, number=3):
        return fixture_watch_check(self.state, number)(state, self.fields if fields is None else fields)

    def test_the_real_candidate_passes(self):
        self.verify(self.result['state'])

    def test_a_reply_that_changes_more_than_the_one_byte_or_the_wrong_one_is_refused(self):
        at = lambda image, n: image.far(0xA92B) + 8 * n - 8   # noqa: E731
        changes = {
            'another fixture ticked too': lambda image: image.memory.__setitem__(at(image, 4), WATCH),
            'his score byte': lambda image: image.memory.__setitem__(at(image, 3) + 1, 9),
            'a career byte': lambda image: image.memory.__setitem__(image.DS * 16 + 0x100, image.memory[image.DS * 16 + 0x100] ^ 1),
            'the managed slot unticked': lambda image: image.memory.__setitem__(at(image, 5), AUTO),
        }
        for label, change in changes.items():
            with self.subTest(change=label), self.assertRaises(ValueError):
                self.verify(tamper(self.result['state'], change))
        with self.assertRaisesRegex(ValueError, 'differs'):
            self.verify(self.state)       # the input returned as the candidate

    def test_a_reply_with_other_fields_or_the_opposite_toggle_is_refused(self):
        for fields in ({'watch': False}, {}, {'fixture': 3, 'watch': True}, {'watch': True, 'extra': 1}, {'watch': 1}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.verify(self.result['state'], fields)

    def test_a_request_for_the_managed_slot_is_refused_before_any_pipe(self):
        with self.assertRaises(ValueError):
            fixture_watch_check(self.state, 5)


def candidate(state, number):
    import sys
    assert sys.implementation.name == 'pypy'
    return toggle_fixture_watch(state, number)


class Worker(unittest.TestCase):
    """The real PyPy child: the request, the reply, the publication and the cancel."""

    @classmethod
    def setUpClass(cls):
        cls.state = second_round()

    def engine(self):
        replies = queue.Queue()
        worker = EngineProcess(lambda kind, value: replies.put((kind, value)))
        self.addCleanup(worker.close)
        return worker, replies

    def reply(self, replies, kind):
        actual, value = replies.get(timeout=60)
        if actual == 'ready' and kind != 'ready':
            actual, value = replies.get(timeout=60)
        self.assertEqual(actual, kind, value)
        return value

    def test_real_pypy_tick_matches_direct_publishes_once_and_cancels(self):
        from goal2.tests.pypy_engine import call
        worker, replies = self.engine()
        campaign = SeasonCampaign(self.state)
        control = call('goal2.tests.test_native_fixture_watch_t354:candidate', campaign.state, 2)
        request = worker.toggle_fixture_watch(campaign.state, revision=campaign.revision, fixture=2)
        result = self.reply(replies, 'fixture_watch')
        self.assertEqual(worker.ready['implementation'], 'PyPy')
        self.assertEqual(result, dict(control, request=request, revision=campaign.revision))
        fields = {k: result[k] for k in ('revision', 'input_hash', 'output_hash')}
        campaign.publish_management(result['state'], action='fixture-watch', **fields)
        self.assertTrue(rows(campaign.state)[2]['watch'])
        with self.assertRaisesRegex(ValueError, 'stale'):
            campaign.publish_management(result['state'], action='fixture-watch', **fields)
        # a refusal before the pipe keeps the child; a cancel fences the reply
        with self.assertRaises(ValueError):
            worker.toggle_fixture_watch(campaign.state, revision=campaign.revision, fixture=5)
        self.assertFalse(worker.busy)
        with worker._lock:
            request = worker.toggle_fixture_watch(campaign.state, revision=campaign.revision, fixture=3)
            self.assertFalse(worker.cancel_fixture_watch(request + 1))
            self.assertTrue(worker.cancel_fixture_watch(request))
        self.assertEqual(self.reply(replies, 'fixture_watch_cancelled'), {'request': request})
        self.assertEqual(worker.generation, 1)


def probe(state, ticks, default_keys=False):
    """Under PyPy: a press from `state` with `ticks` ticked, every stop played with default answers; `default_keys` plays it with
    the route's own default key policy (always N), as every session did before T355."""
    import sys
    assert sys.implementation.name == 'pypy'
    from goal2.engine.original_match import route
    from goal2.game.season import SeasonSession
    marked = state
    for number in ticks:
        marked = toggle_fixture_watch(marked, number)['state']
    from goal2.game.watch_keys import WatchKeys
    session = SeasonSession(marked, keys=route.Keys(route.DEFAULT_KEYS) if default_keys else WatchKeys())
    stops = []
    observation = session.press()
    while observation.status == 'match':
        match = session.pending_match
        count = 0
        for event in match.events():
            count += 1
            if event.kind == 'decision':
                match.answer()
        stops.append(dict(side=match.side, managed=match.opts.get('managed'), first=match.opts['first'],
                          second=match.opts['second'], index=match.opts['index'], events=count))
        observation = session.resume(match)
        if len(stops) >= 6:
            break
    return dict(stops=stops, status=observation.status, output_hash=observation.output_hash,
                rng=list(observation.rng_words))


class Policy(unittest.TestCase):
    """[designed: T355] The key policy of the watch question."""

    @classmethod
    def setUpClass(cls):
        cls.state = second_round()

    def keys(self, ticks):
        from goal2.game.watch_keys import WatchKeys
        state = self.state
        for number in ticks:
            state = toggle_fixture_watch(state, number)['state']
        keys = WatchKeys()
        keys.arm(state, engine_tables.load())
        return keys

    @staticmethod
    def asked(keys, number):
        from types import SimpleNamespace
        from goal2.engine.original_match.image import GAME_PTR
        machine = SimpleNamespace(far=lambda at: 0x1000, word_at=lambda at: number if at == 0x1000 + 0x26 else None)
        assert GAME_PTR
        return keys._ask(SimpleNamespace(m=machine), 'site')

    def test_a_ticked_computer_fixture_is_answered_y_once_and_everything_else_n(self):
        from goal2.engine.original_match import route
        from goal2.game.watch_keys import KEY_Y
        keys = self.keys([2, 4])
        self.assertEqual(keys.ticked, frozenset({2, 4}))
        self.assertEqual(self.asked(keys, 2), KEY_Y)
        self.assertEqual(self.asked(keys, 2), route.KEY_N)       # asked again (a re-asked kind): the decision was made
        self.assertEqual(self.asked(keys, 3), route.KEY_N)       # not ticked
        self.assertEqual(self.asked(keys, 5), route.KEY_N)       # the managed slot is never a tick
        self.assertEqual(self.asked(keys, 4), KEY_Y)

    def test_nothing_ticked_is_the_default_policy_and_the_managed_slot_is_not_a_tick(self):
        from goal2.engine.original_match import route
        keys = self.keys([])
        self.assertEqual(keys.ticked, frozenset())
        for number in (2, 3, 4, 5):
            self.assertEqual(self.asked(keys, number), route.KEY_N)
        self.assertEqual({k: v for k, v in keys.policy.items() if k != '214B:157C<0791:E86E'},
                         {k: v for k, v in route.DEFAULT_KEYS.items() if k != '214B:157C<0791:E86E'})

    def test_a_session_answers_the_watch_question_from_ticks_only_when_the_host_asks(self):
        # [designed: T355] a state of an original save may hold a tick of its own (a computer fixture at 0xFE): until a host can show
        # a computer match it asks for nothing, and the route's own default (N) plays as before
        from goal2.engine.original_match import route
        from goal2.game.season import SeasonSession
        from goal2.game.watch_keys import WatchKeys
        self.assertNotIsInstance(SeasonSession(self.state)._keys, WatchKeys)
        self.assertIsNone(getattr(SeasonSession(self.state)._keys, 'arm', None))
        self.assertIsInstance(SeasonSession(self.state, keys=WatchKeys())._keys, WatchKeys)
        self.assertNotIsInstance(SeasonSession(self.state, keys=route.DEFAULT_KEYS)._keys, WatchKeys)

    def test_the_worker_opens_with_ticks_only_on_an_explicit_watch_flag(self):
        from goal2.game.season_worker import SeasonRequestError, SeasonWorker
        from goal2.game.watch_keys import WatchKeys
        worker = SeasonWorker()
        worker.dispatch(dict(op='season', request=1, action='open', state=self.state))
        self.assertNotIsInstance(worker.session._keys, WatchKeys)
        worker.dispatch(dict(op='season', request=2, action='open', state=self.state, watch=True))
        self.assertIsInstance(worker.session._keys, WatchKeys)
        for bad in (dict(watch=False), dict(watch=1), dict(watch=True, keys={})):
            with self.subTest(bad=bad), self.assertRaises(SeasonRequestError):
                worker.dispatch(dict(op='season', request=3, action='open', state=self.state, **bad))
        self.assertIsInstance(worker.session._keys, WatchKeys)      # a refused open replaced nothing


@requires.need(slow=True)
class Real(unittest.TestCase):
    """The real PyPy route (about 5 minutes in all): `GOAL2_SLOW=1`."""

    @classmethod
    def setUpClass(cls):
        cls.state = second_round()

    def test_a_ticked_fixture_is_played_with_no_managed_side_before_the_managed_match(self):
        from goal2.tests.pypy_engine import call
        ticked = call('goal2.tests.test_native_fixture_watch_t354:probe', self.state, [2])      # with WatchKeys
        self.assertEqual([(s['index'], s['side'], s['first'], s['second']) for s in ticked['stops']],
                         [(2, None, 6, 32), (5, 0, 7, 5)])
        self.assertEqual(ticked['stops'][0]['events'], 1002)         # [derived: T146's probe of #570] no decision in it
        self.assertEqual(ticked['status'], 'complete')

    def test_nothing_ticked_plays_exactly_as_the_default_policy_did(self):
        from goal2.tests.pypy_engine import call
        plain = call('goal2.tests.test_native_fixture_watch_t354:probe', self.state, [])      # with WatchKeys
        default = call('goal2.tests.test_native_fixture_watch_t354:probe', self.state, [], True)
        self.assertEqual([(s['index'], s['side']) for s in plain['stops']], [(5, 0)])
        self.assertEqual(plain, default)


if __name__ == '__main__':
    unittest.main()
