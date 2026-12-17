"""[designed: T355, #570] The route's key policy for the watch question, from the player's ticks on the fixture list.

[confirmed: goal2-archaeology T146, F030 section 3, E044] Before a fixture of two other countries is played, the route's Play call asks
`Do you want to watch this match ?` (214B:157C<0791:E86E) for a fixture the player ticked (first byte 0xFE), and for a few kinds even
unticked. Answered Y it hands the host a Match with no managed side (`match.side is None`, no decision), answered N it simulates the
fixture. The default policy (`route.DEFAULT_KEYS`) always says N. This policy says Y once to each fixture that was ticked **when the
press began**: the answer N itself marks a fixture 0xFE (E80D), so the live byte cannot tell a tick from a declined question.
A fixture asked again after a Y, or one the player did not tick, is answered N as before, so an unticked career plays as it did.
"""
from goal2.engine.original_match import route
from goal2.engine.original_match.image import GAME_PTR, Image

WATCH_ASK = route.MENU_SITE + '<0791:E86E'
KEY_Y = 0x59                        # [confirmed: E044's answer variants Y, y, Enter, Esc] the capital, as KEY_N is


class WatchKeys(route.Keys):
    def __init__(self, policy=None):
        super().__init__({**route.DEFAULT_KEYS, **(policy or {})})
        self.policy[WATCH_ASK] = self._ask
        self.ticked = frozenset()
        self.answered = set()

    def arm(self, state, tables):
        """The fixtures the player ticked, from the state a press starts at: computer fixtures of the coming call's list whose
        mark is 0xFE (`views.native_round_fixtures`, the list the fixture screen shows)."""
        from goal2.core.views import native_round_fixtures
        self.answered = set()
        self.ticked = frozenset()
        image = Image.from_state(state, tables)
        countries = image.managed_countries()
        if len(countries) != 1:
            return      # no one manager's list to tick (a state at no manager boundary): the route's own N, as before T355
        try:
            rows = native_round_fixtures(image, countries[0])
        except ValueError:
            return      # no valid fixture range (a boundary outside a calendar): nothing is ticked
        self.ticked = frozenset(row['fixture_id'] for row in rows if row['watch'] and not row['own'])

    def _ask(self, a_route, site):
        number = a_route.m.word_at(a_route.m.far(GAME_PTR) + 0x26)          # [confirmed: T146] the fixture asked
        if number in self.ticked and number not in self.answered:
            self.answered.add(number)
            return KEY_Y
        return route.KEY_N
