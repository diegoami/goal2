"""[designed: T170bv] The native Desk previews the next original Play call."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from goal2.core import views
from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.assets import REFERENCE
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season import SeasonSession, canonical_hash
from goal2.game.season_publication import PublishedCall, SeasonCampaign
from goal2.tests import requires
from goal2.tests.pypy_engine import call
from goal2.tests.season_oracle import component_of
from goal2.tests.test_native_desk_t170ba import fixture_owner, reference_raw
from goal2.tests.test_season_oracle_t170d import ARTIFACTS, CASES, GOAL_DAT, checkpoint
from goal2.ui import saves


def advance_fixture_prefix(state):
    """Run the sealed dispatcher in a test child until it holds a match or returns."""
    import sys

    assert sys.implementation.name == 'pypy'
    session = SeasonSession(state)
    observation = session.advance()
    match = session.pending_match
    ids = [fixture['fixture'] for fixture in observation.played_fixtures
           if fixture['kind'] and fixture['score'][0] < 0xFE]
    return observation.status, ids, match.opts['index'] if match is not None else None, session.state


@requires.need(files=(REFERENCE['asset'], 'GOAL.DAT'))
class Preview(unittest.TestCase):
    def test_world_rows_end_at_the_same_managed_slot_as_actual_native_play(self):
        for variant, expected in (('managed', [1]), ('automatic first', [2, 3, 4, 5]), ('cancelled', [1])):
            with self.subTest(variant=variant):
                image = Image.from_bytes(reference_raw())
                memory = views.Memory(image)
                if variant == 'automatic first':
                    cursor = memory.far(views.GAME) + 0x26
                    image.memory[cursor:cursor + 2] = (2).to_bytes(2, 'little')
                if variant == 'cancelled':
                    image.memory[memory.far(views.FIXTURES) + 2] = 0
                state = image.state(engine_tables.load())
                owner = NativeSaveOwner(SeasonCampaign(state))
                prior = owner.campaign.committed_snapshot()
                with patch('goal2.game.engine_process.EngineProcess.__init__',
                           side_effect=AssertionError('the fixture list must not launch the worker')):
                    listing = owner.fixture_list()
                self.assertEqual(listing['round'], 1)
                self.assertEqual([row['fixture_id'] for row in listing['rows']], expected)
                core_rows = {row['number']: row for row in views.fixture_list(image)['rows']}
                for row in listing['rows']:
                    original = core_rows[row['fixture_id']]
                    self.assertEqual({key: row[key] for key in original}, original)

                status, played, held, state_after = call(__name__ + ':advance_fixture_prefix', state)
                # [designed: T357] the cancelled own friendly is listed (to be rearranged) but is no match: the press only prepares it
                self.assertEqual(played + ([held] if held is not None else []), [] if variant == 'cancelled' else expected)
                self.assertEqual([r['fixture_id'] for r in listing['rows'] if r['watch']],
                                 [held] if held is not None else [])
                if variant == 'cancelled':
                    self.assertEqual(status, 'complete')
                    self.assertEqual(Image.from_state(state_after, engine_tables.load()).fixture_index(), 2)
                    self.assertEqual([r['kind'] for r in listing['rows']], [0])      # [designed: T357] it stays, to be rearranged
                self.assertEqual(owner.campaign.committed_snapshot(), prior)

    def test_management_edit_and_named_reload_keep_the_calendars_round_number(self):
        owner = fixture_owner(reference_raw())
        campaign = owner.campaign
        expected = owner.fixture_list()
        result = call('goal2.tests.test_native_team_tactic_t170bo:native', campaign.state, 5)
        campaign.publish_management(result['state'], action='team-tactic', revision=0,
                                    input_hash=result['input_hash'], output_hash=result['output_hash'])
        self.assertEqual(owner.fixture_list(), expected)
        with TemporaryDirectory() as directory:
            path = saves.write(owner, Path(directory), 'Coming round')
            loaded = saves.load(path, GOAL_DAT, native=True)
            self.assertEqual(loaded.fixture_list(), expected)

    @requires.need(modules=('unicorn',), files=(ARTIFACTS[2]['name'],))
    def test_silent_round_and_crossing_match_actual_published_calls(self):
        owner = fixture_owner(component_of(checkpoint(CASES[2]), GOAL_DAT))
        stage = owner.desk_view().stage
        for number, expected_status in ((1, 'complete'), (2, 'complete')):
            with self.subTest(number=number):
                campaign = owner.campaign
                state, ledger = campaign.committed_snapshot()
                listing = owner.fixture_list()
                self.assertEqual(listing['round'], number)
                self.assertTrue(listing['rows'])
                status, played, held, result = call(__name__ + ':advance_fixture_prefix', state)
                self.assertEqual(status, expected_status)
                self.assertIsNone(held)
                self.assertEqual([row['fixture_id'] for row in listing['rows']], played)
                self.assertFalse(any(row['watch'] for row in listing['rows']))
                record = PublishedCall(1, status, canonical_hash(state), canonical_hash(result))
                owner.campaign = SeasonCampaign.from_committed(result, (*ledger, record))
        # [confirmed: goal2-archaeology T144, c6421600] the second call crosses into the next stage,
        # so the Desk lists that stage's next fixtures rather than an end-of-season note.
        self.assertEqual((stage, owner.desk_view().stage), (4, 5))
        crossed = owner.fixture_list()
        self.assertEqual(crossed['round'], 3)  # [designed: T170bv] counts published calls
        self.assertTrue(crossed['rows'])

