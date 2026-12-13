"""[designed: owner, 2026-12-13, #1103; T334] A native career's 22-place squad: the overlay, the campaign, the save, S08.

The claims this protects [designed: owner, 2026-12-04, T316; 2026-12-13]:
- a new native career starts at 22 with both extra places empty, and the size control gives the twenty back;
- the capacity rides in the `.g2game` document and comes back, and an ordinary twenty-place save keeps its encoding
  (no `squad` member, the version it had);
- a filled place needs the state to be checked against (slice 2, T335, fills them and plays them);
- a resize changes nothing the engine reads: the state, the ledger and the revision stay, and the career is unsaved.
"""
import json
import unittest

from goal2.desktop.native_save_owner import NativeSaveOwner
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, native_extended, native_season_save
from goal2.game.season_publication import SeasonCampaign
from goal2.tests.test_prematch_preview_t170s import reference_raw


def state():
    return Image.from_bytes(reference_raw()).state(engine_tables.load())


class Overlay(unittest.TestCase):
    def test_twenty_and_twenty_two_only_and_the_extra_places_are_empty(self):
        self.assertEqual(native_extended.validate(20, ()), (20, ()))
        self.assertEqual(native_extended.validate(22, [None, None]), (22, (None, None)))
        for capacity, slots in ((24, [None] * 4), (21, [None]), (22, [None]), (20, [None]), ('22', [None, None])):
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                native_extended.validate(capacity, slots)

    def test_a_filled_place_is_checked_against_the_career_state(self):
        # [designed: T335] the filled places are the match's (goal2/tests/test_native_extended_match_t335.py); without the
        # state to check them against, a filled place is refused
        with self.assertRaisesRegex(ValueError, 'checked against the career state'):
            native_extended.validate(22, [1234, None])

    def test_the_document_member_is_absent_for_twenty_and_exact_for_twenty_two(self):
        self.assertIsNone(native_extended.to_data(20, ()))
        data = native_extended.to_data(22, (None, None))
        self.assertEqual(data, {'capacity': 22, 'players': [None, None]})
        self.assertEqual(native_extended.from_data(data), (22, (None, None)))
        for bad in ({'capacity': 24, 'players': [None] * 4}, {'capacity': 22}, {'capacity': 22, 'players': [None, None], 'x': 1},
                    {'capacity': 20, 'players': []}, [], None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                native_extended.from_data(bad)


class Campaign(unittest.TestCase):
    def test_an_ordinary_campaign_has_twenty_and_a_new_career_twenty_two(self):
        self.assertEqual(SeasonCampaign(state()).squad_capacity, 20)
        career = SeasonCampaign.new_career(state())
        self.assertEqual((career.squad_capacity, career.extra_squad), (22, (None, None)))

    def test_a_resize_leaves_the_state_the_ledger_and_the_revision_alone_and_marks_the_career_unsaved(self):
        owner = NativeSaveOwner(SeasonCampaign.new_career(state()))
        campaign = owner.campaign
        owner.saved, owner.saved_capacity = campaign.revision, campaign.squad_capacity
        self.assertFalse(owner.unsaved)
        before = (campaign.state, campaign.committed_snapshot()[1], campaign.revision, campaign.canonical_hash)
        campaign.resize_squad(20)
        self.assertEqual((campaign.state, campaign.committed_snapshot()[1], campaign.revision, campaign.canonical_hash), before)
        self.assertEqual((campaign.squad_capacity, campaign.extra_squad), (20, ()))
        self.assertTrue(owner.unsaved)
        campaign.resize_squad(22)
        self.assertFalse(owner.unsaved)          # back to what was saved
        with self.assertRaises(ValueError):
            campaign.resize_squad(24)
        self.assertEqual(campaign.squad_capacity, 22)


class Save(unittest.TestCase):
    def test_twenty_two_places_survive_a_save_and_a_load(self):
        career = SeasonCampaign.new_career(state())
        raw = native_season_save.encode(career)
        document = json.loads(raw)
        self.assertEqual(document['squad'], {'capacity': 22, 'players': [None, None]})
        back = native_season_save.decode(raw)
        self.assertEqual((back.squad_capacity, back.extra_squad, back.state), (22, (None, None), career.state))

    def test_an_ordinary_twenty_place_save_keeps_its_encoding(self):
        campaign = SeasonCampaign(state())
        document = json.loads(native_season_save.encode(campaign))
        self.assertNotIn('squad', document)
        self.assertEqual(document['version'], native_season_save.VERSION)
        self.assertEqual(native_season_save.decode(native_season_save.encode(campaign)).squad_capacity, 20)
        # the same career resized to 22 and back to 20 is byte-identical to the one never resized
        resized = SeasonCampaign.new_career(state())
        resized.resize_squad(20)
        self.assertEqual(native_season_save.encode(resized), native_season_save.encode(campaign))

    def test_a_document_with_a_withdrawn_capacity_or_a_player_outside_the_pool_is_refused(self):
        document = json.loads(native_season_save.encode(SeasonCampaign.new_career(state())))
        for squad in ({'capacity': 24, 'players': [None] * 4}, {'capacity': 22, 'players': [7, None]},
                      {'capacity': 22, 'players': [None]}):
            tampered = dict(document, squad=squad)
            tampered.pop('sha256')
            tampered['sha256'] = native_season_save.canonical_hash(tampered)
            with self.subTest(squad=squad), self.assertRaises(native_season_save.NativeSeasonSaveError):
                native_season_save.decode(json.dumps(tampered).encode())


if __name__ == '__main__':
    unittest.main()
