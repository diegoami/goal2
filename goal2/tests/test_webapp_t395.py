"""T395 (#1130): a career in the web app: squad, tactics, fixtures and saves, beside the desktop's own jobs on the same career; then in a browser."""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from goal2.tests import pypy_engine, requires
from goal2.tests.test_webapp_t393 import NOW, build_web, no_browser


def host_of(folder):
    from goal2.webapp.host import Host
    host = Host(folder)

    def ask(request, /, **arguments):
        return json.loads(host.request(request, json.dumps(arguments)))
    return host, ask


def new_career(folder):
    """A career of Holland, saved by the page's own requests into `folder`; the file's path."""
    host, ask = host_of(folder)
    ask("load")
    number = {row["name"]: row["number"] for row in ask("browse", year=1990, now=NOW)["countries"]}
    ask("start", country=number["Holland"], name="K Ees")
    return ask("save", name="First career")["file"]


def journey(folder):
    """Every change the page can ask for, on the save beside GOAL.DAT: [what was asked, the answer, the career after it]."""
    host, ask = host_of(folder)
    seen = {"closed": ask("squad"), "load": ask("load"), "open": ask("open"), "steps": []}

    def step(request, /, **arguments):
        answer, campaign = ask(request, **arguments), host.career.campaign
        seen["steps"].append([request, arguments, answer, campaign.canonical_hash, campaign.extra_squad])
        return answer
    squad = ask("squad")
    seen["squad"] = squad
    twenty, pool = [row["player"] for row in squad["squad"] if row], [row["player"] for row in squad["pool"]]
    step("position", player=twenty[3], key="R")
    step("position", player=twenty[3], key="R-")
    step("position", player=twenty[3], key="C")
    step("own_tactic", player=twenty[3], element=1)
    step("own_tactic", player=pool[4], element=2)
    step("move", first=twenty[3], second=twenty[13])        # a starter and a bench player
    step("pick", player=pool[8])
    step("move", first=pool[8], second=twenty[13])          # the pool player first
    step("move", first=twenty[4], second=pool[9])           # the squad player first
    step("fill", place=1, player=pool[2])
    step("move", first=pool[5], second=pool[2])             # a pool player takes the filled place
    step("move", first=pool[5], second=twenty[12])          # the extra player changes places with one of the twenty
    step("move", first=pool[20], second=pool[21])           # refused: two pool players
    step("assistant")
    step("assistant")
    step("team_tactic", element=5)
    listing = step("fixtures")
    other, own = (next(row["number"] for row in listing["rows"] if row["own"] is mine) for mine in (False, True))
    step("watch", fixture=other)
    step("watch", fixture=other)
    step("watch", fixture=own)                              # refused: the own match is always watched
    step("friendly", fixture=own)
    seen["opponents"] = ask("opponents")
    seen["opponent card"] = ask("opponent", country=seen["opponents"]["by_continent"][5])
    step("friendly", fixture=own, opponent=seen["opponents"]["by_continent"][5])
    seen["team"], seen["desk"] = ask("team"), ask("desk")
    saved = ask("save", name=" My   second ")
    seen["saved"], seen["file"] = saved, base64.b64encode(Path(saved["file"]).read_bytes()).decode()
    seen["not_kept"] = ask("not_kept")
    seen["nameless"] = ask("save", name=" ")
    seen["close"], seen["after"] = ask("close"), ask("desk")
    return seen


class Desktop:
    """The same changes as the desktop's screens make them: jobs on the PyPy worker, their replies published on the career."""
    ACTIONS = {"position": "player-position", "own_tactic": "player-tactic", "roster_move": "squad-move", "team_tactic": "team-tactic"}

    def __init__(self, path):
        from goal2.ui import saves
        self.owner = saves.load(path, None, native=True)
        self.campaign = self.owner.campaign
        self.assisted = None

    def wait(self, job):
        deadline = time.monotonic() + 120
        while (result := job.poll()) is None:
            if time.monotonic() > deadline:
                raise AssertionError("the desktop's job did not finish")
            time.sleep(.01)
        return result

    def edit(self, operation, **selection):
        from goal2.game.native_squad_job import NativeSquadJob
        kind, reply = self.wait(NativeSquadJob(self.owner, self.campaign.state, self.campaign.revision, operation, **selection))
        if kind != operation:
            raise AssertionError((kind, reply))
        if operation in self.ACTIONS:
            self.campaign.publish_management(reply["state"], action=self.ACTIONS[operation], revision=reply["revision"],
                                             input_hash=reply["input_hash"], output_hash=reply["output_hash"])
        return reply

    def step(self, request, arguments):
        if request in ("position", "own_tactic"):
            self.edit(request, **arguments)
        elif request == "team_tactic":
            from goal2.engine.original_match import Image
            from goal2.game import engine_tables
            country, = Image.from_state(self.campaign.state, engine_tables.load()).managed_countries()
            self.edit(request, country=country, **arguments)
        elif request == "fill":
            self.edit("pool_pick", player=arguments["player"])
            self.campaign.fill_extra(arguments["place"], arguments["player"])
        elif request == "move":
            first, second = arguments["first"], arguments["second"]
            extras = self.campaign.extra_squad
            if first in extras:                                 # as goal2/ui/native_squad.py's _promote
                place = extras.index(first)
                self.edit("roster_move", first=second, second=first)
                self.campaign.fill_extra(place, second)
            elif second in extras:
                self.campaign.fill_extra(extras.index(second), first)
            else:
                self.edit("roster_move", first=first, second=second)
        elif request == "assistant":
            from goal2.game.native_assistant_job import NativeAssistantJob
            kind, _ = self.wait(NativeAssistantJob(self.owner, self.campaign.revision, prepared_page=self.assisted == self.campaign.revision))
            if kind != "committed":
                raise AssertionError(kind)
            self.assisted = self.campaign.revision
        elif request == "watch":
            self.owner.finish_fixture_watch(self.wait(self.owner.start_fixture_watch(arguments["fixture"]))[1])
        elif request == "friendly":
            self.owner.finish_friendly_edit(self.wait(self.owner.start_friendly_edit(arguments["fixture"], arguments.get("opponent")))[1])


@requires.need(files=("GOAL.DAT",))
class Career(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", cls.folder)
        shutil.move(pypy_engine.call(__name__ + ":new_career", str(cls.folder)), cls.folder / "save.g2game")
        cls.seen = pypy_engine.call(__name__ + ":journey", str(cls.folder))

    def steps(self, request):
        return [step for step in self.seen["steps"] if step[0] == request]

    def test_every_change_leaves_the_career_the_desktop_leaves(self):
        desktop = Desktop(self.folder / "save.g2game")
        hashes = {desktop.campaign.canonical_hash}
        for request, arguments, answer, state, extras in self.seen["steps"]:
            if "error" not in answer:
                desktop.step(request, arguments)
            with self.subTest(request, **arguments):
                self.assertEqual((state, list(extras)), (desktop.campaign.canonical_hash, list(desktop.campaign.extra_squad)))
            hashes.add(state)
        self.assertGreater(len(hashes), 10)             # the changes did change the career

    def test_the_squad_is_the_desktops(self):
        from goal2.desktop.native_squad_model import NativeSquadModel
        from goal2.game.player_card import card
        from goal2.ui import saves
        model = NativeSquadModel(saves.load(self.folder / "save.g2game", None, native=True).campaign, requires.CACHE / "GOAL.DAT")
        squad, view = self.seen["squad"], model.view()
        self.assertEqual([row and row["player"] for row in squad["squad"]], view["squad_slots"])
        self.assertEqual([row["player"] for row in squad["pool"]], [row["id"] for row in model.pool_view()["reserves"]])
        self.assertEqual((squad["country"], squad["capacity"], squad["squad"][20:]), ("Holland", 22, [None, None]))
        for row in (*squad["squad"][:20], *squad["pool"]):
            shown = json.loads(json.dumps(card(model.state, row["player"], model.goaldat)))
            self.assertEqual({name: row[name] for name in row if name in shown and name != "characteristics"},
                             {name: shown[name] for name in shown if name in row and name != "characteristics"})
            self.assertEqual(row["characteristics"], [values[:3] for values in shown["characteristics"]])

    def test_what_the_screens_say(self):
        said = [answer.get("said") for _, _, answer, *_ in self.steps("fill") + self.steps("move")]
        self.assertEqual([words for words in said if words], ["Extra place filled."] * 2)
        self.assertIn("Select two squad players", self.steps("move")[-1][2]["error"])
        first, again = (answer["said"] for _, _, answer, *_ in self.steps("assistant"))
        self.assertRegex(first, r"^Recruited \d+ players?\.\nFilled 2 of 2 extra places\.")
        self.assertRegex(again, r"^No stronger players found\.")
        self.assertEqual([answer.get("said") for _, _, answer, *_ in self.steps("watch")],
                         ["You will watch this match.", "This match gets an automatic result.", None])
        self.assertIn("always watched", self.steps("watch")[-1][2]["error"])
        cancelled, arranged = (answer for _, _, answer, *_ in self.steps("friendly"))
        self.assertIn("Your friendly is cancelled.", cancelled["said"])
        own = next(row for row in arranged["rows"] if row["own"])
        self.assertEqual([side for side, _ in own["sides"] if side != "Holland"], [self.seen["opponent card"]["name"]])
        self.assertEqual((own["enter"], self.seen["desk"]["opponent"]["name"]), ("Cancel the friendly", self.seen["opponent card"]["name"]))

    def test_the_teams_tactics(self):
        before = {row["element"]: row["word"] for row in self.seen["team"]["tactics"]}
        self.assertEqual(sorted(before), list(range(1, 9)))
        after = {row["element"]: row["word"] for row in self.steps("team_tactic")[0][2]["tactics"]}
        self.assertEqual(before, after)                 # what the edit answered is what is read later

    def test_the_originals_refusals_are_words_and_change_nothing(self):
        from goal2.ui import saves
        host, ask = host_of(self.folder)
        host.career = saves.load(self.folder / "save.g2game", None, native=True)
        self.addCleanup(setattr, host, "career", None)
        held = host.career.campaign.canonical_hash
        for refusal, words in (("finals", "Cannot alter squad during finals."), ("tour", "Cannot alter squad whilst on tour.")):
            with patch("goal2.game.native_roster_move.check_pool_pick", return_value={"refusal": refusal}), \
                    patch("goal2.game.native_roster_move.move_player", return_value={"refusal": refusal, "state": None}), \
                    patch.object(host, "squad", side_effect=lambda said: {"said": said}):
                squad = self.seen["squad"]
                pool, starter = squad["pool"][0]["player"], squad["squad"][0]["player"]
                self.assertEqual([ask("pick", player=pool)["said"], ask("fill", place=0, player=pool)["said"], ask("move", first=pool, second=starter)["said"]], [words] * 3)
        self.assertEqual((host.career.campaign.canonical_hash, host.career.campaign.extra_squad), (held, (None, None)))

    def test_a_save_is_the_desktops_file(self):
        from goal2.ui import saves
        saved, last = self.seen["saved"], self.seen["steps"][-1]
        self.assertEqual((saved["name"], saved["country"], saved["manager"], Path(saved["file"]).name), ("My second", "Holland", "K Ees", "my-second.native.g2game"))
        path = self.folder / "from-browser.native.g2game"
        path.write_bytes(base64.b64decode(self.seen["file"]))
        career = saves.load(path, None, native=True)
        self.assertEqual((career.campaign.canonical_hash, list(career.campaign.extra_squad), career.save_name), (last[3], list(last[4]), "My second"))

    def test_the_page_knows_what_is_not_saved(self):
        self.assertEqual([self.seen["open"]["unsaved"], self.seen["steps"][0][2]["unsaved"], self.seen["saved"]["unsaved"], self.seen["not_kept"]["unsaved"]],
                         [False, True, False, True])
        self.assertIn("needs a name", self.seen["nameless"]["error"])
        for closed in (self.seen["closed"], self.seen["after"]):
            self.assertEqual(closed, {"error": "No career is open."})

    def test_other_files_are_refused(self):
        import zipfile
        host, ask = host_of(self.folder / "other")
        host.goal_dat_path.parent.mkdir()
        path = host.goal_dat_path.with_name("save.g2game")
        path.write_bytes(b"not it")
        self.assertIn("not a goal2 save", ask("open")["error"])
        with zipfile.ZipFile(path, "w") as archive:     # a save of the first version's route
            archive.writestr("goal2-save.json", json.dumps({"format": "goal2-named-save", "version": 1, "name": "Old", "saved": "2026-11-20T10:00:00+00:00"}))
        self.assertIn("first version", ask("open")["error"])


class ReadOnlyMemory(unittest.TestCase):
    """The player cards read one unchanged memory through one reader."""
    def test_the_reader_is_made_once_for_bytes_and_anew_for_memory_that_can_change(self):
        from goal2.game import state
        made = []
        with patch.object(state, "_RawSavestate", side_effect=lambda vga, mem: made.append(mem) or object()):
            state._read_only.cache_clear()
            self.addCleanup(state._read_only.cache_clear)
            first = state._wrap_raw(b"", b"one")
            self.assertIs(state._wrap_raw(b"", b"one"), first)
            self.assertIsNot(state._wrap_raw(b"", b"two"), first)
            memory = bytearray(b"one")
            self.assertIsNot(state._wrap_raw(b"", memory), state._wrap_raw(b"", memory))
        self.assertEqual(len(made), 4)


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """The page itself, in Chromium (half a minute)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", cls.folder)
        save = pypy_engine.call(__name__ + ":new_career", str(cls.folder))
        httpd = build_web.server(build_web.build(cls.folder / "web"), goal_dat=requires.CACHE / "GOAL.DAT")
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(Path(__file__).with_name("web_career_t395.cjs")), f"http://127.0.0.1:{httpd.server_port}/", save,
                              *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])], capture_output=True, text=True, timeout=300)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_whole_way_runs_without_an_error(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])

    def test_the_squad_changes_by_the_keys(self):
        seen = self.seen
        self.assertEqual((len(seen["squad"]), seen["squad"][20:]), (22, ["Empty place"] * 2))
        self.assertIn("Put A V Tiggelen here", seen["waiting"])
        self.assertEqual(sorted(seen["swapped"][:11]), sorted([*(name for name in seen["squad"][:11] if name != seen["starter"]), seen["bench"]]))
        self.assertEqual((len(seen["pool"]), seen["second_page"]), (20, "pool 21-40 of 80"))
        self.assertEqual(seen["empty"], "Empty place")
        self.assertEqual(seen["filled"], ["Extra place filled.", seen["chosen"]])
        self.assertIn("Shift+R previous position", seen["position"])
        self.assertNotEqual(seen["position"], seen["position back"])                  # [#1237]
        self.assertEqual((len(seen["own"]), seen["own"] == seen["own_after"]), (4, False))
        self.assertIn("Recruited", seen["assistant"])
        self.assertNotIn("Empty place", seen["recommended"])
        self.assertIn("select squad (22, 0 free)", seen["desk"])

    def test_tactics_and_fixtures(self):
        seen = self.seen
        self.assertIn("protection stand ground", seen["team"])
        self.assertIn("protection stand ground → sag back to box", seen["team_after"][0])
        self.assertIn("protection sag back to box", seen["team_after"][1])
        self.assertEqual(seen["ticked"], ["You will watch this match.", seen["fixtures"][0].replace("auto result", "watch match") + "✓"])
        self.assertIn("CANCELLED", seen["cancelled"][1])
        self.assertIn(f"Hollandv{seen['opponent']}", seen["arranged"][1])

    def test_saves_are_kept_exported_imported_and_removed(self):
        from goal2.ui import saves
        seen = self.seen
        self.assertIn("broken.g2game: not a goal2 save", seen["refused"])
        self.assertIn("imported", seen["imported"])
        self.assertEqual((seen["proposed"], seen["saved"]), ("First career", "Saved as “My second”."))
        self.assertIn("a save needs a name", seen["nameless"])
        self.assertIn("“First career” is there already", seen["replace"])
        self.assertIn("“My second”", seen["start"])
        self.assertEqual((seen["saves"], seen["left"]), (["My second", "First career"], ["My second"]))
        self.assertIn("Remove “First career”", seen["remove"])
        self.assertEqual(seen["loaded"], seen["last"])
        self.assertEqual(seen["lit"], ["fixture list"], "Space opens the squad and leaves the desk's cursor (#1231)")
        path = self.folder / seen["file"]
        path.write_bytes(base64.b64decode(seen["copy"]))        # what the page exports is a save the desktop opens
        career = saves.load(path, None, native=True)
        self.assertEqual((career.save_name, career.summary()["next"]), ("My second", seen["opponent"]))

    def test_leaving_with_changes_asks(self):
        self.assertIn("Do you want to save this game?", self.seen["quit"])
        self.assertEqual(self.seen["dialogs"], ["beforeunload"])


if __name__ == "__main__":
    unittest.main()
