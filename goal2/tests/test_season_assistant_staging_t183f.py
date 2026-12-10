"""[designed: T183f/#775] Detached native assistant proposals and explicit retention."""
from copy import deepcopy
from dataclasses import replace
import unittest
from unittest.mock import patch

from goal2.engine.original_match.image import Image
from goal2.engine.original_match.route import Keys
from goal2.game import engine_tables
from goal2.game.season import SeasonSession, canonical_hash
from goal2.tests import test_season_assistant_t183e as previous
from goal2.tests.test_season_session_t170b import state, step


class Staging(unittest.TestCase):
    def setUp(self):
        self.before = state()
        image = Image.from_state(self.before, engine_tables.load())
        image.memory[image.DS * 16 + 0x7B62] ^= 1
        self.candidate = image.state(engine_tables.load())
        self.keys = Keys({'site': 13})
        self.keys.poll('site')
        self.session = SeasonSession(self.before, keys=self.keys)

    def prepare(self, **kwargs):
        with patch('goal2.game.best_twenty.recommend', return_value=previous.reply(self.candidate)):
            return self.session.prepare_twenty(**kwargs)

    def test_prepare_detaches_then_commit_preserves_route_identity_and_delivery(self):
        fixture, page = {'fixture': 1}, {'text': ['news']}
        with patch('goal2.game.season.route.play_round', side_effect=[
            step('complete', self.before, (fixture,), (page,)),
            step('complete', self.candidate, (fixture,), (page,)),
        ]) as play:
            boundary = self.session.advance()
            prepared = self.prepare()
            proposal = prepared['proposal']
            self.assertEqual(prepared['state'], self.candidate)
            self.assertEqual(proposal.input_hash, canonical_hash(self.before))
            self.assertEqual(proposal.output_hash, canonical_hash(self.candidate))
            self.assertEqual(prepared['observation'].output_hash, proposal.output_hash)
            self.assertEqual(self.session.state, self.before)
            self.assertEqual(self.session.observe().output_hash, boundary.output_hash)
            self.assertRaises(ValueError, self.session.advance)
            self.assertRaises(ValueError, self.session.resume, object())
            self.assertRaises(ValueError, self.session.select_twenty)
            prepared['state']['header'] = 'edited externally'
            prepared['selection']['recruited'].append(99)
            result = self.session.commit_twenty(proposal)
            self.assertEqual(result['selection']['recruited'], [42])
            self.assertEqual(self.session.state, self.candidate)
            self.assertEqual(result['observation'], self.session.observe())
            self.assertEqual(result['observation'].input_hash, boundary.input_hash)
            self.assertEqual(result['observation'].call_number, boundary.call_number)
            self.assertEqual(result['observation'].played_fixtures, ())
            self.assertEqual(result['observation'].news_pages, ())
            self.assertEqual((self.session._fixture_cursor, self.session._news_cursor), (1, 1))
            self.assertEqual(self.keys.waiting, 13)
            next_boundary = self.session.advance()
            self.assertEqual(next_boundary.played_fixtures, (fixture,))
            self.assertEqual(next_boundary.news_pages, (page,))
            self.assertEqual(play.call_args.args[0], self.candidate)
            self.assertIs(play.call_args.args[2], self.keys)

    def test_only_the_current_session_proposal_can_commit_or_abort(self):
        first = self.prepare()['proposal']
        self.session.abort_twenty(first)
        self.assertEqual(self.session.state, self.before)
        fresh = self.prepare()['proposal']
        self.assertGreater(fresh.id, first.id)
        other = SeasonSession(self.before)
        with patch('goal2.game.best_twenty.recommend', return_value=previous.reply(self.candidate)):
            foreign = other.prepare_twenty()['proposal']
        for invalid in (first, foreign, None, fresh.id, replace(fresh, id=True), replace(fresh, id=float(fresh.id)),
                        replace(fresh, input_hash='bad'), replace(fresh, output_hash='bad')):
            with self.subTest(proposal=invalid):
                self.assertRaises(ValueError, self.session.abort_twenty, invalid)
                self.assertRaises(ValueError, self.session.commit_twenty, invalid)
        self.session.commit_twenty(deepcopy(fresh))
        self.assertRaises(ValueError, self.session.commit_twenty, fresh)
        self.assertRaises(ValueError, self.session.abort_twenty, fresh)
        self.assertEqual(self.session.state, self.candidate)
        other.abort_twenty(foreign)

    def test_refusal_error_and_cancellation_leave_no_proposal(self):
        refused = previous.reply({'schema': 'discard refused candidate'}, allowed=False)
        boundary = self.session.observe()
        with patch('goal2.game.best_twenty.recommend', return_value=refused):
            result = self.session.prepare_twenty()
        self.assertIsNone(result['proposal'])
        self.assertIsNone(result['state'])
        self.assertFalse(result['selection']['changed'])
        self.assertEqual(result['selection']['recruited'], [])
        self.assertEqual(result['observation'], boundary)

        def cancel():
            raise InterruptedError('assistant cancelled')

        def reenter(value, *, check_cancel):
            self.assertEqual(self.session.observe(), boundary)
            for operation, args in (
                (self.session.prepare_twenty, ()), (self.session.select_twenty, ()),
                (self.session.advance, ()), (self.session.resume, (object(),)),
                (self.session.commit_twenty, (None,)), (self.session.abort_twenty, (None,)),
            ):
                self.assertRaises(ValueError, operation, *args)
            self.assertIs(check_cancel, cancel)
            return previous.reply(value)

        with patch('goal2.game.best_twenty.recommend', side_effect=reenter):
            self.assertRaises(InterruptedError, self.session.prepare_twenty, check_cancel=cancel)
        for reply, error in ((previous.reply({'schema': 'bad'}), ValueError), (RuntimeError('backend failed'), RuntimeError)):
            kwargs = {'return_value': reply} if isinstance(reply, dict) else {'side_effect': reply}
            with patch('goal2.game.best_twenty.recommend', **kwargs):
                self.assertRaises(error, self.session.prepare_twenty)
            self.assertEqual(self.session.observe(), boundary)
        proposal = self.prepare()['proposal']
        self.session.abort_twenty(proposal)
        self.assertEqual(self.session.state, self.before)

    def test_allowed_unchanged_candidate_can_be_accepted_repeatedly(self):
        unchanged = previous.reply(self.before)
        unchanged.update(changed=False, recruited=[])
        with patch('goal2.game.best_twenty.recommend', return_value=unchanged):
            first = self.session.prepare_twenty()['proposal']
            result = self.session.commit_twenty(first)
            self.assertFalse(result['selection']['changed'])
            self.assertEqual(result['selection']['recruited'], [])
            second = self.session.prepare_twenty()['proposal']
            self.assertGreater(second.id, first.id)
            self.session.commit_twenty(second)
        self.assertEqual(self.session.state, self.before)

    def test_a_pause_boundary_refuses_staging_before_preparation(self):
        """[designed: T330] Before T330 the deferred season end was the boundary refused here; it no longer exists, and
        a press pause (no completed round) is the boundary the assistant still refuses."""
        with patch('goal2.game.season.route.play_action', return_value=step('retirements', self.before)):
            boundary = self.session.press()
        with patch('goal2.game.best_twenty.recommend') as recommend:
            self.assertRaises(ValueError, self.session.prepare_twenty)
            recommend.assert_not_called()
        self.assertEqual(self.session.observe(), boundary)


class NativeStaging(previous.Native):
    staged = True
