"""[designed: T357, #571] Cancel or rearrange the manager's own friendly on the original's fixture list.

[confirmed: goal2-archaeology T146] The sealed port runs `1771:7BA2` with a key script; the host recomputes the fixture's record and the two
opponents' lists and refuses any other difference.
"""
import unittest

from goal2.engine.original_match import Image
from goal2.engine.original_match.image import FIXTURE_SIZE, FIXTURES_PTR
from goal2.game import engine_tables
from goal2.game.native_management_wire import friendly_edit_check
from goal2.game.season import canonical_hash
from goal2.tests.test_prematch_preview_t170s import reference_raw

OPPONENT = 12


def reference_state():
    return Image.from_bytes(reference_raw()).state(engine_tables.load())


def probe(state):
    """Under PyPy: a cancel of the reference state's own friendly (fixture 1, 7 against 27), the rearrange to country 12, the rearrange to a country
    whose list begins with a fixture marked 0xFE (the original refuses it), and a second cancel (refused before the keys)."""
    import sys
    assert sys.implementation.name == 'pypy'
    from goal2.game import native_friendly_edit as F
    cancelled = F.edit_friendly(state, 1)
    rearranged = F.edit_friendly(cancelled['state'], 1, OPPONENT)
    tables = engine_tables.load()
    image = Image.from_state(cancelled['state'], tables)
    at = F._list_at(image, 13)                          # [confirmed: T146 / 7ADC] the refusal reads the opponent list's first word's mark
    image.memory[at:at + 2] = (1).to_bytes(2, 'little')
    refused = F.edit_friendly(image.state(tables), 1, 13)
    return dict(cancelled=cancelled, rearranged=rearranged, refused=refused, source_of_refusal=image.state(tables))


class Op(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from goal2.tests.pypy_engine import call
        cls.state = reference_state()
        cls.result = call('goal2.tests.test_native_friendly_edit_t357:probe', cls.state)

    def images(self):
        tables = engine_tables.load()
        return (Image.from_state(self.state, tables), Image.from_state(self.result['cancelled']['state'], tables),
                Image.from_state(self.result['rearranged']['state'], tables))

    def test_a_cancel_sets_the_kind_to_nothing_and_a_rearrange_moves_the_friendly_between_the_two_lists(self):
        from goal2.core.views import Memory
        from goal2.game.native_friendly_edit import country_list
        first, second, third = self.images()
        record = lambda image: Memory(image).fixture(1)
        self.assertEqual((record(first)['kind'], record(first)['a'], record(first)['b']), (1, 7, 27))
        self.assertEqual((record(second)['kind'], record(second)['b']), (0, 27))
        self.assertEqual((record(third)['kind'], record(third)['a'], record(third)['b'], record(third)['mark']), (1, 7, OPPONENT, 0xFE))
        self.assertEqual(self.result['cancelled']['kind'], 0)
        self.assertEqual((self.result['rearranged']['kind'], self.result['rearranged']['refused']), (1, False))
        for country in (27, OPPONENT):
            self.assertEqual(country_list(first, country), country_list(second, country))         # a cancel leaves every list
        self.assertIn(1, country_list(first, 27))
        self.assertNotIn(1, country_list(third, 27))
        self.assertIn(1, country_list(third, OPPONENT))

    def test_the_originals_refusal_leaves_the_friendly_cancelled_and_returns_no_state(self):
        refused = self.result['refused']
        self.assertEqual((refused['refused'], refused['state'], refused['output_hash'], refused['kind']), (True, None, None, 0))

    def test_the_host_check_accepts_the_real_replies(self):
        cancel = friendly_edit_check(self.state, 1)
        cancel(self.result['cancelled']['state'], dict(kind=0, refused=False))
        rearrange = friendly_edit_check(self.result['cancelled']['state'], 1, OPPONENT)
        rearrange(self.result['rearranged']['state'], dict(kind=1, refused=False))
        refusal = friendly_edit_check(self.result['source_of_refusal'], 1, 13)
        refusal(None, dict(kind=0, refused=True))

    def test_the_host_check_refuses_a_state_that_is_not_the_originals_edit(self):
        tables = engine_tables.load()
        cancelled = self.result['cancelled']['state']
        check = friendly_edit_check(self.state, 1)

        def tamper(state, change):
            image = Image.from_state(state, tables)
            change(image)
            return image.state(tables)

        base = Image.from_state(self.state, tables).far(FIXTURES_PTR)
        another = tamper(cancelled, lambda image: image.memory.__setitem__(base + FIXTURE_SIZE * 2 + 3, 9))
        for state, fields in ((cancelled, dict(kind=1, refused=False)), (cancelled, dict(kind=0)), (None, dict(kind=0, refused=False)),
                              (cancelled, dict(kind=0, refused=True)), (another, dict(kind=0, refused=False)),
                              (self.state, dict(kind=0, refused=False)),
                              (tamper(cancelled, lambda image: image.memory.__setitem__(base + 4, 99)), dict(kind=0, refused=False))):
            with self.subTest(fields=fields, same=state is cancelled), self.assertRaises(ValueError):
                check(state, fields)
        rearranged = self.result['rearranged']['state']
        check = friendly_edit_check(cancelled, 1, OPPONENT)
        for other in (13, 1):
            with self.subTest(other=other), self.assertRaises(ValueError):
                friendly_edit_check(cancelled, 1, other)(rearranged, dict(kind=1, refused=False))
        from goal2.game.native_friendly_edit import _list_at
        no_list = tamper(rearranged, lambda image: image.memory.__setitem__(_list_at(image, 27) + 70, 7))
        with self.assertRaises(ValueError):
            check(no_list, dict(kind=1, refused=False))

    def test_a_request_for_another_fixture_a_played_one_or_the_wrong_step_is_refused_before_any_pipe(self):
        for number, opponent in ((2, None), (0, None), (1, OPPONENT)):      # none other, none, an uncancelled friendly
            with self.subTest(number=number, opponent=opponent), self.assertRaises(ValueError):
                friendly_edit_check(self.state, number, opponent)
        with self.assertRaises(ValueError):
            friendly_edit_check(self.result['cancelled']['state'], 1)          # cancelled twice
        with self.assertRaises(ValueError):
            friendly_edit_check(self.result['cancelled']['state'], 1, 7)       # the manager's own country

    def test_the_campaign_installs_one_cancel_then_one_rearrange_and_nothing_else_under_those_actions(self):
        from goal2.game.season_publication import PublishedManagementEdit, SeasonCampaign
        campaign = SeasonCampaign(self.state)
        cancelled = self.result['cancelled']
        record = campaign.publish_management(cancelled['state'], action='friendly-cancel', revision=campaign.revision,
                                             input_hash=cancelled['input_hash'], output_hash=cancelled['output_hash'])
        self.assertEqual(record, PublishedManagementEdit('friendly-cancel', cancelled['input_hash'], cancelled['output_hash']))
        rearranged = self.result['rearranged']
        record = campaign.publish_management(rearranged['state'], action='friendly-rearrange', revision=campaign.revision,
                                             input_hash=rearranged['input_hash'], output_hash=rearranged['output_hash'])
        self.assertEqual(record.action, 'friendly-rearrange')
        with self.assertRaises(ValueError):
            SeasonCampaign(self.state).publish_management(
                rearranged['state'], action='friendly-cancel', revision=0, input_hash=canonical_hash(self.state),
                output_hash=rearranged['output_hash'])


class Pipe(unittest.TestCase):
    """The real PyPy child: the request, the checked reply, the publication and the cancel."""

    def test_the_child_cancels_and_rearranges_publishes_each_once_and_a_cancel_fences_the_reply(self):
        import queue
        from goal2.game.engine_process import EngineProcess
        from goal2.game.season_publication import SeasonCampaign
        replies = queue.Queue()
        worker = EngineProcess(lambda kind, value: replies.put((kind, value)))
        self.addCleanup(worker.close)

        def reply(kind):
            actual, value = replies.get(timeout=120)
            if actual == 'ready' and kind != 'ready':
                actual, value = replies.get(timeout=120)
            self.assertEqual(actual, kind, value)
            return value

        state = reference_state()
        campaign = SeasonCampaign(state)
        worker.edit_friendly(campaign.state, revision=campaign.revision, fixture=1)
        cancelled = reply('friendly_edit')
        self.assertEqual(worker.ready['implementation'], 'PyPy')
        campaign.publish_management(cancelled['state'], action='friendly-cancel', revision=campaign.revision,
                                    input_hash=cancelled['input_hash'], output_hash=cancelled['output_hash'])
        worker.edit_friendly(campaign.state, revision=campaign.revision, fixture=1, opponent=OPPONENT)
        rearranged = reply('friendly_edit')
        self.assertEqual((rearranged['kind'], rearranged['refused']), (1, False))
        campaign.publish_management(rearranged['state'], action='friendly-rearrange', revision=campaign.revision,
                                    input_hash=rearranged['input_hash'], output_hash=rearranged['output_hash'])
        # a refusal before the pipe keeps the child; a cancel fences the reply
        with self.assertRaises(ValueError):
            worker.edit_friendly(campaign.state, revision=campaign.revision, fixture=1, opponent=13)    # not cancelled
        self.assertFalse(worker.busy)
        with worker._lock:
            request = worker.edit_friendly(campaign.state, revision=campaign.revision, fixture=1)
            self.assertFalse(worker.cancel_friendly_edit(request + 1))
            self.assertTrue(worker.cancel_friendly_edit(request))
        self.assertEqual(reply('friendly_edit_cancelled'), {'request': request})
        self.assertEqual(worker.generation, 1)


if __name__ == '__main__':
    unittest.main()
