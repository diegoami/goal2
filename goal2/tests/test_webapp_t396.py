"""T396 (#1130): a match day in the web app. The same rounds are played twice: by host.py's own engine in one process, as in a browser, and over the
desktop's engine process; then in a browser."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from goal2.tests import pypy_engine, requires
from goal2.tests.test_webapp_t393 import build_web, no_browser
from goal2.tests.test_webapp_t395 import host_of, new_career


def rounds(folder):
    """Two rounds of the career saved beside GOAL.DAT, as the page asks for them. Everything the host answered, and the careers after the rounds."""
    host, ask = host_of(folder)
    seen = {"asked": []}

    def step(request, /, **arguments):
        answer = ask(request, **arguments)
        seen["asked"].append([request, arguments, answer])
        return answer

    def play_to(key=None):
        """To the next stop or the end, the samples left out."""
        frames = 0
        while True:
            answer = step("play", count=4, **({"key": key} if key else {}))
            key, frames = None, frames + len(answer.get("frames", ()))
            if "stop" in answer or "over" in answer or "error" in answer:
                return answer.get("stop"), frames
    ask("load")
    ask("open")
    seen["before"] = host.career.campaign.canonical_hash
    # The first round: a request in play, the offer let go once and then taken, a swap, the same two again, a pause, R, a swap at half time.
    menu = step("round")["screens"][-1]
    seen["held"] = ask("save", name="Now")
    step("kick_off", captain=menu["captain"]["current"])
    for _ in range(10):
        step("play", count=4)
    stop, _ = play_to("substitution")
    while stop["context"] != "substitution_opportunity":
        step("answer", decision=stop["decision"], action="taker")
        stop, _ = play_to()
    step("answer", decision=stop["decision"], action="pass")
    stop, _ = play_to()
    while stop["context"] != "substitution_opportunity":
        step("answer", decision=stop["decision"], action="taker")
        stop, _ = play_to()
    step("answer", decision=stop["decision"], action="offer")
    stop, _ = play_to()
    pair = [stop["players"][4]["player"], stop["players"][13]["player"]]
    stop = step("answer", decision=stop["decision"], action="substitute", pair=pair)["stop"]
    seen["swapped"] = [stop["players"][4]["player"], stop["players"][13]["player"], pair]
    stop = step("answer", decision=stop["decision"], action="substitute", pair=pair[::-1])["stop"]       # who went off cannot come back
    seen["stale"] = ask("answer", decision=1, action="play")
    step("answer", decision=stop["decision"], action="play")
    stop, _ = play_to("bench")
    while stop["context"] != "pause":
        step("answer", decision=stop["decision"], action="taker")
        stop, _ = play_to()
    seen["request"] = []
    for _ in range(3):
        stop = step("answer", decision=stop["decision"], action="request")["stop"]
        seen["request"].append(stop["requested"])
    step("answer", decision=stop["decision"], action="play")
    stop, seen["after_r"] = play_to("quick")
    seen["stops"] = [stop["context"]]
    while stop is not None:
        if stop["context"] == "substitution_opportunity":
            step("answer", decision=stop["decision"], action="pass")
        elif stop["context"] == "half_time":
            half = step("answer", decision=stop["decision"], action="substitute", pair=[stop["players"][6]["player"], stop["players"][15]["player"]])["stop"]
            step("answer", decision=half["decision"], action="play")
        else:
            step("answer", decision=stop["decision"], action="play")
        stop, _ = play_to()
        seen["stops"].append(stop and stop["context"])
    step("finish")
    seen["first"] = [host.career.campaign.canonical_hash, host.career.unsaved, host.day is None]
    # The second round: another country's match, ticked on the fixture list, watched for a while; then the own match with N.
    listing = ask("fixtures")
    ticked = [row for row in listing["rows"] if not row["own"] and not row["watch"]][2]
    ask("watch", fixture=ticked["number"])
    seen["listed"] = [row["number"] for row in listing["rows"]]
    seen["ticked"] = [side[0] for side in ticked["sides"]]
    screens = step("round")["screens"]
    while screens[-1]["screen"] != "desk":
        if screens[-1]["screen"] == "menu":
            screens = step("kick_off", captain=None)["screens"]
            continue
        if screens[-1]["managed"] is None:
            for _ in range(5):
                step("play", count=4)
        stop, _ = play_to("quick")
        while stop is not None:
            step("answer", decision=stop["decision"], action="pass" if stop["context"] == "substitution_opportunity" else "play")
            stop, _ = play_to()
        screens = step("finish")["screens"]
    seen["second"] = host.career.campaign.canonical_hash
    # A round given up leaves the career as it was.
    ask("round")
    seen["left"] = [ask("leave"), host.career.campaign.canonical_hash, ask("desk")["year"]]
    return json.loads(json.dumps(seen))


def over_the_desktops_process(folder):
    """`rounds` with the desktop's season owner on its own engine process instead of match.py's."""
    from goal2.game.native_season import NativeSeasonOwner
    owners = []

    class Season(NativeSeasonOwner):
        def __init__(self, *args, **options):
            owners.append(self)
            super().__init__(*args, **options)

        def poll(self):
            deadline = time.monotonic() + 120
            while (status := super().poll()) in ("opening", "advancing", "configuring", "preparing"):
                if time.monotonic() > deadline:
                    raise AssertionError("the desktop's engine did not answer")
                time.sleep(.001)
            return status

        def close(self):
            super().close()
            self.wait_disposed()
    with patch("goal2.webapp.match.LocalSeason", Season), patch("goal2.webapp.match.QUICK_STEP", 3600.):
        try:
            return rounds(folder)
        finally:
            for owner in owners:
                owner.close()


def alone(folder):
    with patch("goal2.webapp.match.QUICK_STEP", 3600.):         # the steps of a quick result are the clock's; here one step is the rest of it
        return rounds(folder)


@requires.need(files=("GOAL.DAT",))
class Rounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", folder)
        shutil.copy(pypy_engine.call(__name__ + ":new_career", str(folder)), folder / "save.g2game")
        playing = pypy_engine.start(__name__ + ":alone", str(folder))
        cls.desktop = over_the_desktops_process(folder)
        cls.seen = playing.result()

    def test_every_answer_and_every_career_is_the_one_over_the_desktops_engine_process(self):
        self.assertEqual(len(self.seen["asked"]), len(self.desktop["asked"]))
        for number, (mine, theirs) in enumerate(zip(self.seen["asked"], self.desktop["asked"])):
            self.assertEqual(mine, theirs, (number, mine[:2]))
        self.assertEqual({name: value for name, value in self.seen.items() if name != "asked"},
                         {name: value for name, value in self.desktop.items() if name != "asked"})
        self.assertEqual(len({self.seen["before"], self.seen["first"][0], self.seen["second"]}), 3)

    def screens(self, request):
        return [[screen["screen"] for screen in answer["screens"]] for name, _, answer in self.seen["asked"] if name == request]

    def test_the_screens_come_in_the_originals_order(self):
        self.assertEqual(self.screens("round")[0], ["round", "menu"])
        self.assertEqual(self.screens("kick_off")[0], ["pitch"])
        self.assertEqual(self.screens("finish")[0][0], "round")
        for finish in (self.screens("finish")[0], self.screens("finish")[-1]):
            self.assertEqual(finish[-1], "desk")
        self.assertEqual(self.seen["first"][1:], [True, True])          # published, not yet saved, and the round is over

    def test_the_own_match_stands_in_the_rounds_results(self):
        before = self.seen["asked"][0][2]["screens"][0]
        after = next(answer for name, _, answer in self.seen["asked"] if name == "finish")["screens"][0]
        board = next(answer["stop"]["board"] for name, _, answer in self.seen["asked"] if name == "play" and answer.get("stop", {}).get("context") == "post_match")
        self.assertIsNone(before["match"]["score"])
        self.assertEqual((after["settled"], after["match"]["home_name"]), (before["rows"], before["match"]["home_name"]))
        self.assertEqual(after["match"]["score"], board["score"][::-1])         # the home side is the board's second
        goals = [len(side) for side in board["scorers"]]
        self.assertEqual((goals, board["quick"], board["best"]), (board["score"], True, ""))

    def test_a_request_leads_to_the_offer_and_the_offer_to_the_bench(self):
        contexts = [answer["stop"]["context"] for name, _, answer in self.seen["asked"] if "stop" in answer]
        self.assertGreaterEqual(contexts.count("substitution_opportunity"), 2)          # let go once, it comes again
        self.assertIn("substitution", contexts)
        self.assertTrue(any("Substitution requested" in answer.get("note", "") for _, _, answer in self.seen["asked"]))
        off, on, pair = self.seen["swapped"]
        self.assertEqual([off, on], pair[::-1])
        self.assertEqual(self.seen["request"], [True, False, True])

    def test_who_went_off_cannot_come_back(self):
        again = [answer["stop"] for name, asked, answer in self.seen["asked"] if asked.get("action") == "substitute"][1]
        self.assertTrue(again["said"])
        self.assertEqual([again["players"][4]["player"], again["players"][13]["player"]], self.seen["swapped"][:2])
        for name, asked, answer in self.seen["asked"]:
            if "stop" in answer:        # the page reads these of every stop, a refused edit's too
                self.assertLessEqual({"frames", "events", "note", "requested"}, set(answer), asked)

    def test_samples_carry_the_events_before_them(self):
        told, last = 0, -1
        for name, _, answer in self.seen["asked"]:
            if answer.get("screens", [{}])[-1].get("screen") == "pitch":
                told, last = 0, -1
            for frame in answer.get("frames", ()):
                self.assertEqual(frame["sequence"], last + 1)
                last = frame["sequence"]
                self.assertLessEqual(frame["watermark"], told + len(answer["events"]))
            told += len(answer.get("events", ()))
        self.assertEqual(self.seen["after_r"], 0)       # after R no sample is shown

    def test_a_ticked_match_of_two_other_countries_is_watched(self):
        watched = [screens[-1] for name, _, answer in self.seen["asked"] for screens in [answer.get("screens")] if screens and screens[-1]["screen"] == "pitch" and screens[-1]["managed"] is None]
        self.assertIn(sorted(self.seen["ticked"]), [sorted(match["countries"]) for match in watched])       # the game has ticked others itself

    def test_the_results_before_a_watched_match_are_not_lost(self):
        """The season reports a round in parts, each since the last match it stopped for; the list before the own match has them all."""
        before = [screen for _, _, answer in self.seen["asked"] for screen in answer.get("screens", ()) if screen["screen"] == "round" and not screen["after"]][1]
        self.assertEqual([row["fixture_id"] for row in before["rows"]] + [before["match"]["fixture_id"]], self.seen["listed"])

    def test_a_round_that_is_played_holds_the_career(self):
        self.assertEqual(self.seen["held"], {"error": "Finish the round first.", "unsaved": True})
        self.assertIn("gone on since", self.seen["stale"]["error"])
        self.assertEqual(self.seen["left"][1], self.seen["second"])


def one_round(folder, after):
    """A round of the saved career by the page's requests: `after` samples of the own match, R, every stop played on. The career after it."""
    host, ask = host_of(folder)
    ask("load")
    ask("open")
    ask("round")
    ask("kick_off", captain=None)
    shown, key = 0, None
    while True:
        answer = ask("play", count=min(4, after - shown) if shown < after else 1, **({"key": key} if key else {}))
        shown, key = shown + len(answer["frames"]), None
        if "over" in answer:
            break
        if "stop" in answer:
            ask("answer", decision=answer["stop"]["decision"], action={"set_piece": "taker", "substitution_opportunity": "pass"}.get(answer["stop"]["context"], "play"))
        if shown == after and not host.day.driver.quick:
            key = "quick"
    ask("finish")
    return host.career.campaign.canonical_hash, shown


@requires.need(slow=True, modules=("PySide6",), files=("GOAL.DAT",))
class DesktopWindow(unittest.TestCase):
    """The desktop's own window plays the round, with its own order of requests (half a minute)."""
    def test_a_round_leaves_the_career_the_desktop_window_leaves(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from goal2.desktop import data_setup
        from goal2.tests.native_interval import to_bench
        from goal2.ui.window import Window
        app = QApplication.instance() or QApplication([])
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", folder)
        save = Path(pypy_engine.call(__name__ + ":new_career", str(folder)))
        shutil.copy(save, folder / "save.g2game")
        target = data_setup.paths(folder / "desktop")
        target.data.mkdir(parents=True)
        shutil.copy(requires.CACHE / "GOAL.DAT", target.data)
        target.saves.mkdir(parents=True, exist_ok=True)
        shutil.copy(save, target.saves)
        window = Window(target)
        window.show()
        self.addCleanup(lambda: (window.leave(), window.deleteLater(), app.processEvents()))
        name = lambda: type(window.current()).__name__          # noqa: E731

        def key(which):
            QTest.keyClick(window, which)
            app.processEvents()

        def until(condition, step=lambda: None, limit=400):
            end = time.monotonic() + limit
            while not condition():
                self.assertLess(time.monotonic(), end, name())
                step()
                QTest.qWait(2)
        window.start()
        key(Qt.Key.Key_Return)
        desk = window.current()
        desk.play_next_game()
        day = desk.native_round
        until(lambda: day.phase == "before_results")
        key(Qt.Key.Key_Return)
        until(lambda: name() == "MenuScreen")
        key(Qt.Key.Key_Return)
        until(lambda: name() == "ChooseScreen")
        key(Qt.Key.Key_C)
        until(lambda: day.phase == "playing" and len(day.pitch.controller.driver.frames) >= 12)
        pitch = day.pitch
        driver, sent, send = pitch.controller.driver, [], pitch.controller.driver._send

        def recording(action, **values):
            if action == "quick":
                sent.append(len(driver.frames))
            send(action, **values)
        driver._send = recording
        key(Qt.Key.Key_R)

        def stops():
            screen = window.current()
            if name() == "NativeChooseScreen":
                key(Qt.Key.Key_C)
            elif day.phase == "playing" and name() in ("BoardScreen", "MenuScreen"):
                to_bench(window, key)
            elif name() in ("NativeHalfTimeScreen", "NativeSubstitutionScreen", "NativeExtraTimeScreen") and screen.phase == "ready":
                key(Qt.Key.Key_Space)
            elif screen is pitch and pitch.stop_box.open or name() == "NativeReviewScreen" and screen.phase == "ready":
                key(Qt.Key.Key_Return)
        until(lambda: day.phase == "complete", stops)
        key(Qt.Key.Key_Return)
        until(lambda: day.phase == "after_results")
        until(lambda: day.phase == "finished" or window.current() is desk, lambda: key(Qt.Key.Key_Return))
        self.assertEqual(desk.model.campaign.revision, 1)
        self.assertNotIn("substitution_opportunity", [context for context, _ in driver.choices])
        self.assertEqual(pypy_engine.call(__name__ + ":one_round", str(folder), sent[0]), (desk.model.campaign.canonical_hash, sent[0]))


class Answers(unittest.TestCase):
    """The stops that two rounds need not meet: what the page's answer becomes."""
    def day(self, context):
        from goal2.webapp.match import MatchDay
        day, sent = object.__new__(MatchDay), []

        def send(name):
            return lambda *values: sent.append([name, *values])
        day.driver = SimpleNamespace(waiting={"decision": 7, "event": {"data": {"context": context}}}, status="playing", pending=False, set_held=lambda held: None, choices=[],
                                     **{name: send(name) for name in ("answer", "answer_choice", "answer_half_time", "answer_pause", "answer_substitution", "answer_extra_time")})
        day.view = SimpleNamespace(snapshot=SimpleNamespace(data={"request_substitution": False}))
        return day, sent

    def test_each_stop_gets_its_own_answer(self):
        for context, asked, wanted in (
                ("set_piece", dict(action="taker", player=301), ["answer_choice", 7, {"taker": 301}]), ("set_piece", dict(action="taker"), ["answer_choice", 7, {"taker": None}]),
                ("shootout_order", dict(action="order", order=[3, 1]), ["answer_choice", 7, {"shootout_order": [3, 1]}]),
                ("substitution_opportunity", dict(action="offer"), ["answer_choice", 7, {"opportunity": "accept"}]),
                ("substitution_opportunity", dict(action="pass"), ["answer_choice", 7, {"opportunity": "timeout"}]),
                ("extra_time", dict(action="play"), ["answer_extra_time", 7, {}]), ("half_time", dict(action="play"), ["answer_half_time", {}]),
                ("half_time", dict(action="substitute", pair=[1, 2]), ["answer_half_time", {"edit_only": True, "substitutions": [[1, 2]]}]),
                ("pause", dict(action="request"), ["answer_pause", 7, {"edit_only": True, "request_substitution": True}]),
                ("post_match", dict(action="play"), ["answer", {"post_match_exit": True}])):
            with self.subTest(context=context, asked=asked):
                day, sent = self.day(context)
                self.assertEqual((day.answer(7, **asked), sent), ({}, [wanted]))
        with self.assertRaisesRegex(ValueError, "gone on since"):
            self.day("pause")[0].answer(6, "play")

    def test_an_engine_that_fails_ends_the_round_and_says_so(self):
        from goal2.webapp.host import Host
        host, closed = Host("."), []
        host.day = SimpleNamespace(close=lambda: closed.append(True), play=lambda count, key: (_ for _ in ()).throw(ValueError("The match stopped: a test")))
        self.assertEqual((json.loads(host.request("play", '{"count": 4}')), host.day, closed), ({"error": "The match stopped: a test"}, None, [True]))


class Engine(unittest.TestCase):
    def test_a_refusal_keeps_the_season_and_a_failure_ends_it(self):
        from goal2.game.season_worker import SeasonRequestError
        from goal2.webapp.match import LocalEngine
        for error, lost in ((SeasonRequestError("no"), False), (RuntimeError("broken"), True)):
            replies = []
            engine = LocalEngine(lambda kind, value: replies.append((kind, value)))
            engine.worker = SimpleNamespace(dispatch=lambda header: (_ for _ in ()).throw(error))
            engine.season_request("next", count=1)
            self.assertEqual([(kind, value["lost"]) for kind, value in replies], [("season_error", lost)])
            self.assertEqual(engine.season_active, not lost)

    @requires.need(files=("web/pyodide-314.0.8.tgz",))
    def test_the_match_loads_from_the_zip_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            out = build_web.build(Path(folder) / "web")
            zipfile.ZipFile(out / "goal2.zip").extractall(Path(folder) / "goal2")
            code = (f"import sys; sys.path.insert(0, {str(Path(folder) / 'goal2')!r})\nfor name in ('PySide6', 'pygame', 'unicorn'): sys.modules[name] = None\n"
                    "import goal2.webapp.match, goal2.ui.kits, goal2.desktop.watched, goal2.game.match_board; print(goal2.webapp.match.__file__)")
            run = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=120)
        self.assertIn(str(Path(folder)), run.stdout, run.stderr)


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """A round by the page's keys, in Chromium (about a minute)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", folder)
        save = pypy_engine.call(__name__ + ":new_career", str(folder))
        httpd = build_web.server(build_web.build(folder / "web"), goal_dat=requires.CACHE / "GOAL.DAT")
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(Path(__file__).with_name("web_match_t396.cjs")), f"http://127.0.0.1:{httpd.server_port}/", save,
                              *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])], capture_output=True, text=True, timeout=400)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_round_runs_to_the_desk_without_an_error(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])
        self.assertIn("Round complete.", self.seen["desk"])

    def test_before_the_match(self):
        seen = self.seen
        self.assertIn("your match is next", seen["results"])
        self.assertIn("before kick-off", seen["menu"])
        self.assertIn("Choose your captain to kick off", seen["captain"])

    def test_the_pitch_plays_and_takes_the_keys(self):
        seen = self.seen
        self.assertGreater(seen["samples"][1], seen["samples"][0])
        self.assertEqual(seen["speeds"], ["speed»»»»", "speed»»»»»", "speed»»»»"])
        self.assertNotEqual(*seen["styles"])            # another display style draws another picture
        self.assertEqual(seen["reading"][0], seen["reading"][1])        # reading the commentary holds the match
        self.assertIn("view commentary", seen["reading"][2])

    def test_a_substitution_is_made_at_the_bench(self):
        seen = self.seen
        self.assertIn("SUBSTITUTION OPPORTUNITY", seen["offer"])
        self.assertEqual((seen["bench"][0][1], seen["bench"][0][12]), (seen["bench"][1][12], seen["bench"][1][1]))
        self.assertIn(" on for ", seen["made"])
        self.assertEqual(seen["refused"], ["That bench player is unavailable.", seen["bench"][1]])     # who went off stays off
        self.assertIn("MATCH STOPPED", seen["stop menu"])
        self.assertIn("possession", seen["stop board"])

    def test_a_quick_result_stops_at_half_time_and_ends_with_the_board(self):
        self.assertIn("HALF TIME", self.seen["boards"][0])
        self.assertIn("FULL TIME", self.seen["boards"][-1])
        self.assertIn("your match", self.seen["final results"])


if __name__ == "__main__":
    unittest.main()
