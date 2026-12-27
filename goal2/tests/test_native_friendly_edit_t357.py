"""[designed: T357, #571] Cancel or rearrange the manager's own friendly on the original's fixture list.

[confirmed: goal2-archaeology T146] The sealed port runs `1771:7BA2` with a key script; the host recomputes the fixture's record and the two
opponents' lists and refuses any other difference.
"""
import unittest
from unittest.mock import patch

from goal2.tests import requires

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


def presses(cancelled, rearranged):
    """Under PyPy: the next press of the Play action on the cancelled friendly and on the rearranged one."""
    import sys
    assert sys.implementation.name == 'pypy'
    from goal2.game.season import SeasonSession
    out = {}
    for name, state in (('cancelled', cancelled), ('rearranged', rearranged)):
        session = SeasonSession(state)
        observation = session.press()
        match = session.pending_match
        out[name] = dict(status=observation.status,
                         match=None if match is None else (match.opts['first'], match.opts['second'], match.opts['kind'], match.side))
    return out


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

    def test_the_next_press_is_a_preparation_for_the_cancelled_friendly_and_the_rearranged_one_is_played(self):
        # [confirmed: T146, E044 `effects`: 0791:BB2F for a cancelled managed fixture, 0791:F1F6 with the new sides for a rearranged one]
        from goal2.tests.pypy_engine import call
        out = call('goal2.tests.test_native_friendly_edit_t357:presses', self.result['cancelled']['state'],
                   self.result['rearranged']['state'])
        self.assertEqual(out['cancelled']['match'], None)
        self.assertNotEqual(out['cancelled']['status'], 'match')
        self.assertEqual(out['rearranged']['status'], 'match')
        self.assertEqual(out['rearranged']['match'][2:], (1, 1))      # kind 1, the managed side 1 as T146 records
        self.assertEqual(sorted(out['rearranged']['match'][:2]), [7, OPPONENT])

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

    def test_the_host_check_refuses_an_edit_that_touches_any_career_table(self):
        # [T386, #1192] a player's record changed beside the fixture's was accepted
        from goal2.game.native_friendly_edit import career_blocks
        tables = engine_tables.load()
        for reply, fields, check in (
                (self.result['cancelled']['state'], dict(kind=0, refused=False), friendly_edit_check(self.state, 1)),
                (self.result['rearranged']['state'], dict(kind=1, refused=False),
                 friendly_edit_check(self.result['cancelled']['state'], 1, OPPONENT))):
            blocks = career_blocks(Image.from_state(reply, tables))
            self.assertEqual(len(blocks), 11 + 13)   # [T390, #1197] the tournament's group tables, and the thirteen pointers
            for name, start, size in blocks:
                for at in (start, start + size - 1):
                    with self.subTest(table=name, at=at - start, kind=fields['kind']):
                        image = Image.from_state(reply, tables)
                        image.memory[at] ^= 1
                        with self.assertRaisesRegex(ValueError, 'the friendly edit changed the ' + name):
                            check(image.state(tables), fields)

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


class FakeJob:
    def __init__(self, reply):
        self.operation, self.reply, self.polls, self.cancelled = 'friendly_edit', reply, 0, False

    def poll(self):
        self.polls += 1
        return None if self.polls < 3 else ('friendly_edit', self.reply)

    def cancel(self):
        self.cancelled = True


class FakeModel:
    """The three calls S11 uses on a native career for the manager's own friendly."""

    def __init__(self, refuse=False):
        self.kind, self.opponent, self.jobs, self.refuse = 1, 27, [], refuse

    def fixture_list(self, country=None):
        rows = [dict(fixture_id=1, own=True, watch=True, kind=self.kind, kind_name='friendly' if self.kind else 'cancelled',
                     first_name='Holland', second_name={27: 'Wales', 12: 'Belgium'}[self.opponent])]
        return dict(round=1, country=None, rows=rows)

    def start_friendly_edit(self, number, opponent=None):
        job = FakeJob(dict(fixture=number, opponent=opponent))
        self.jobs.append((number, opponent, job))
        return job

    def finish_friendly_edit(self, reply):
        if reply['opponent'] is None:
            self.kind = 0
            return 'cancelled'
        if self.refuse:
            return 'refused'
        self.kind, self.opponent = 1, reply['opponent']
        return 'rearranged'


def picker():
    """A stand-in for S11a over a model without a career: Enter picks Belgium."""
    from goal2.ui.screen import Screen

    class Picker(Screen):
        def __init__(self, window, owner, picked):
            super().__init__(window)
            self.set_enter('Pick', lambda: (self.window_.pop(), picked(12)))
    return patch('goal2.ui.s11_opponent.OpponentScreen', Picker)


def window_harness():
    from goal2.tests.test_native_match_day_t170at import Window
    return Window


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class S11(unittest.TestCase):
    """[designed: T357, #571] Enter on your own friendly cancels it; Enter on the cancelled row picks the opponent."""

    setUp, close_window, until, key = (window_harness().setUp, window_harness().close_window, window_harness().until,
                                       window_harness().key)

    def screen(self, model):
        from goal2.ui.s11_fixtures import FixturesScreen
        self.failures = []
        self.day = None
        return self.window.push(FixturesScreen(self.window, model))

    def test_cancel_then_rearrange_through_the_picker_and_a_refusal_keeps_it_cancelled(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s11_fixtures import FRIENDLY_SAID
        stand_in = picker()
        stand_in.start()
        self.addCleanup(stand_in.stop)
        model = FakeModel()
        screen = self.screen(model)
        self.assertEqual((screen.shown_rows()[0][4:], screen.enter_text.text()), (('friendly', 'your match'), 'Cancel the friendly'))
        self.key(Qt.Key.Key_Return)
        self.assertEqual(model.jobs[0][:2], (1, None))
        self.until(lambda: screen.job is None, check_failures=False)
        self.assertEqual((screen.note.text(), screen.shown_rows()[0][4:]), (FRIENDLY_SAID['cancelled'], ('cancelled', 'cancelled')))
        self.assertEqual(screen.enter_text.text(), 'Rearrange')
        self.key(Qt.Key.Key_Return)                                  # the picker
        self.assertIsNot(self.window.current(), screen)
        self.key(Qt.Key.Key_Escape)                                  # Esc leaves the friendly cancelled and sends nothing
        self.assertIs(self.window.current(), screen)
        self.assertEqual(len(model.jobs), 1)
        self.key(Qt.Key.Key_Return)
        self.key(Qt.Key.Key_Return)                                  # Belgium
        self.assertIs(self.window.current(), screen)
        self.assertEqual(model.jobs[1][:2], (1, 12))
        self.until(lambda: screen.job is None, check_failures=False)
        self.assertEqual(screen.note.text(), FRIENDLY_SAID['rearranged'])
        self.assertEqual(screen.shown_rows()[0][3], 'Belgium')

    def test_a_refused_country_says_so_and_leaves_the_list_as_it_was(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s11_fixtures import FRIENDLY_SAID
        stand_in = picker()
        stand_in.start()
        self.addCleanup(stand_in.stop)
        model = FakeModel(refuse=True)
        screen = self.screen(model)
        self.key(Qt.Key.Key_Return)
        self.until(lambda: screen.job is None, check_failures=False)
        self.key(Qt.Key.Key_Return)
        self.key(Qt.Key.Key_Return)
        self.until(lambda: screen.job is None, check_failures=False)
        self.assertEqual((screen.note.text(), model.kind), (FRIENDLY_SAID['refused'], 0))

    def test_the_native_career_cancels_and_rearranges_through_the_real_worker(self):
        from PySide6.QtCore import Qt
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season_publication import SeasonCampaign
        from goal2.ui.s11_opponent import OWN
        owner = NativeSaveOwner(SeasonCampaign(reference_state()))
        screen = self.screen(owner)
        campaign = owner.campaign
        self.assertEqual(screen.shown_rows()[0][4:], ('friendly', 'your match'))
        self.key(Qt.Key.Key_Return)
        self.until(lambda: screen.job is None, limit=120, check_failures=False)
        self.assertEqual((campaign.revision, [t.lower() for t in screen.shown_rows()[0][4:]]), (1, ['cancelled', 'cancelled']))
        self.key(Qt.Key.Key_Return)
        picked = self.window.current()                               # the original's page [T424; confirmed: 1771:26B9, purpose 4]
        self.assertIn('PLEASE SELECT YOUR OPPONENTS', picked.area.shown_text())
        self.assertEqual((len(picked.order), picked.chosen()[0]), (128, 7))
        self.key(Qt.Key.Key_Return)
        self.assertIs(self.window.current(), picked)                 # the own country is refused here
        self.assertEqual(picked.note.text(), OWN)
        self.key(Qt.Key.Key_Down)
        wanted = picked.chosen()
        self.assertIn(wanted[1], picked.area.shown_text())
        picked.settle()
        self.assertEqual(picked.card['name'], wanted[1])
        self.key(Qt.Key.Key_Return)
        self.until(lambda: screen.job is None, limit=120, check_failures=False)
        self.assertEqual(campaign.revision, 2, screen.note.text())
        self.assertEqual((screen.shown_rows()[0][3], screen.shown_rows()[0][4]), (wanted[1], 'friendly'))
        self.assertEqual([row.action for row in campaign.committed_snapshot()[1]], ['friendly-cancel', 'friendly-rearrange'])

    def test_a_model_without_the_calls_keeps_the_later_answer(self):
        from PySide6.QtCore import Qt
        from goal2.ui.s11_fixtures import LATER_FRIENDLY
        model = FakeModel()
        model.start_friendly_edit = None
        screen = self.screen(model)
        self.key(Qt.Key.Key_Return)
        self.assertEqual(screen.note.text(), LATER_FRIENDLY)


if __name__ == '__main__':
    unittest.main()
