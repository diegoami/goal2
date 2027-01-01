"""Goal2 Lab #2 regressions for the browser opponent proof boundary."""

import json
import os
from pathlib import Path
from types import SimpleNamespace
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from goal2.game.engine_python import engine_python
from goal2.tests import requires


def retained_trial(data):
    with TemporaryDirectory() as temporary:
        from goal2.tests.test_webapp_t395 import new_career
        from goal2.webapp.host import Host

        folder = Path(temporary)
        shutil.copyfile(data, folder / "GOAL.DAT")
        shutil.copyfile(new_career(folder), folder / "save.g2game")
        host = Host(folder, "full_pitch")

        def ask(name, **args):
            return json.loads(host.request(name, json.dumps(args)))

        assert ask("load")["engine"] == "python"
        ask("open")
        before = ask("round")["opponent_readback"]
        identity = before["identity"]
        assert identity["fixture"] == [9, 1, 8, 20]
        refused = ask("opponent_trial", identity=dict(identity, slot=1, team=20))
        assert "error" in refused
        assert ask("menu")["opponent_readback"] == before
        accepted = ask("opponent_trial", identity=identity)["opponent_receipt"]
        assert accepted["after"]["teams"][1] == before["engine"]["teams"][1]
        assert "error" in ask("opponent_trial", identity=identity)
        menu = ask("menu")["screens"][0]
        ask("kick_off", captain=menu["captain"]["current"])
        resumed = ask("play", count=4)
        assert resumed["frames"]
        host.leave()
        return [accepted["applications"], resumed["opponent_readback"]["engine"]["teams"][0]["defence_system"]]



class BrowserAuthority(unittest.TestCase):
    def test_bad_match_answer_keeps_the_held_round(self):
        from goal2.webapp.host import Host

        host = Host(".")
        day = host.day = SimpleNamespace(answer=Mock(return_value={"continued": True}), at_menu=True)
        for arguments in (dict(decision=1, action="team", country=8), dict(decision=1)):
            with self.subTest(arguments=arguments):
                self.assertIn("error", json.loads(host.request("answer", json.dumps(arguments))))
                self.assertIs(host.day, day)
                day.answer.assert_not_called()
        self.assertEqual(json.loads(host.request("answer", '{"decision":1,"action":"play"}')), {"continued": True})

    def test_regular_host_refuses_the_opponent_trial(self):
        from goal2.webapp.host import Host

        host = Host(".")
        day = host.day = SimpleNamespace(at_menu=True)
        answer = json.loads(host.request("opponent_trial", '{"identity": {}}'))
        self.assertEqual(answer, {"error": "The opposing trial is unavailable."})
        self.assertIs(host.day, day)
        self.assertNotIn("opponent_readback", answer)

    @requires.need(archaeology=True, files=("GOAL.DAT",))
    def test_pinned_engine_takes_the_opponent_action_and_human_kickoff(self):
        # The overlay must be staged before importing the test package's engine helpers.
        code = """
import json
import sys
from tools.headless_debug_worker import ENGINE_FILES, UPSTREAM, local_engine

with local_engine(sys.argv[1], UPSTREAM, ENGINE_FILES):
    from goal2.tests.test_webapp_opponent_trial import retained_trial
    print(json.dumps(retained_trial(sys.argv[2])))
"""
        actual = subprocess.check_output(
            [engine_python(), "-B", "-c", code, str(requires.archaeology()), str(requires.CACHE / "GOAL.DAT")],
            cwd=requires.ROOT, env=dict(os.environ, GOAL2_ENGINE_CHILD="1"), text=True, timeout=90,
        )
        self.assertEqual(json.loads(actual), [1, "full_pitch"])
