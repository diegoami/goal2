"""[designed: T170f/#566] The 1994/stage-5 season on the sealed route, press by press, against the original's Core.

The claim [confirmed: T170 Done-when 1 and 2, upstream T140]: a career at cursor 1 of stage 5 plays every press of the
Play action, through 6 to 7 and stage 8's last round, on the sealed route (SeasonSession.press() on the vendored
play_action) exactly as the original plays them: every press equal to the original's Play on the seven fields of
goal2/tests/season_oracle.py, the crossing out of stage 8 into the next year included (T330, upstream T144: the press
that plays stage 8's last round goes on through stage_end and run_stage, as the original does), and the same season
repeated from the same start giving the same results and news. [designed: T170fa/#1027] The start is built each run by the original's own keys: the DOS date
10/04/1992 gives start year 1994 (stage 5), cursor 1361 of 2001.

It is the 1992 season's machinery (test_season_1992_t170e) on the other start; the season is a milestone proof, never a
CI gate: it runs only with GOAL2_SLOW=1 and GOAL2_MILESTONE=1 (the same gate, which no workflow sets)."""
import time
import unittest
from functools import lru_cache

from goal2.tests import pypy_engine, requires, season_oracle as so
from goal2.tests import test_season_1992_t170e as stage_two
from goal2.tests.test_season_1994_t170fa import BOOT_DATE, START

# [confirmed: #566 comment 7328713021, the stage-8 tail] stage 8's calendar ends at fixture 2401: the last round's
# press starts there with the count already 2401 and crosses (T330).
LAST = dict(stage=8, count=2401)
LABEL = "1994/stage 5, press {}"
PLAYED = {}


@lru_cache(maxsize=1)
def start():
    return stage_two.build_start(boot_date=BOOT_DATE)


def play():
    """The Core's season first (CPython, Unicorn), then the sealed season twice in PyPy children beside each other,
    the player's repairs handed to the sealed side as the menus the Core was in."""
    blob, _ = start()
    began = time.monotonic()
    core, repairs, menus = stage_two.core_season(blob)
    stage_two.TIMES["core"] = time.monotonic() - began
    component = so.component_of(blob, stage_two.GOAL_DAT)
    rebase = {number: so.component_of(menu, stage_two.GOAL_DAT) for number, menu in menus.items()}
    children = [pypy_engine.start("goal2.tests.season_oracle:sealed_season", component, stage_two.BOUND, rebase, True)
                for _ in range(2)]
    first, second = (child.result() for child in children)
    stage_two.say(f"1994 season: {len(core)} presses; Core {stage_two.TIMES['core']:.0f}s, whole "
                  f"{time.monotonic() - began:.0f}s; repairs {len(repairs)}")
    return stage_two.Played(core, first["rounds"], repairs, first, second)


def played():
    if "outcome" not in PLAYED:
        try:
            PLAYED["outcome"] = (True, play())
        except BaseException as error:           # reported by every test that asks, from the one run
            PLAYED["outcome"] = (False, error)
    ok, value = PLAYED["outcome"]
    if not ok:
        raise value
    return value


class TheCrossing(unittest.TestCase):
    def test_the_crossing_is_stage_8_left_and_not_a_round_inside_it(self):
        self.assertTrue(so.crossed(LAST, dict(LAST, stage=2)))
        self.assertFalse(so.crossed(LAST, LAST))
        self.assertFalse(so.crossed(dict(LAST, stage=7), LAST))


@stage_two.season_gate
@requires.need(**stage_two.NEEDS, slow=True)
class Season(unittest.TestCase):
    def test_every_press_of_the_season_equals_the_original(self):
        run = played()
        core, sealed = run.core, run.sealed
        self.assertEqual(len(core), len(sealed))
        self.assertLess(len(core), stage_two.BOUND, "the season did not reach its crossing within the bound")
        self.assertEqual([r.kind for r in core], [r.kind for r in sealed])
        self.assertLessEqual({r.kind for r in core[:-1]}, {"complete", "finals_news", "retirements"})
        self.assertIn("complete", {r.kind for r in core[:-1]})
        self.assertEqual(core[-1].kind, "complete")
        found = stage_two.mismatches(core, sealed)
        self.assertEqual(found, [], "\n".join(f"{error}" for _, error in found))
        for number, (c, s) in enumerate(zip(core, sealed), 1):
            label = LABEL.format(number)
            self.assertEqual((c.before, c.after), (s.before, s.after), label)
            self.assertEqual(c.start, s.start, label)
            changed = [n for n in so.FIELDS if c.start[n] != c.fields[n]]
            self.assertTrue(changed, label)
            self.assertIn("game", changed, label)
            if c.kind == "complete" and so.crossed(c.before, c.after):
                # [measured: t330-season-1994 at 56ca3d71, press 26, both sides] stage 8's crossing starts the next
                # season's calendar: the cursor goes back to 1 (2399 -> 1), where stage 4's crossing (T170e) moves on
                self.assertEqual((c.after["stage"], c.after["cursor"]), (2, 1), label)
                self.assertIn("fixtures", changed, label)
            elif c.kind == "complete":
                self.assertLess(c.before["cursor"], c.after["cursor"], label)
                self.assertIn("fixtures", changed, label)
            else:
                self.assertEqual(c.before["cursor"], c.after["cursor"], label)
        self.assertEqual(core[0].before, START)
        self.assertEqual({k: core[-1].before[k] for k in LAST}, LAST)
        stage_two.say(f"every one of {len(core)} presses equal on {len(so.FIELDS)} fields; kinds "
                      f"{sorted({r.kind for r in core})}; managed matches {sum(r.facts['matches'] for r in sealed)}; "
                      f"stages {sorted({r.after['stage'] for r in core})}")

    def test_the_presses_are_one_chain_and_a_repair_is_the_only_thing_between_two(self):
        run = played()
        repaired = {n for n, _, _ in run.repairs}
        for number in range(2, len(run.core) + 1):
            before, after = run.core[number - 2], run.core[number - 1]
            between = [n for n in so.FIELDS if before.fields[n] != after.start[n]]
            if number in repaired:
                self.assertLessEqual(set(between), {"players", "game", "A91F", "countries"}, between)
            else:
                self.assertEqual(between, [], LABEL.format(number))

    def test_the_press_crossing_6_to_7_is_identified_equal_and_ages_players(self):
        run = played()
        core, sealed = run.core, run.sealed
        crossing = stage_two.round_changing_stage(core, 6, 7)
        self.assertEqual(crossing, stage_two.round_changing_stage(sealed, 6, 7))
        self.assertEqual(len(crossing), 1, "exactly one press takes the career from stage 6 to stage 7")
        number = crossing[0]
        c, s = core[number - 1], sealed[number - 1]
        so.check(LABEL.format(number) + " (6 to 7)", c.fields, s.fields)
        self.assertGreaterEqual(stage_two.aged(c.start["players"], c.fields["players"]), 100)
        self.assertEqual(stage_two.aged(c.start["players"], c.fields["players"]),
                         stage_two.aged(s.start["players"], s.fields["players"]))

    def test_the_crossing_equals_the_original(self):
        """[confirmed: goal2-archaeology T144, c6421600] stage 8's last round goes on into the next year's first
        stage on both sides, and the two are equal on all seven fields there."""
        run = played()
        core, sealed = run.core, run.sealed
        for side in (core[-1], sealed[-1]):
            self.assertEqual({k: side.before[k] for k in LAST}, LAST, side.before)
            self.assertLess(side.before["cursor"], LAST["count"], side.before)
            self.assertLess(side.after["stage"], 5, side.after)
            self.assertEqual(side.kind, "complete")
            year = lambda fields: int.from_bytes(fields["game"][0x38:0x3A], "little")     # views.py desk: +0x38
            self.assertEqual(year(side.fields), year(side.start) + 1)
        so.check(LABEL.format(len(core)) + " (crossing)", core[-1].fields, sealed[-1].fields)
        self.assertEqual([n for n, r in enumerate(core, 1) if so.crossed(r.before, r.after)], [len(core)])

    def test_the_season_repeated_from_the_same_start_gives_the_same_results_and_news(self):
        run = played()
        first, second = run.first, run.second
        self.assertEqual(second["rounds"], first["rounds"])
        self.assertEqual(second["news"], first["news"])
        self.assertEqual(second["played"], first["played"])
        self.assertGreater(sum(len(pages) for pages in first["news"]), 0)


if __name__ == "__main__":
    unittest.main()
