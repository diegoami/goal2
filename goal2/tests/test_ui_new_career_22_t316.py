"""[designed: owner, 2026-12-04] A new career starts with a 22-place squad: the same twenty and two empty extra places.

The claim it protects: **a career S04 starts has `squad_capacity` 22 with both extra places empty**, whatever the country and the
start year, and the player can still size it back to 20 (S08's *Size* control, T233). [designed: owner, #777; T231] Twenty-two is
the optional capacity the squad screen already offers (docs/extended-squads.md); only where a new career begins is new. A career
that is loaded keeps the capacity it was saved with: this changes no save. The careers read GOAL.DAT and the E010 half-time template
from the git-ignored `.cache/` and skip without them (goal2/tests/requires.py).
"""
import unittest

from goal2.tests.test_ui_start_t163 import App, CAREER

from goal2.game import extended_squad  # noqa: E402
from goal2.ui.s04_country import new_career  # noqa: E402


@CAREER
class NewCareerStartsAtTwentyTwo(App):
    def career(self, country=2, year=2028):
        self.data()
        return new_career(self.target, country, year, "K Ees")

    def test_a_new_career_has_twenty_two_places_and_the_two_extra_are_empty(self):
        for country, year in ((2, 2028), (20, 1992)):
            with self.subTest(country=country, year=year):
                state = self.career(country, year).state
                self.assertEqual(state.squad_capacity, 22)
                slots = extended_squad.squad_slots(state)
                self.assertEqual(len(slots), 22)
                self.assertEqual(list(slots[20:]), [None, None], "the two extra places are empty")
                self.assertEqual(list(slots[:20]), list(state.managed_squad), "the first twenty are the country's squad")

    def test_the_career_sizes_back_to_twenty_and_up_again(self):
        model = self.career()
        self.assertEqual(model.state.squad_capacity, 22, "it begins at twenty-two")
        model.resize_squad(20)
        self.assertEqual(model.state.squad_capacity, 20)
        model.resize_squad(22)
        self.assertEqual(list(extended_squad.squad_slots(model.state)[20:]), [None, None])

    def test_the_manager_name_and_the_campaign_are_the_new_campaigns(self):
        model = self.career()
        reference = self.reference(2, 2028, "K Ees")
        self.assertEqual(model.state.manager_name, reference.state.manager_name)
        self.assertEqual(model.state.campaign.fixtures, reference.state.campaign.fixtures)
        self.assertEqual(model.state.managed_squad, reference.state.managed_squad)


if __name__ == "__main__":
    unittest.main()
