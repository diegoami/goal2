"""S11a: the new opponent of a cancelled friendly, on the original's page: *PLEASE SELECT YOUR OPPONENTS*.

[designed: owner, 2026-12-26, #1241; T424; confirmed: opengoal2 98663526, `country_list_screen` 1771:26B9 with `purpose` 4] The same list and card as team info, so a
country can be looked at before it is asked; Enter picks it, Esc leaves the friendly cancelled. Which country can play is the engine's to say (T357).
"""
from goal2.ui.native_team_info import NativeTeamInfoScreen

OWN = "Your own country cannot be its own opponent."


class OpponentScreen(NativeTeamInfoScreen):
    GRID = True
    title = "opponent"
    sheet = "opponents"
    escape_text = "fixture list"

    def __init__(self, window, owner, picked):
        """`picked(number)` is called once the screen has left."""
        super().__init__(window, owner)
        self.picked = picked
        self.set_enter("Pick", self.pick)

    def _entry_countries(self):
        return self.snapshot.managed_country, None

    def pick(self):
        number, _ = self.chosen()
        if number == self.snapshot.managed_country:
            return self.say(OWN)
        self.window_.pop()
        return self.picked(number)
