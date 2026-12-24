"""[designed: T390, #1199] The guard of the match waits: a slow machine and a sleeping one pass, a hang does not."""
import unittest

from goal2.tests.stall_guard import StallGuard


class Guard(unittest.TestCase):
    def setUp(self):
        self.now, self.done = 0.0, 0
        self.guard = StallGuard(120, lambda: self.done, clock=lambda: self.now)

    def rounds(self, count, seconds, progress_every=0):
        """`count` rounds of `seconds`; the first round that stalls, or None."""
        for number in range(1, count + 1):
            self.now += seconds
            if progress_every and number % progress_every == 0:
                self.done += 1
            if self.guard.stalled():
                return number
        return None

    def test_a_match_that_moves_on_may_take_any_time(self):
        self.assertIsNone(self.rounds(40_000, .5, progress_every=100))   # 5.5 hours, a sample every 50 s

    def test_a_hang_ends_the_wait_after_the_limit(self):
        self.assertIsNone(self.rounds(1000, .1, progress_every=10))
        self.assertAlmostEqual(self.rounds(10_000, .1), 1200, delta=1)

    def test_a_computer_that_slept_has_not_used_up_the_wait(self):
        self.assertIsNone(self.rounds(100, .1))
        self.assertIsNone(self.rounds(1, 3600))
        self.assertIsNone(self.rounds(100, .1))
        self.assertIsNotNone(self.rounds(2000, .1), 'and a hang after it is still found')


if __name__ == '__main__':
    unittest.main()
