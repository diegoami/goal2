"""T391: a computer that sleeps or is busy does not end a match (#565).

[confirmed: goal2-archaeology T149, eab86b08] The vendored engine's time limit counts work. The machine's clocks are
the test's; two ports that call each other for ever stand for a runaway stretch."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.engine.original_match.machine import MEM_SIZE
from goal2.engine.original_match.port import engine
from goal2.engine.original_match.port.mem import PortError
from goal2.tests import pypy_engine

HERE, THERE, END = 0x10, 0x20, 0x30


def dispatches(usual, stop, fourth=None):
    """How many dispatches the engine makes, `stop` at most; each, and the fourth, is (seconds passed, seconds worked)."""
    now = {"wall": 0.0, "cpu": 0.0}
    clock = SimpleNamespace(monotonic=lambda: now["wall"], process_time=lambda: now["cpu"])
    machine, made = engine.PortMachine(bytes(MEM_SIZE), 0x1000), 0

    def runner(m):
        nonlocal made
        wall, cpu = fourth if fourth and made == 3 else usual
        now["wall"] += wall
        now["cpu"] += cpu
        made += 1
        m.set_reg("ip", END if made == stop else THERE if made % 2 else HERE)

    machine._ports = {0x20000 + HERE: runner, 0x20000 + THERE: runner}
    machine.set_reg("cs", 0x2000)
    machine.set_reg("ip", HERE)
    with patch.object(engine, "time", clock):
        machine.run(0x20000 + END, 60, fresh=True)
    return made


class EngineTimeLimit(unittest.TestCase):
    def play(self, *args, **kwargs):
        return pypy_engine.call(__name__ + ":dispatches", *args, **kwargs)

    def test_a_night_asleep_does_not_end_the_match(self):
        self.assertEqual(self.play((0.01, 0.01), 100, fourth=(36000.0, 0.0)), 100)

    def test_a_busy_computer_does_not_end_the_match(self):
        self.assertEqual(self.play((0.8, 0.1), 200), 200)

    def test_a_runaway_stretch_still_ends(self):
        with self.assertRaisesRegex(PortError, "time limit exceeded"):
            self.play((0.5, 0.5), 100000)


if __name__ == "__main__":
    unittest.main()
