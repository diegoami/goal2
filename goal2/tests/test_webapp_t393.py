"""T393 (#1130): the web app's shell: what the page asks of host.py, the folder that is built, and the page in a real browser."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from goal2.tests import pypy_engine, requires

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools")]
import build_web  # noqa: E402

NOW = "2026-12-25T08:00:00"


def journey(folder):
    """A career through the page's requests, beside the desktop's own readers on the same state."""
    from goal2.desktop.native_team_info import read_card
    from goal2.webapp.host import Host
    host = Host(folder)

    def ask(request, /, **arguments):
        return json.loads(host.request(request, json.dumps(arguments)))
    seen = {"early": ask("desk"), "load": ask("load"), "opening": ask("opening", year=2026), "bad_year": ask("opening", year=1)}
    seen["browse"] = ask("browse", year=2026, now=NOW)
    number = {row["name"]: row["number"] for row in seen["browse"]["countries"]}
    seen["cards"] = {name: ask("card", country=number[name]) for name in ("Holland", "Albania")}
    seen["worlds"] = sorted(host.worlds)
    seen["readers"] = {name: json.loads(json.dumps(read_card(host._world(number[name]), number[name]))) for name in ("Holland", "Albania")}
    seen["nameless"] = ask("start", country=number["Holland"], name="  ")
    seen["long"] = ask("start", country=number["Holland"], name="A name of fifteen")
    seen["pages"], seen["desk"] = ask("start", country=number["Holland"], name=" K Ees ")["pages"], ask("desk")
    view = host.career.desk_view(data_path=host.goal_dat_path)
    seen["squad"] = [row.name for row in view.squad]
    return seen


@requires.need(files=("GOAL.DAT",))
class Requests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seen = pypy_engine.call(__name__ + ":journey", str(requires.CACHE))

    def test_the_list_opens_on_the_continents_with_all_countries_in_both_orders(self):
        browse = self.seen["browse"]
        self.assertEqual((len(browse["countries"]), browse["group"]), (128, 16))
        names = {row["number"]: row["name"] for row in browse["countries"]}
        self.assertEqual([names[number] for number in browse["by_continent"][:3]], ["Denmark", "Germany", "Holland"])
        self.assertEqual(names[browse["by_world"][0]], "Germany")
        self.assertEqual(sorted(browse["by_world"]), sorted(browse["by_continent"]))

    def test_a_card_has_the_desktops_fields(self):
        for name, card in self.seen["cards"].items():
            reader = self.seen["readers"][name]
            for field in ("name", "status", "manager", "world", "top_world", "continental", "top_continental", "formation", "strips",
                          "team_tactics", "player_defaults"):
                self.assertEqual(card[field], reader[field], (name, field))
            self.assertEqual([code for code, _ in card["eleven"]], reader["eleven"])
            self.assertEqual([cells for _, cells in card["skills"]], [bar["cells"] for bar in reader["team_skills"]["bars"]])
            self.assertEqual([len(cells) for _, cells in card["characteristics"]], [16] * 4)
        self.assertEqual(self.seen["worlds"], [1, 2])       # Albania's card is from the world where it was not chosen

    def test_a_career_starts_with_its_news_and_its_desk(self):
        self.assertIn("K EES !", self.seen["pages"][0]["left"]["lines"])
        desk = self.seen["desk"]
        self.assertEqual((desk["manager"], desk["team"]["name"], desk["title"], desk["phase"]), ("K Ees", "Holland", "European Championship", "QUALIFYING"))
        self.assertEqual([name for *_, name in desk["squad"]], self.seen["squad"])
        self.assertEqual((desk["capacity"], desk["free"]), (22, 2))

    def test_refusals_are_words_for_the_player(self):
        self.assertEqual(self.seen["early"], {"error": "No career is open."})
        self.assertEqual(self.seen["opening"], {"start": 2028, "competition": "Continental qualifying"})
        for name in ("bad_year", "nameless", "long"):
            self.assertTrue(self.seen[name]["error"], name)

    def test_another_file_is_refused(self):
        from goal2.webapp.host import Host
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "GOAL.DAT").write_bytes(b"not it")
            self.assertIn("error", json.loads(Host(folder).request("load")))


class Folder(unittest.TestCase):
    """The build, with a stand-in for the Pyodide package."""
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        package = cls.root / "package.tgz"
        with tarfile.open(package, "w:gz") as archive:
            for name in build_web.RUNTIME:
                info = tarfile.TarInfo(f"package/{name}")
                info.size = 4
                archive.addfile(info, io.BytesIO(b"test"))
        with patch.object(build_web, "fetch", return_value=package):
            cls.out = build_web.build(cls.root / "web", "https://example.invalid/GOAL.DAT")
            cls.again = build_web.build(cls.root / "again")

    def test_no_original_file_is_in_it(self):
        from check_premerge import FORBIDDEN
        names = [path.name for path in self.out.rglob("*")] + zipfile.ZipFile(self.out / "goal2.zip").namelist()
        self.assertEqual([name for name in names if Path(name).suffix.lower() in FORBIDDEN], [])
        self.assertEqual(json.loads((self.out / "config.json").read_text()), {"goal_dat_url": "https://example.invalid/GOAL.DAT"})

    def test_the_engines_compiled_part_is_the_one_of_the_vendored_source(self):
        """T394: its module is in the zip beside its source, and a record that no longer fits stops the build."""
        name = "goal2/engine/original_match/port/_fast.cpython-314-wasm32-emscripten.so"
        self.assertEqual(zipfile.ZipFile(self.out / "goal2.zip").read(name), (build_web.COMPILED / Path(name).name).read_bytes())
        self.assertNotIn("goal2/webapp/engine/build.json", zipfile.ZipFile(self.out / "goal2.zip").namelist())
        for field in ("sha256", "source_sha256", "pyodide"):
            stale = self.root / field
            shutil.copytree(build_web.COMPILED, stale)
            record = json.loads((stale / "build.json").read_text())
            (stale / "build.json").write_text(json.dumps({**record, field: "other"}))
            with self.subTest(field), patch.object(build_web, "COMPILED", stale), self.assertRaises(SystemExit):
                build_web.compiled()

    def test_opponent_proof_stages_the_overlay_without_the_rust_kit(self):
        with self.assertRaisesRegex(ValueError, "separate --out"):
            build_web.build(opponent_arm="hold", archaeology=self.root)
        name = "goal2/engine/original_match/match.py"
        with patch.object(build_web, "fetch", return_value=self.root / "package.tgz"), \
                patch.object(build_web, "opponent_engine", return_value={name: b"proof overlay"}):
            proof = build_web.build(self.root / "opponent", opponent_arm="hold", archaeology=self.root)
        with zipfile.ZipFile(proof / "goal2.zip") as archive:
            self.assertEqual(archive.namelist().count(name), 1)
            self.assertEqual(archive.read(name), b"proof overlay")
            self.assertNotIn("goal2/webapp/engine/rust.json", archive.namelist())
        self.assertFalse((proof / "goal2_kit.wasm").exists())
        self.assertIn('const OPPONENT_ARM = "hold";', (proof / "worker.js").read_text())
        self.assertIn("const OPPONENT_ARM = null;", (self.out / "worker.js").read_text())

    def test_the_same_source_gives_the_same_files(self):
        self.assertEqual((self.out / "goal2.zip").read_bytes(), (self.again / "goal2.zip").read_bytes())

    def test_goal2_runs_from_the_zip_alone(self):
        """As in the browser: no window library, no checkout, only the zip and Python's own library."""
        app = self.root / "app"
        zipfile.ZipFile(self.out / "goal2.zip").extractall(app)
        code = ("import sys, json, pkgutil; sys.path.insert(0, sys.argv[1])\nfrom goal2.webapp.host import Host\nimport goal2\n"
                "for name in ('goal2.desktop.native_countries', 'goal2.desktop.native_team_info', 'goal2.desktop.native_save_owner', 'goal2.game.season_worker',\n"
                "             'goal2.game.native_new_game', 'goal2.core.views', 'goal2.engine.original_match.route'): __import__(name)\n"
                "assert goal2.__file__.startswith(sys.argv[1]); print(Host(sys.argv[1]).request('opening', json.dumps({'year': 2026})))")
        run = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(app)], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["start"], 2028)

    def test_every_letter_of_the_titles_has_its_glyph(self):
        glyphs = json.loads((self.out / "glyphs.json").read_text(encoding="utf8"))
        self.assertEqual({letter for title in ("European Championship", "World cup", "American Cup of Nations") for letter in title} - set(glyphs["GLYPHS"]), set())
        css = (self.out / "theme.css").read_text()
        self.assertEqual([name for name in ("--ground", "--heading", "--card-label", "--key-hint", "--title-banner") if name not in css], [])

    def test_a_folder_that_is_not_the_builds_is_left_alone(self):
        mine = self.root / "mine"
        mine.mkdir()
        (mine / "notes.txt").write_text("keep")
        with patch.object(build_web, "fetch"), self.assertRaises(SystemExit):
            build_web.build(mine)
        self.assertEqual((mine / "notes.txt").read_text(), "keep")


def no_browser():
    if not shutil.which("node"):
        return "node absent"
    found = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, cwd=ROOT)
    return "playwright absent" if found.returncode else None


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """The page itself, in Chromium (about a minute)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        out = build_web.build(Path(temporary.name) / "web")
        httpd = build_web.server(out, goal_dat=requires.CACHE / "GOAL.DAT")
        cls.addClassCleanup(httpd.server_close)
        cls.addClassCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        run = subprocess.run(["node", str(Path(__file__).with_name("web_journey_t393.cjs")), f"http://127.0.0.1:{httpd.server_port}/",
                              str(requires.CACHE / "GOAL.DAT"), *filter(None, [os.environ.get("GOAL2_WEB_PICTURES")])],
                             capture_output=True, text=True, timeout=300)
        cls.seen = json.loads(run.stdout or json.dumps({"failure": run.stderr}))

    def test_the_whole_way_runs_without_an_error(self):
        self.assertNotIn("failure", self.seen)
        self.assertEqual(self.seen["errors"], [])

    def test_a_new_career_reaches_the_desk(self):
        seen = self.seen
        self.assertEqual(seen["compiled"], "true")          # T394: the engine's compiled part is in use
        self.assertIn("come later", seen["two"])
        self.assertEqual((seen["first"][:3], len(seen["first"])), (["Denmark", "Germany", "Holland"], 16))
        self.assertIn("Denmark", seen["kept"])
        self.assertIn("D Advocaat", seen["card"])
        self.assertIn("Type the manager's name first", seen["nameless"])
        self.assertIn("K EES !", seen["news"][0])
        for words in ("1992", "QUALIFYING", "K Ees", "Holland------", "M Van Basten", "select squad (22, 2 free)", "Fixture list Enter"):
            self.assertIn(words, seen["desk"])

    def test_the_title_the_import_and_the_desk_lead_to_the_desktop_app(self):
        """[designed: owner, 2026-12-26; T411] The repository's newest release, by the link and by D."""
        self.assertEqual(self.seen["links"], ["https://github.com/diegoami/goal2/releases/latest"] * 4)

    def test_the_players_own_file_is_checked_and_kept(self):
        self.assertIn("404", self.seen["missing"])
        self.assertIn("wrong.dat", self.seen["wrong"])
        self.assertEqual(self.seen["served"], 2)            # asked again after the reload, then the kept copy was used


if __name__ == "__main__":
    unittest.main()
