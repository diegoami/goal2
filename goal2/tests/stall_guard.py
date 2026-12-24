"""[designed: T390, #1199] A wait that ends when nothing happens any more, not when a slow machine has taken long."""
import time


class StallGuard:
    """`stalled()` once a round of the waiting loop: True when `limit` seconds went by with `progress()` unchanged.

    A round counts for at most `ROUND` seconds, so a computer that slept or stood still between two rounds
    (run 51417335183) has not used up the wait."""
    ROUND = 1.0

    def __init__(self, limit, progress=lambda: None, clock=time.monotonic):
        self.limit, self.progress, self.clock = limit, progress, clock
        self.quiet, self.seen, self.last = 0.0, progress(), clock()

    def stalled(self):
        now, seen = self.clock(), self.progress()
        self.quiet = 0.0 if seen != self.seen else self.quiet + min(now - self.last, self.ROUND)
        self.seen, self.last = seen, now
        return self.quiet >= self.limit


def driver_progress(driver):
    """What moves while a native match is played: the engine's replies and the samples painted."""
    return None if driver is None else (driver.status, driver._request, driver._presented, driver._painted)
