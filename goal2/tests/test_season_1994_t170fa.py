"""[designed: T170fa/#1027] A repeatable stage-5 starting menu and one original/native round."""

from functools import lru_cache
import unittest

from goal2.tests import pypy_engine, requires, season_oracle as so
from goal2.tests import test_season_1992_t170e as stage_two


# [confirmed: T170fa] The fixture cursor is absolute. Slot 1361 starts stage 5.
BOOT_DATE = (1992, 10, 4)
START = dict(stage=5, cursor=1361, count=2001, rounds=1)
AFTER_OPENING = dict(START, cursor=1375)


@lru_cache(maxsize=1)
def start():
    return stage_two.build_start(boot_date=BOOT_DATE)


@requires.need(**stage_two.NEEDS)
class StageFiveOpening(unittest.TestCase):
    def test_original_start_is_repeatable_and_at_the_first_stage_five_fixture(self):
        blob, facts = start()
        self.assertEqual(facts, dict(START, kind='manager-menu', year=1994))
        self.assertEqual(stage_two.build_start(boot_date=BOOT_DATE), (blob, facts))
        self.assertFalse(so.at_terminal(facts))

    @requires.need(slow=True)
    def test_opening_round_matches_the_original_on_all_fields_and_boundaries(self):
        blob, _ = start()
        goal_dat = stage_two.GOAL_DAT
        component = so.component_of(blob, goal_dat)
        worker = pypy_engine.start('goal2.tests.season_oracle:sealed_rounds', component, 1)
        core, = so.core_rounds(blob, goal_dat, 1)
        sealed, = worker.result()
        self.assertEqual((core.kind, sealed.kind), ('complete', 'complete'))
        self.assertEqual((core.before, sealed.before), (START, START))
        self.assertEqual((core.after, sealed.after), (AFTER_OPENING, AFTER_OPENING))
        self.assertEqual((core.facts['before_play_round'], core.facts['entry_changed']), ([], []))
        so.check('stage-5 opening input', core.start, sealed.start)
        so.check('stage-5 opening result', core.fields, sealed.fields)
