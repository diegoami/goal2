"""T397 (#1130): the team changed at the menu before a match and at its stops, in the web app: the same steps over host.py's own engine and over the
desktop's engine process, then in a browser."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from goal2.tests import pypy_engine, requires
from goal2.tests.test_webapp_t393 import build_web, no_browser
from goal2.tests.test_webapp_t395 import host_of, new_career
from goal2.tests.test_webapp_t396 import over_the_desktops_process


def changes(folder):
    """A round with the team changed at the menu, at a pause and at half time: every request with its answer."""
    host, ask = host_of(folder)
    asked = []

    def step(name, request, /, **arguments):
        answer = ask(request, **arguments)
        asked.append([name, request, arguments, answer])
        return answer
    ask("load")
    ask("open")
    before = host.career.campaign.canonical_hash
    step("menu", "round")
    squad = step("squad", "squad")
    twenty, pool = [row["player"] for row in squad["squad"] if row], [row["player"] for row in squad["pool"]]
    marker = next(row["player"] for row in squad["squad"][:11] if row["marks"])
    step("position", "position", player=twenty[3], key="R")
    step("back", "position", player=twenty[3], key="R-")
    step("club", "position", player=twenty[3], key="C")
    step("tactic", "own_tactic", player=twenty[4], element=1)
    step("mark", "own_tactic", player=marker, element=5)
    step("mark again", "own_tactic", player=marker, element=5)
    step("swap", "move", first=twenty[12], second=twenty[5])            # the bench player first
    step("exchange", "move", first=pool[3], second=twenty[13])          # the pool player first
    step("two pool players", "move", first=pool[5], second=pool[6])     # refused
    step("team", "team")
    step("team tactic", "team_tactic", element=5)
    step("assistant", "assistant")                                      # before the round, on the desk
    menu = step("menu again", "menu")["screens"][0]
    held = host.career.campaign.canonical_hash
    step("kick off", "kick_off", captain=menu["captain"]["current"])
    late = ask("squad")

    def to_stop(*contexts, key=None):
        while True:
            answer = ask("play", count=4, **({"key": key} if key else {}))
            key = None
            if "stop" in answer:
                if answer["stop"]["context"] in contexts:
                    return answer["stop"]
                ask("answer", decision=answer["stop"]["decision"], action={"set_piece": "taker", "substitution_opportunity": "pass"}.get(answer["stop"]["context"], "play"))
    for _ in range(6):
        ask("play", count=4)
    stops = {}
    for context, key in (("pause", "bench"), ("half_time", "quick")):
        stop = stops[context] = to_stop(context, key=key)
        eleven = [row["player"] for row in stop["players"][:11]]
        man = next(row["player"] for row in stop["players"][:11] if row["marks"])
        for name, arguments in (("tactic", dict(action="tactic", player=eleven[4], element=2)), ("mark", dict(action="tactic", player=man, element=5)),
                                ("mark again", dict(action="tactic", player=man, element=5)), ("team", dict(action="team", element=4)),
                                ("position", dict(action="position", player=eleven[5])), ("back", dict(action="position back", player=eleven[5])), ("club", dict(action="club", player=eleven[5]))):
            stop = step(f"{context} {name}", "answer", decision=stop["decision"], **arguments)["stop"]
        ask("answer", decision=stop["decision"], action="play")
    to_stop("post_match")
    ask("answer", decision=host.day.driver.waiting["decision"], action="play")
    while "over" not in ask("play", count=4):
        pass
    end = ask("finish")
    return json.loads(json.dumps(dict(asked=asked, before=before, held=held, late=late, stops=stops, end=end["screens"][-1], after=host.career.campaign.canonical_hash,
                                      squad=ask("squad"), pool=pool, twenty=twenty, marker=marker)))


def alone(folder):
    with patch("goal2.webapp.match.QUICK_STEP", 3600.):
        return changes(folder)


def by_player(answer):
    return {row["player"]: row for row in answer.get("squad", answer.get("players")) if row}


@requires.need(files=("GOAL.DAT",))
class Changes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", folder)
        shutil.copy(pypy_engine.call(__name__ + ":new_career", str(folder)), folder / "save.g2game")
        playing = pypy_engine.start(__name__ + ":alone", str(folder))
        with patch("goal2.tests.test_webapp_t396.rounds", changes):
            cls.desktop = over_the_desktops_process(folder)
        cls.seen = playing.result()
        cls.answer = {name: answer for name, _, _, answer in cls.seen["asked"]}

    def test_every_answer_is_the_one_over_the_desktops_engine_process(self):
        for mine, theirs in zip(self.seen["asked"], self.desktop["asked"]):
            self.assertEqual(mine, theirs, mine[:3])
        self.assertEqual({name: value for name, value in self.seen.items() if name != "asked"}, {name: value for name, value in self.desktop.items() if name != "asked"})

    def test_the_team_at_the_menu(self):
        answer, seen = self.answer, self.seen
        player, tactician = seen["twenty"][3], seen["twenty"][4]
        positions = [by_player(answer[name])[player]["position"] for name in ("squad", "position", "club")]
        self.assertNotEqual(positions[0], positions[1])
        self.assertEqual(positions[2], by_player(answer["squad"])[player]["club_position"])
        self.assertEqual(by_player(answer["back"])[player]["position"], positions[0])                      # Shift+R [#1237]
        self.assertEqual([by_player(answer[name])[tactician]["tactics"][0][2] for name in ("squad", "tactic")].count(True), 1)      # P comes or goes
        marks = [by_player(answer[name])[seen["marker"]]["mark"] for name in ("squad", "mark", "mark again")]
        self.assertEqual((marks[1], len(set(marks))), ("Protect zone P", 3))
        off, on = seen["twenty"][5], seen["twenty"][12]
        order = [row["player"] for row in answer["swap"]["squad"] if row]
        self.assertEqual((order.index(on) < 11, order.index(off) < 11), (True, False))
        self.assertIn(seen["pool"][3], by_player(answer["exchange"]))
        self.assertIn(seen["twenty"][13], [row["player"] for row in answer["exchange"]["pool"]])
        self.assertTrue(answer["two pool players"]["said"])
        self.assertEqual(by_player(answer["two pool players"]), by_player(answer["exchange"]))
        self.assertEqual([row["word"] for row, old in zip(answer["team tactic"]["tactics"], answer["team"]["tactics"]) if row["word"] != old["word"]].__len__(), 1)
        names = [name for team in answer["menu again"]["screens"][0]["teams"] if team["country"] == "Holland" for _, _, name in team["eleven"]]
        self.assertEqual(names, [row["full_name"] for row in answer["two pool players"]["squad"][:11]])

    def test_the_career_has_them_when_the_round_is_published(self):
        seen = self.seen
        self.assertEqual(seen["held"], seen["before"])          # nothing before that
        self.assertNotEqual(seen["after"], seen["before"])
        self.assertIn(seen["pool"][3], by_player(seen["squad"]))
        for refused in (self.answer["assistant"], seen["late"]):
            self.assertEqual(refused["error"], "Finish the round first.")

    def test_the_team_at_a_pause_and_at_half_time(self):
        for context in ("pause", "half_time"):
            stop, answers = self.seen["stops"][context], {name.removeprefix(context + " "): asked["stop"] for name, _, _, asked in self.seen["asked"] if name.startswith(context)}
            with self.subTest(context=context):
                changed = [player for player, row in by_player(answers["tactic"]).items() if row["tactics"] != by_player(stop)[player]["tactics"]]
                self.assertEqual(changed, [stop["players"][4]["player"]])
                man = next(row["player"] for row in stop["players"][:11] if row["marks"])
                marks = [by_player(answers[name])[man]["mark"] for name in ("tactic", "mark", "mark again")]    # the engine then shares out the other men anew
                self.assertEqual(len(set(marks)), 3, marks)
                words = [[row["word"] for row in answers[name]["team"]["tactics"]] for name in ("mark again", "team")]
                self.assertEqual(sum(a != b for a, b in zip(*words)), 1)
                moved = stop["players"][5]["player"]
                positions = [by_player(answers[name])[moved]["position"] for name in ("team", "position", "club")]
                # [T405, #1223; confirmed: goal2-archaeology T152] the engine takes a position at a pause too, as the original does; the page
                # offers its keys there once `positions` says so
                self.assertNotEqual(positions[0], positions[1])
                self.assertEqual(positions[2], by_player(stop)[moved]["club_position"])
                self.assertEqual(by_player(answers["back"])[moved]["position"], positions[0])
        self.assertEqual([self.seen["stops"][context]["positions"] for context in ("pause", "half_time")], [False, True])


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """The same screens by their keys, in Chromium (half a minute)."""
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
        run = subprocess.run(["node", str(Path(__file__).with_name("web_team_t397.cjs")), f"http://127.0.0.1:{httpd.server_port}/", save,
                              *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])], capture_output=True, text=True, timeout=300)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_way_runs_without_an_error(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])

    def test_at_the_menu(self):
        seen = self.seen
        self.assertEqual((seen["squad"][12] in seen["swapped"][:11], seen["squad"][3] in seen["swapped"][:11]), (True, False))
        self.assertEqual(seen["refused"], "Holland has no goalkeeper")
        self.assertNotEqual(*seen["mark"])
        self.assertIn("Changed just now", seen["team"])
        self.assertIn(seen["squad"][12], seen["menu"])

    def test_at_a_pause_and_at_half_time(self):
        seen = self.seen
        self.assertNotIn("next position", seen["pause keys"])
        self.assertIn("his tactics", seen["pause keys"])
        self.assertNotEqual(*seen["pause tactic"])
        self.assertNotEqual(*seen["half position"])
        self.assertIn("Changed just now", seen["half team"])
        self.assertIn("second half", seen["half menu"])


if __name__ == "__main__":
    unittest.main()
