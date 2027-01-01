"""[designed: Goal2 Lab #13] Local worker admission and retained opponent readbacks."""

from contextlib import contextmanager
from datetime import date
import hashlib
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
from threading import Thread
import unittest

from goal2.game.engine_python import worker_command
from goal2.game.native_new_game import Clock, new_game
from goal2.game.season_worker import SeasonRequestError, validate_request
from goal2.tests import requires


class LocalDebugWorker(unittest.TestCase):
    def test_stock_worker_refuses_debug_at_the_wire(self):
        for action, fields in (("configure", {"debug_run_id": "local"}), ("debug_view", {}),
                               ("debug_live_submit", {}), ("open_case", {})):
            with self.assertRaises(SeasonRequestError):
                validate_request(dict(op="season", request=1, action=action, **fields))

    def fixture(self):
        goal_dat = Path(os.environ.get("GOAL2_DEBUG_DAT", requires.CACHE / "GOAL.DAT"))
        if not goal_dat.is_file():
            self.skipTest("set GOAL2_DEBUG_DAT or provide .cache/GOAL.DAT")
        self.assertEqual(hashlib.sha256(goal_dat.read_bytes()).hexdigest(),
                         "bc5e5c04434d31f350eb7803afc3810333393e049d50dde559797a5b068c60ca")
        return new_game(goal_dat, Clock(date(1990, 12, 25), (8, 0, 0, 0)), 20, "K Ees")

    @contextmanager
    def worker(self, controllers=(), *options):
        command = worker_command("tools.headless_debug_worker") + [
            "--archaeology", str(requires.archaeology()), "--run-id", "adapter-765",
        ]
        if controllers:
            command.extend(("--controllers", *controllers))
        command.extend(options)
        with subprocess.Popen(command, cwd=requires.ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8") as child:
            packets = Queue()

            def receive():
                for line in child.stdout:
                    packets.put(line)
                packets.put(None)

            reader = Thread(target=receive, daemon=True)
            reader.start()
            number = 0

            def ask(action, ok=True, **fields):
                nonlocal number
                number += 1
                child.stdin.write(json.dumps(dict(op="season", request=number, action=action, **fields)) + "\n")
                child.stdin.flush()
                line = packets.get(timeout=60)
                self.assertIsNotNone(line, "debug child exited before replying")
                reply = json.loads(line)
                self.assertEqual((reply["request"], reply["mode"], reply["ok"]), (number, "debug", ok), reply)
                if not ok:
                    self.assertEqual(reply["status"], "refused", reply)
                return reply

            try:
                yield child, ask
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                reader.join(timeout=10)

    @requires.need(archaeology=True)
    def test_opponent_edit_remains_held_and_survives_kickoff(self):
        state = self.fixture()
        with self.worker() as (child, ask):
            ask("open", state=state)
            self.assertEqual(ask("advance")["observation"]["status"], "match")
            ask("configure", frames=True)
            held = ask("next")
            decision = held["decision"]
            pending = held["events"][-1]["data"]
            self.assertEqual(pending["context"], "pre_match")
            view = ask("debug_view")["debug"]
            self.assertEqual(view["identity"]["fixture"], [9, 1, 8, 20])
            before = ask("preview", decision=decision)["preview"]
            ask("answer", ok=False, decision=decision, answer={})
            edit = dict(view["identity"], action_id="opponent-defence", action="set_team_tactic",
                        tactic="defence_system", value="full_pitch")
            ask("debug_submit", ok=False, command=dict(edit, team=20))
            self.assertEqual(ask("preview", decision=decision)["preview"], before)
            self.assertEqual(ask("debug_view")["debug"], view)
            accepted = ask("debug_submit", command=edit)["debug"]
            self.assertEqual(ask("debug_submit", command=edit)["debug"], accepted)
            self.assertEqual(accepted["applications"], 1)
            self.assertEqual(accepted["after"]["teams"][1], accepted["before"]["teams"][1])
            self.assertEqual(accepted["before"]["teams"][0]["tactics"], 71)
            self.assertEqual(accepted["after"]["teams"][0]["tactics"], 87)
            ask("answer", decision=decision, answer={"captain": pending["eleven"][0]})
            for _ in range(32):
                if ask("next", count=1)["frames"]:
                    break
            else:
                self.fail("no kickoff frame")
            live = ask("debug_observe")["debug"]
            self.assertEqual(live["teams"], accepted["after"]["teams"])
            ask("debug_submit", ok=False, command=dict(edit, action_id="after-kickoff"))
            self.assertEqual(ask("debug_observe")["debug"], live)
            for _ in range(1024):
                packet = ask("next")
                if packet["decision"] is not None:
                    ask("answer", decision=packet["decision"], answer={})
                if packet["exhausted"]:
                    break
            else:
                self.fail("match did not finish within the event batch limit")
            completed = ask("completed_preview")["result"]
            changes = ask("debug_audit")["debug"]
            self.assertTrue(any(change["phase"] == "play" and change["country"] == 8
                                and change["after"] == "half_pitch" for change in changes), changes)
            published = ask("resume")["observation"]
            official, = [row for row in published["played_fixtures"] if row["fixture"] == 9]
            self.assertEqual(official["score"], completed["score"])
            self.assertEqual(child.wait(timeout=10), 0)

    @requires.need(archaeology=True)
    def test_two_scripted_sides_apply_setup_at_the_same_held_stop(self):
        state = self.fixture()
        with self.worker(("script", "script")) as (child, ask):
            ask("open", state=state)
            ask("advance")
            ask("configure", frames=True)
            decision = ask("next")["decision"]
            for slot, team_id, desired in ((0, 8, "full_pitch"), (1, 20, "half_pitch")):
                view = ask("debug_view")["debug"]
                identity = view["identity"]
                self.assertEqual((identity["slot"], identity["team"]), (slot, team_id))
                edit = dict(identity, action_id=f"setup-{slot}", action="configure_team",
                            setup={"defence_system": desired})
                ask("answer", ok=False, decision=decision, answer={})
                ask("debug_submit", ok=False, command=dict(edit, revision=2))
                self.assertEqual(ask("debug_view")["debug"], view)
                receipt = ask("debug_submit", command=edit)["debug"]
                self.assertEqual(receipt["before"]["teams"][1 - slot], receipt["after"]["teams"][1 - slot])
            ask("answer", decision=decision, answer={})
            for _ in range(32):
                if ask("next", count=1)["frames"]:
                    break
            else:
                self.fail("no kickoff frame")
            teams = ask("debug_observe")["debug"]["teams"]
            self.assertEqual([team["tactics"] for team in teams], [87, 225])
            self.assertTrue(all(len(team["posts"]) == 11 for team in teams))
            ask("discard")
            self.assertEqual(child.wait(timeout=10), 0)

    @requires.need(archaeology=True)
    def test_live_worker_owns_both_halftime_inputs_and_publishes_official_result(self):
        state = self.fixture()
        with self.worker(("script", "script"), "--live", "--rules", "owner") as (child, ask):
            ask("open", state=state)
            ask("advance")
            ask("configure")
            decisions = []
            for _ in range(1024):
                packet = ask("next")
                decision = packet["decision"]
                if decision is not None:
                    phase = packet["events"][-1]["data"]["context"]
                    if phase == "pre_match":
                        while (identity := ask("debug_view")["debug"]["identity"]):
                            ask("debug_submit", command=dict(identity, action="hold", action_id=f"setup-{identity['slot']}"))
                        ask("answer", decision=decision, answer={})
                        continue
                    view = ask("debug_live_view")["debug"]
                    while view["identity"]:
                        identity = view["identity"]
                        action = dict(identity, action_id=f"live-{decision}-{identity['slot']}", action="hold")
                        if phase == "half_time":
                            self.assertIn("exchange", view["actions"])
                            self.assertNotIn("tactics", view["opponent"])
                            self.assertNotIn("pool", view["team"])
                            ask("answer", ok=False, decision=decision, answer={})
                            ask("debug_live_submit", ok=False, command=dict(action, team=999))
                            self.assertEqual(ask("debug_live_view")["debug"], view)
                            action.update(action="edit", value={"defence_system": "full_pitch"})
                            decisions.append(identity["slot"])
                        receipt = ask("debug_live_submit", command=action)["debug"]
                        self.assertEqual(ask("debug_live_submit", command=action)["debug"], receipt)
                        if phase == "half_time":
                            self.assertEqual(receipt["after"]["defence_system"], "full_pitch")
                        view = ask("debug_live_view")["debug"]
                    ask("debug_advance", decision=decision, live_decision=view["decision"])
                if packet["exhausted"]:
                    break
            else:
                self.fail("match did not reach the official result")
            completed = ask("debug_result")["debug"]
            self.assertEqual(decisions, [0, 1])
            self.assertEqual(completed["result"]["substitution_budget"], [255, 255])
            self.assertTrue(completed["draws"])
            published = ask("resume")["observation"]
            official, = [row for row in published["played_fixtures"] if row["fixture"] == 9]
            self.assertEqual(official["score"], completed["result"]["score"])
            self.assertEqual(child.wait(timeout=10), 0)

    @requires.need(archaeology=True)
    def test_explicit_opposing_choice_reaches_native_kickoff_and_result(self):
        with self.worker(("script", "native"), "--live", "--opponent-choices") as (child, ask):
            self.assertTrue(ask("open", state=self.fixture())["opponent_choices"])
            ask("advance")
            ask("configure")
            picked = None
            for _ in range(1024):
                packet = ask("next")
                decision = packet["decision"]
                if decision is not None:
                    phase = packet["events"][-1]["data"]["context"]
                    if phase == "pre_match":
                        identity = ask("debug_view")["debug"]["identity"]
                        ask("debug_submit", command=dict(identity, action="hold", action_id="setup"))
                        ask("answer", decision=decision, answer={})
                        continue
                    view = ask("debug_live_view")["debug"]
                    while view["identity"]:
                        identity = view["identity"]
                        command = dict(identity, action_id=f"live-{decision}", action="hold")
                        if phase == "opponent_captain":
                            self.assertEqual((identity["slot"], identity["team"]), (0, 8))
                            choices = view["actions"][phase]
                            picked = next(w for w in choices["available"] if w != choices["default"])
                            command.update(action=phase, value=picked)
                            ask("debug_live_submit", ok=False, command=dict(command, slot=1))
                            ask("answer", ok=False, decision=decision, answer={})
                            self.assertEqual(ask("debug_live_view")["debug"], view)
                        ask("debug_live_submit", command=command)
                        view = ask("debug_live_view")["debug"]
                    ask("debug_advance", decision=decision, live_decision=view["decision"])
                if packet["exhausted"]:
                    break
            else:
                self.fail("match did not reach the official result")
            proof, = [row for row in ask("debug_result")["debug"]["opponent_choices"]
                      if row["phase"] == "opponent_captain"]
            self.assertIsNotNone(picked)
            self.assertEqual((proof["submitted"], proof["kickoff_player"]), (picked, picked))
            ask("discard")
            self.assertEqual(child.wait(timeout=10), 0)
