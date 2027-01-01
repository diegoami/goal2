"""[designed: Goal2 Lab #3] Replay insulated browser/headless decisions."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from goal2.game.match_contract import COMMAND, SideDispatcher, tactic_state, visible_score
from goal2.tests import requires


def command(view, action_id, action="hold", value=None):
    return dict(schema=COMMAND, identity=dict(view["identity"]), action_id=action_id, action=action, value=value)


class Dispatcher(unittest.TestCase):
    def test_identity_validation_and_immutability(self):
        side = SideDispatcher()
        fixture = [9, 1, 8, 20]
        view = side.publish(fixture=fixture, slot=1, team=20, phase="pause", decision=2,
                            rules={}, observation={"score": [1, 0]}, actions={"hold": {}})
        wire = view.to_wire()
        fixture[1] = 100
        wire["observation"]["score"][1] = 50
        self.assertEqual(view.to_wire()["observation"]["score"], [1, 0])
        self.assertEqual(view.to_wire()["identity"]["fixture"], [9, 1, 8, 20])
        action = command(view.to_wire(), "first")
        apply = Mock(return_value=("pending", None))
        for field, value, reason in (("slot", 0, "wrong_side"), ("phase", "pre_match", "decision_changed"),
                                     ("revision", 0, "decision_changed"), ("decision", True, "decision_changed"),
                                     ("revision", float("nan"), "invalid_command")):
            with self.subTest(field=field, value=value):
                result = side.submit(dict(action, identity=dict(action["identity"], **{field: value})), apply)
                self.assertEqual(result["reason"], reason)
                self.assertIs(side.current, view)
        apply.assert_not_called()
        self.assertEqual(side.submit(action, apply)["status"], "pending")
        self.assertEqual(side.submit(action, apply)["reason"], "duplicate")
        self.assertEqual(side.submit(dict(action, action_id="different"), apply)["status"], "expired")
        self.assertEqual(apply.call_count, 1)
        side.invalidate(expire_pending=True)
        self.assertEqual(side.receipt("first")["status"], "expired")

    def test_defaults_and_explicit_false(self):
        self.assertEqual(tactic_state([True, True, False, False, True], [None, False, True, None])["effective"],
                         [True, False, True, False])

    def test_shootout_score_is_separate_from_the_played_score(self):
        phases = [{"kind": "shootout", "data": {"score_120": [1, 1]}},
                  {"kind": "shootout_kick", "data": {"shootout_score": [5, 4], "unpublished": 123}}]
        self.assertEqual(visible_score([6, 5], phases), {"score": [1, 1], "shootout_score": [5, 4]})
        self.assertEqual(visible_score([2, 1], []), {"score": [2, 1]})


class BrowserContract(unittest.TestCase):
    @requires.need(files=("GOAL.DAT",))
    def test_managed_pre_match_edit_and_resume(self):
        from goal2.tests.pypy_engine import call

        call(__name__ + ":browser_case")

    def exercise(self):
        from goal2.tests.test_webapp_t395 import new_career
        from goal2.webapp.host import Host

        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            shutil.copyfile(requires.CACHE / "GOAL.DAT", folder / "GOAL.DAT")
            shutil.copyfile(new_career(folder), folder / "save.g2game")
            host = Host(folder)
            self.addCleanup(host.leave)

            def ask(name, **args):
                reply = json.loads(host.request(name, json.dumps(args)))
                self.assertNotIn("error", reply, reply)
                return reply

            ask("load")
            ask("open")
            ask("round")
            view = ask("match_view")["view"]
            self.assertEqual(view["identity"]["team"], 20)
            self.assertEqual(view["identity"]["phase"], "pre_match")
            own = view["observation"]["own"]
            self.assertEqual(set(view["observation"]["opponent"]), {"team", "eleven"})
            chosen = [1, not own["tactics"][0]]
            change = command(view, "team-first", "set_team_tactic", chosen)
            wrong = dict(change, identity=dict(change["identity"], slot=0, team=8))
            self.assertEqual(ask("match_command", command=wrong)["receipt"]["reason"], "wrong_side")
            self.assertEqual(ask("match_view")["view"], view)
            result = ask("match_command", command=change)["receipt"]
            self.assertEqual((result["status"], result["effective"]), ("applied", {"value": chosen[-1]}))
            self.assertEqual(ask("match_command", command=change)["receipt"]["reason"], "duplicate")
            fresh = ask("match_view")["view"]
            self.assertNotEqual(view["identity"]["revision"], fresh["identity"]["revision"])
            self.assertEqual(ask("match_command", command=dict(change, action_id="stale"))["receipt"]["status"], "expired")
            word = next(p["player"] for p in fresh["observation"]["own"]["players"] if p["available"] and p["tactics"]["overrides"][0] is None)
            set_own = command(fresh, "own", "set_player_tactic", [word, 1, not chosen[-1]])
            receipt = ask("match_command", command=set_own)["receipt"]
            self.assertEqual(receipt["status"], "applied")
            self.assertEqual(receipt["effective"]["tactics"]["defaults"][0], chosen[-1])
            self.assertEqual(receipt["effective"]["tactics"]["effective"][0], not chosen[-1])
            fresh = ask("match_view")["view"]
            marker, targets = next(iter(fresh["actions"]["set_marking"]["targets"].items()))
            bad_mark = command(fresh, "retired-target", "set_marking", [int(marker), 65535])
            self.assertEqual(ask("match_command", command=bad_mark)["receipt"]["status"], "refused")
            self.assertEqual(ask("match_view")["view"], fresh)
            applied_mark = command(fresh, "mark", "set_marking", [int(marker), targets[-1]])
            self.assertEqual(ask("match_command", command=applied_mark)["receipt"]["status"], "applied")
            before_kickoff = ask("match_view")["view"]
            menu = ask("menu")["screens"][0]
            ask("kick_off", captain=menu["captain"]["current"])
            self.assertEqual(ask("match_command", command=command(before_kickoff, "after-kickoff"))["receipt"]["status"], "expired")
            ask("play", count=4)
            pause = ask("play", count=24, key="bench")
            for _ in range(25):
                if pause.get("stop"):
                    break
                pause = ask("play", count=24)
            self.assertEqual(pause["stop"]["context"], "pause")
            held = ask("match_view")["view"]
            self.assertEqual(held["identity"]["phase"], "pause")
            self.assertIn("request_substitution", held["actions"])
            pending = ask("match_command", command=command(held, "request", "request_substitution", True))["receipt"]
            self.assertEqual(pending["status"], "pending")
            held = ask("match_view")["view"]
            self.assertEqual(ask("match_command", command=command(held, "resume"))["receipt"]["status"], "applied")
            self.assertEqual(ask("match_command", command=command(held, "reuse"))["receipt"]["status"], "expired")
            ask("leave")
            self.assertEqual(ask("match_command", command=command(held, "new-session"))["receipt"]["status"], "expired")


def browser_case():
    case = BrowserContract()
    try:
        case.exercise()
    finally:
        case.doCleanups()


if __name__ == "__main__":
    unittest.main()
