"""[designed: owner, 2026-12-13, #1103; T337] At half-time a native 22-place squad's selected extras are on the bench.

The claims this protects [designed: owner, 2026-11-18, #777; docs/extended-squads.md]:
- the half-time screen lists the managed side's twenty and then the selected extras (22 rows, the strip and its frame
  with the rows), and the opponent's side its twenty as before;
- an extra is chosen as the incoming substitute for an eleven member and the engine plays him: the next reading has him
  in the eleven, and the round goes on to its end and publishes;
- an extra has no squad slot, so the position and personal-tactic controls are off on his row.
`GOAL2_SLOW=1`; about 150 s.
"""
import unittest

from goal2.tests import requires
from goal2.tests import test_native_round_extras_t336 as _round

from PySide6.QtCore import Qt


class HalfTime(_round.ExtrasRound):
    def fits_at_three_sizes(self):
        """The page's own fit check (fixed_page.problems) with the 22-row strip, at the sizes the scaling job measures;
        T337_SHOT_DIR, when set, also keeps a picture of each."""
        import os
        from goal2.desktop import fixed_page
        found = {}
        for width, height in ((1440, 1080), (1440, 900), (2110, 1213)):
            self.window.resize(width, height)
            self.app.processEvents()
            found[(width, height)] = fixed_page.problems(self.window)
            folder = os.environ.get('T337_SHOT_DIR')
            if folder:
                self.window.grab().save(os.path.join(folder, f'half-time-extras-{width}x{height}.png'))
        return found

    test_a_round_with_two_selected_extras_plays_and_publishes = None   # T336's, not this module's

    @requires.need(slow=True)
    def test_an_extra_is_chosen_at_half_time_and_the_engine_plays_him(self):
        desk, day, pitch, driver, extras, drive_stops = self.open_round_with_extras()
        seen = {}

        def handler(screen):
            if 'edited' in seen:
                return False
            managed = screen.snapshot.managed_country
            if screen.snapshot.sides[screen.side] != managed:
                screen.switch_team()
            seen['rows'] = len(screen.roster.shown_texts())
            seen['players'] = screen.players
            seen['managed_strip'] = screen.roster.count
            screen.select_player(20)
            seen['fit'] = self.fits_at_three_sizes()
            seen['extra_controls'] = (screen.next_position.isEnabled(), screen.club_position.isEnabled(),
                                      screen.own_tactics.isEnabled(), screen.substitute.isEnabled())
            outgoing = screen.players[5]
            screen.select_player(5)
            screen.substitution()
            self.assertEqual(screen.outgoing, outgoing)
            screen.select_player(20)
            screen.substitution()
            seen['edited'] = (outgoing, extras[0])
            return True

        self.until(lambda: 'edited' in seen, step=lambda: drive_stops(handler), limit=600)
        self.assertEqual(seen['managed_strip'], 22)
        self.assertEqual(seen['rows'], 22, 'twenty-two rows, the eleven, the gap and the bench with the extras')
        self.assertEqual(seen['players'][20:], tuple(extras))
        self.assertEqual(seen['fit'], {size: [] for size in seen['fit']}, 'the 22-row strip fits the page')
        self.assertEqual(seen['extra_controls'][:3], (False, False, False), 'no squad slot for an extra')
        outgoing, incoming = seen['edited']
        screen = self.window.current()
        self.until(lambda: getattr(self.window.current(), 'phase', '') == 'ready' and self.window.current() is screen,
                   step=lambda: drive_stops(lambda s: True), limit=120)
        self.assertIn(incoming, screen.snapshot.eleven, 'the engine played the extra')
        self.assertNotIn(outgoing, screen.snapshot.eleven)
        self.until(lambda: day.phase == 'complete', step=drive_stops, limit=600)
        self.key(Qt.Key.Key_Return)
        self.until(lambda: day.phase == 'after_results', step=drive_stops)
        self.acknowledge(desk, day, 0)


if __name__ == '__main__':
    unittest.main()
