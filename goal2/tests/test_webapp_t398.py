"""T398 (#1130): goal replays, saved goals and the match's sounds in the web app."""
import base64
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
import wave

from goal2.tests import pypy_engine, requires
from goal2.tests.test_webapp_t393 import NOW, build_web, no_browser
from goal2.tests.test_webapp_t395 import host_of


def career(folder):
    """A career of Chile, whose first match has a goal in its second minute; the saved file."""
    host, ask = host_of(folder)
    ask("load")
    number = {row["name"]: row["number"] for row in ask("browse", year=1990, now=NOW)["countries"]}
    ask("start", country=number["Chile"], name="K Ees")
    return ask("save", name="First career")["file"]


def goal(folder):
    """The match up to that goal, and the goal recorded as the page does."""
    host, ask = host_of(folder)
    ask("load")
    ask("open")
    ask("round")
    match, frames, events = ask("kick_off", captain=None)["screens"][-1], [], []
    while not any(event["kind"] == "goal" for event in events):
        answer = ask("play", count=8)
        frames, events = frames + answer["frames"], events + answer["events"]
    index, event = next((i, event) for i, event in enumerate(events) if event["kind"] == "goal")
    shown = [frame for frame in frames if frame["watermark"] <= index + 1]
    shown.append(frames[len(shown)]) if len(shown) < len(frames) else None
    data = {"frames": shown, "countries": match["countries"], "score": event["score"], "minute": event["minute"], "scorer": event["data"]["scorer"], "kits": match["kits"],
            "kind": match["kind"].upper(), "menu": match["lineups"], "roles": match["roles"], "managed": match["managed"], "marks": 1}
    seen = {"match": match, "event": event, "data": data, "saved": ask("record", name="  The   first ", goal=data), "playing": host.day is not None,
            "nameless": ask("record", name=" ", goal=data), "damaged": ask("record", name="Bad", goal=dict(data, frames=[]))}
    seen["bytes"] = base64.b64encode(Path(seen["saved"]["file"]).read_bytes()).decode()
    return seen


@requires.need(files=("GOAL.DAT",))
class Recorded(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", cls.folder)
        shutil.copy(pypy_engine.call(__name__ + ":career", str(cls.folder)), cls.folder / "save.g2game")
        cls.seen = pypy_engine.call(__name__ + ":goal", str(cls.folder))

    def test_a_goal_names_its_scorer_as_the_elevens_do(self):
        event, match = self.seen["event"], self.seen["match"]
        side = match["lineups"][str(event["data"]["team"])]
        self.assertIn(event["data"]["scorer"], [name for _, name in side[1]])
        self.assertEqual(event["data"]["scorer"].partition(" ")[2], event["data"]["name"])
        self.assertEqual([len(match["lineups"][team][1]) for team in "01"], [11, 11])

    def test_a_saved_goal_is_the_desktops_recording(self):
        from goal2.ui import replays
        path = self.folder / "from-browser.g2goal"
        path.write_bytes(base64.b64decode(self.seen["bytes"]))
        record = replays.read(path)
        self.assertEqual((record["name"], record["kind"], record["data"]), ("The first", "goal", json.loads(json.dumps(self.seen["data"]))))
        self.assertTrue(self.seen["playing"])           # recorded while the match waits
        self.assertIn("name", self.seen["nameless"]["error"])
        self.assertIn("damaged or incomplete", self.seen["damaged"]["error"])


class Sounds(unittest.TestCase):
    def test_the_build_writes_the_desktops_own_cues(self):
        from goal2.ui.match_sound import SAMPLE_RATE, samples
        for name in ("kick", "whistle"):
            with wave.open(io.BytesIO(build_web.cue(name))) as sound:
                self.assertEqual((sound.getframerate(), sound.getnchannels(), sound.getsampwidth(), sound.readframes(sound.getnframes())), (SAMPLE_RATE, 1, 2, samples(name)))


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """The goal, its replay and the sounds in Chromium (half a minute)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", cls.folder)
        save = pypy_engine.call(__name__ + ":career", str(cls.folder))
        httpd = build_web.server(build_web.build(cls.folder / "web"), goal_dat=requires.CACHE / "GOAL.DAT")
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(Path(__file__).with_name("web_goal_t398.cjs")), f"http://127.0.0.1:{httpd.server_port}/", save,
                              *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])], capture_output=True, text=True, timeout=300)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_way_runs_without_an_error(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])

    def test_a_goal_asks_and_holds_the_match(self):
        seen = self.seen
        self.assertIn("Do you want an action replay?", seen["asked"])
        self.assertEqual(seen["asked"].count("**** GOAL **** by"), 2)       # over the pitch and in the commentary, before the answer [#1239]
        self.assertEqual(*seen["held"])
        self.assertIn("Do you want to save this goal?", seen["save asked"])

    def test_the_replay_shows_the_samples_again_and_the_match_goes_on(self):
        seen = self.seen
        self.assertIn("REPLAY", seen["replay"])
        self.assertGreater(len(set(seen["pictures"])), 3)
        self.assertNotIn("REPLAY", seen["after"])
        self.assertGreater(seen["on"], seen["held"][0])

    def test_the_saved_goal_is_listed_played_and_exported(self):
        from goal2.ui import replays
        seen = self.seen
        self.assertEqual(seen["goals"], [" First"])
        self.assertIn("V Emanuel · 2′", seen["goal menu"])
        self.assertIn("REPLAY", seen["goal"])
        path = self.folder / seen["file"]
        path.write_bytes(base64.b64decode(seen["exported"]))
        record = replays.read(path)
        self.assertEqual((record["name"], record["data"]["scorer"], record["data"]["frames"][-1]["sequence"]), ("First", "V Emanuel", seen["held"][0]))
        self.assertEqual(seen["left"], [])

    def test_the_sounds(self):
        seen = self.seen
        self.assertGreater(seen["kicks"], 0)            # before the goal
        self.assertEqual(seen["whistle"], 1)            # at the offered substitution
        self.assertEqual(*seen["muted"])
        self.assertIn("♫ on", seen["muted keys"])

    def test_without_the_automatic_replay_nothing_is_asked(self):
        self.assertEqual(self.seen["ins"], ["OFF", "ON", "ON"])         # what Ins would do next; the last after a reload
        self.assertGreater(self.seen["unasked"][0], self.seen["held"][0])
        self.assertNotIn("action replay?", self.seen["unasked"][1])


if __name__ == "__main__":
    unittest.main()
