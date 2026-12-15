"""[designed: owner#777/T231] Larger-squad metadata and supplied-score policy.

Synthetic scores test the new balance rule, not an original ability formula.
The real-career case reuses private original inputs and publishes no bytes.
"""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from goal2.game import extended_squad as extra
from goal2.game.session_save import encode,decode,SessionSaveError,SQUAD_VERSION
from goal2.tests.test_campaign_state import _save_state,CampaignCalendar
from goal2.tests.test_session_save import _state


def career():
    state=_save_state(CampaignCalendar().campaign())
    state.campaign.reserve_ids=list(range(2561,2641))
    return state


class Metadata(unittest.TestCase):
    def test_empty_capacities_and_private_resize(self):
        state=career();before=copy.deepcopy(state)
        for count in (20,22):
            with self.subTest(count=count):
                selected=extra.resized(state,count)
                self.assertEqual(selected.extra_squad,[None]*(count-20))
                self.assertEqual(len(extra.squad_slots(selected)),count)
                self.assertEqual(selected.managed_squad,state.managed_squad)
        self.assertEqual(state,before)
        self.assertRaises(ValueError,extra.resized,state,24)

    def test_selected_members_are_removed_from_visible_pool_and_return_when_shrunk(self):
        state=extra.resized(career(),22);state.extra_squad=[2561,2562]
        self.assertEqual(len(extra.visible_pool(state)),78)
        small=extra.resized(state,20)
        self.assertEqual(small.extra_squad,[])
        self.assertEqual(len(extra.visible_pool(small)),80)
        self.assertTrue({2561,2562}<=set(extra.visible_pool(small)))
        self.assertEqual(state.extra_squad,[2561,2562])

    def test_malformed_metadata_never_mutates_the_source(self):
        state=career();before=copy.deepcopy(state)
        bad=[{'capacity':True,'players':[]},{'capacity':21,'players':[None]},
             {'capacity':22,'players':[None]},{'capacity':22,'players':[0,None]},
             {'capacity':22,'players':[True,None]},{'capacity':22,'players':[3061,None]},
             {'capacity':22,'players':[121,None]},{'capacity':22,'players':[2561,2561]},
             {'capacity':22,'players':[2500,None]},{'capacity':22,'players':[None,None],'unknown':0}]
        for data in bad:
            with self.subTest(data=data):self.assertRaises(ValueError,extra.from_data,state,data)
            self.assertEqual(state,before)
        for count in (True,21,23,24,25,'24'):
            self.assertRaises(ValueError,extra.resized,state,count)


def candidate(word,line,strength,available=True):
    return dict(id=word,line=line,strength=strength,available=available)


class Balance(unittest.TestCase):
    def test_two_choose_two_groups_then_the_strongest_remaining(self):
        rows=[candidate(1,0,256),candidate(2,1,90),candidate(3,1,89),
              candidate(4,2,80),candidate(5,3,70),candidate(6,3,256,False)]
        self.assertEqual(extra.balanced_extras(rows,2),[2,4])
        # [designed: owner, 2026-11-27, #862/T240] four places are withdrawn
        self.assertRaises(ValueError,extra.balanced_extras,rows,4)

    def test_two_choose_two_different_groups_with_stable_pool_order_ties(self):
        rows=[candidate(21,2,100),candidate(22,2,100),candidate(23,1,100),candidate(24,3,100)]
        self.assertEqual(extra.balanced_extras(rows,2),[21,23])
        self.assertEqual(rows[0]['id'],21)

    def test_missing_group_and_insufficient_players_leave_only_real_vacancies(self):
        rows=[candidate(1,1,5),candidate(2,1,4),candidate(3,3,3)]
        self.assertEqual(extra.balanced_extras(rows,2),[1,3])
        self.assertEqual(extra.balanced_extras([candidate(1,0,256)],2),[None,None])
        self.assertEqual(extra.balanced_extras([candidate(1,2,0)],2),[1,None])

    def test_malformed_candidate_scores_types_ids_and_counts_reject(self):
        bad=[[candidate(True,1,100)],[candidate(0,1,100)],[candidate(1,4,100)],
             [candidate(1,1,-1)],[candidate(1,1,257)],[candidate(1,1,True)],
             [candidate(1,1,100,1)],[candidate(1,1,100),candidate(1,2,99)],
             [dict(id=1,line=1,strength=100)]]
        for rows in bad:
            with self.subTest(rows=rows):self.assertRaises(ValueError,extra.balanced_extras,rows,2)
        for count in (True,1,3,4,5):self.assertRaises(ValueError,extra.balanced_extras,[],count)


class Saves(unittest.TestCase):
    def test_old_default_and_identity_formats_stay_unchanged(self):
        state=_state();plain=encode(state,b'template');doc=json.loads(plain)
        self.assertEqual(doc['version'],1);self.assertNotIn('extended_squad',doc['state'])
        state.squad_capacity=20;state.extra_squad=[]
        self.assertEqual(encode(state,b'template'),plain)
        state.manager_name='Zoe';named=json.loads(encode(state,b'template'))
        self.assertEqual(named['version'],4);self.assertNotIn('extended_squad',named['state'])
        loaded,_=decode(plain)
        self.assertEqual((loaded.squad_capacity,loaded.extra_squad),(20,[]))

    def test_empty_and_filled_larger_squads_roundtrip_all_members_and_names(self):
        for count in (22,):
            for filled in (False,True):
                with self.subTest(count=count,filled=filled):
                    state=extra.resized(career(),count);state.manager_name='Zoe'
                    if filled:state.extra_squad=list(range(2561,2561+count-20))
                    raw=encode(state,b'template');self.assertEqual(json.loads(raw)['version'],SQUAD_VERSION)
                    loaded,template=decode(raw)
                    self.assertEqual(loaded,state);self.assertEqual(template,b'template')
                    self.assertEqual(encode(loaded,template),raw)

    def test_a_capacity_24_save_loads_at_22_keeping_the_earliest_places(self):
        """[designed: owner, 2026-11-27, #862/T240] 24 places are withdrawn: the career keeps 22, empty
        places go first, then the last filled ones, and those players fall back to the pool."""
        base=json.loads(encode(extra.resized(career(),22),b'template'))
        base['state']['extended_squad']={'capacity':24,'players':[2561,None,2562,2563]}
        state,_=decode(json.dumps(base).encode())
        self.assertEqual((state.squad_capacity,state.extra_squad),(22,[2561,2562]))
        self.assertEqual(extra.validate(state),(2561,2562))
        self.assertEqual(extra.squad_slots(state),(*(state.managed_squad),2561,2562))
        self.assertIn(2563,extra.visible_pool(state))
        self.assertNotIn(2561,extra.visible_pool(state))
        reread=json.loads(encode(state,b'template'))
        self.assertEqual(reread['state']['extended_squad'],{'capacity':22,'players':[2561,2562]})

    def test_a_capacity_24_save_with_empty_places_drops_them_first(self):
        base=json.loads(encode(extra.resized(career(),22),b'template'))
        base['state']['extended_squad']={'capacity':24,'players':[None,2561,None,2562]}
        state,_=decode(json.dumps(base).encode())
        self.assertEqual((state.squad_capacity,state.extra_squad),(22,[2561,2562]))
        base['state']['extended_squad']={'capacity':24,'players':[None,None,None,2561]}
        state,_=decode(json.dumps(base).encode())
        self.assertEqual((state.squad_capacity,state.extra_squad),(22,[2561,None]))

    def test_a_career_whose_last_match_saved_a_24_bench_receipt_still_loads(self):
        """[designed: owner, 2026-11-27, #862/T240] A 22-place squad cannot host a 24-place bench receipt
        (four extras, and a player who came on may be one of the two dropped), so that one receipt is
        dropped rather than refusing the career."""
        base=json.loads(encode(extra.resized(career(),22),b'template'))
        base['version']=6
        base['state']['last_match']={'selected_bench':{'capacity':24,'slots':[None]*4}}
        state,_=decode(json.dumps(base).encode())
        self.assertIsNone(state.last_match)
        self.assertEqual((state.squad_capacity,state.extra_squad),(22,[None,None]))
        self.assertEqual(state.managed_squad,json.loads(encode(extra.resized(career(),22),b'template'))['state']['managed_squad'])

    def test_version_five_rejects_missing_unknown_and_bad_slot_data(self):
        base=json.loads(encode(extra.resized(career(),22),b'template'))
        for edit in ('missing','unknown','bad-slot','wrong-capacity','old-version'):
            doc=copy.deepcopy(base)
            if edit=='missing':del doc['state']['extended_squad']
            elif edit=='unknown':doc['state']['extended_squad']['unexpected']=1
            elif edit=='bad-slot':doc['state']['extended_squad']['players']=[121,None]
            elif edit=='wrong-capacity':doc['state']['extended_squad']['capacity']=20
            else:doc['version']=4
            with self.subTest(edit=edit):self.assertRaises(SessionSaveError,decode,json.dumps(doc).encode())

    def test_real_current_career_roundtrip_preserves_native_arrays_and_extra_words(self):
        from goal2.tests import requires
        requires.require(files=('e010-r0008-halftime.sav','GOAL.DAT'))
        from goal2.desktop.model import DesktopModel
        from goal2.game.campaign_pool import validate
        with tempfile.TemporaryDirectory() as temp:
            model=DesktopModel.open(requires.CACHE/'e010-r0008-halftime.sav',requires.CACHE/'GOAL.DAT',Path(temp)/'game',country=4)
            source=model.state;selected=extra.resized(source,22)
            selected.extra_squad=validate(selected)[:2]
            raw=encode(selected,model.template_bytes);loaded,_=decode(raw)
            self.assertEqual(loaded,selected)
            self.assertEqual(loaded.mem,source.mem)
            self.assertEqual(loaded.countries,source.countries)
            self.assertEqual(len(loaded.managed_squad),20)


class AssistantDomain(unittest.TestCase):
    """[designed: owner, 2026-12-13, docs/extended-squads.md; milestone review #1117, #1121] Twenty-four places are withdrawn:
    the assistant is asked for no additional place or for two, in `recommend` as in `balanced_extras` and the pipe client."""

    def test_recommend_takes_no_or_two_additional_places_and_refuses_the_rest_before_its_native_pass(self):
        from unittest.mock import patch
        from goal2.game import best_twenty
        with patch('goal2.game.best_twenty.engine_tables.load', side_effect=AssertionError('the native pass was entered')):
            for places in (1, 3, 4, 5, True, '2', None):
                with self.subTest(places=places), self.assertRaisesRegex(ValueError,
                                                                         'additional assistant places must be0or2'):
                    best_twenty.recommend({}, extra_places=places)
