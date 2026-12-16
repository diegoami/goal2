"""[designed: owner, 2026-11-03 (design README §6; technology-2026-11 §4) and 2026-12-13 (#1104); T340] The portable ZIP's trim.

The release ZIP carries only what the new window (`goal2.ui`, the default since T169) imports: no pygame-ce (the superseded
desktop's pitch window, a development build's), no QtWebEngine and no QtPdf (nothing imports them), and its match workers
run under the bundled `pypyw.exe`, which does not open a console window [measured: Package run 49287427789 on `main`,
`worker_console_window`: `pypy.exe` True, `pypyw.exe` False]. [designed: T340] PySide6 Addons stays: the title tune
(#1057, T319) plays through `PySide6.QtMultimedia`, which only Addons ships; dropping it is the owner's choice.

What is proved here is the build's inputs and the ZIP's check; that the trimmed folder starts, plays a round and answers
over `pypyw.exe`'s pipes is the packaged smoke on the hosted Windows runner (.github/workflows/package.yml)."""
import ast
import importlib.metadata as metadata
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

from goal2.tests import requires
from goal2.tests.test_package_t147 import Inputs, bp, goal2_launch

requires.require(modules=("PySide6",))

ROOT = Path(__file__).resolve().parents[2]
PORTABLE = ROOT / "tools" / "portable"


def release_names():
    manifest = json.loads(bp.MANIFEST.read_text())
    return {l.split("==")[0] for l in bp.requirements_hashed(bp.PORTABLE / manifest["wheels"]["requirements"])}


def imported_pyside6_modules():
    """Every `PySide6.QtX` the shipped code (goal2/, tests excluded) imports, at import time or lazily."""
    found = set()
    for path in sorted((ROOT / "goal2").rglob("*.py")):
        if "tests" in path.relative_to(ROOT / "goal2").parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            found.update(n.split(".")[1] for n in names if n.startswith("PySide6.") and n.count(".") >= 1)
    return found


def providers():
    """PySide6 module -> the requirement name of the installed distribution that ships it (`PySide6/<module>.*`)."""
    out = {}
    for dist in metadata.distributions():
        name = re.sub(r"[-_.]+", "-", dist.metadata["Name"] or "").lower()
        if not name.startswith("pyside6"):
            continue
        for f in dist.files or []:
            if len(f.parts) == 2 and f.parts[0] == "PySide6" and f.name.endswith((".so", ".pyd")):
                out[f.name.split(".")[0]] = name
    return out


class Requirements(unittest.TestCase):
    def test_the_release_set_has_no_pygame_ce_no_webengine_no_pdf_and_no_unicorn(self):
        names = release_names()
        for gone in ("pygame-ce", "pyside6-webengine", "pyside6-pdf", "unicorn"):
            self.assertNotIn(gone, names)
        self.assertLessEqual({"pyside6", "pyside6-essentials", "pyside6-addons", "shiboken6"}, names)

    def test_every_pyside6_module_the_code_imports_has_its_wheel_and_every_pyside6_wheel_is_needed(self):
        """The set is derived, not listed: a module the shipped code imports must come from a wheel in the release
        set, and a PySide6 wheel in it that ships no imported module is a size the player pays for nothing."""
        imported, provided, names = imported_pyside6_modules(), providers(), release_names()
        self.assertLessEqual({"QtCore", "QtGui", "QtWidgets", "QtMultimedia"}, imported)
        self.assertEqual(sorted(imported - set(provided)), [], "installed PySide6 distributions ship every module used")
        needed = {provided[m] for m in imported}
        self.assertLessEqual(needed, names, "a module the code imports has no wheel in the release set")
        content = {n for n in names if n.startswith("pyside6-")}
        self.assertEqual(sorted(content - needed), [], "a PySide6 wheel in the release set that nothing imports")

    def test_the_development_set_adds_pygame_ce_and_unicorn_and_is_pinned(self):
        manifest = json.loads(bp.MANIFEST.read_text())
        lines = bp.requirements_hashed(PORTABLE / manifest["wheels"]["development_requirements"])
        self.assertEqual([l.split("==")[0] for l in lines], ["pygame-ce", "unicorn"])
        self.assertFalse({"pygame-ce", "unicorn"} & release_names())


class Build(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2 t340 "))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def requirements_calls(self, inputs):
        return [c[c.index("-r") + 1] for c in inputs.pip.calls if "-r" in c]

    def test_a_release_build_installs_the_release_set_only(self):
        inputs = Inputs(self.tmp)
        folder, _, _ = inputs.build()
        self.assertEqual(self.requirements_calls(inputs), [str(inputs.requirements)])
        record = json.loads((folder / bp.RECORD).read_text())
        self.assertEqual(record["build"], "release")
        self.assertFalse([l for l in record["requirements"] if l.startswith("pygame-ce")])

    def test_a_development_build_adds_the_development_set_after_the_release_set(self):
        inputs = Inputs(self.tmp)
        folder, archive, _ = bp.build(inputs.out, inputs.wheel, inputs.downloads, inputs.manifest, run=inputs.pip,
                                      python="host-python", name="goal2-0.1.0-win64", development=True)
        self.assertEqual(self.requirements_calls(inputs),
                         [str(inputs.requirements), str(inputs.development_requirements)])
        site = str(folder / "python/Lib/site-packages")
        for call in inputs.pip.calls[:2]:
            self.assertEqual(call[call.index("--target") + 1], site)
            for flag in ("--require-hashes", "--no-deps", "--only-binary"):
                self.assertIn(flag, call)
        record = json.loads((folder / bp.RECORD).read_text())
        self.assertTrue([l for l in record["requirements"] if l.startswith("pygame-ce")])
        self.assertEqual(bp.check_zip(archive)["build"], "development")

    def test_an_unpinned_development_requirement_is_refused_too(self):
        inputs = Inputs(self.tmp)
        inputs.development_requirements.write_text("pygame-ce==2.5.8\n")
        with self.assertRaisesRegex(bp.BuildError, "not pinned by version and SHA-256"):
            bp.build(inputs.out, inputs.wheel, inputs.downloads, inputs.manifest, run=inputs.pip,
                     python="host-python", name="goal2-0.1.0-win64", development=True)


def zip_with(archive, extra, out):
    """`archive` with `extra` (relative path -> bytes) added to the folder and to its record, as third-party files."""
    with zipfile.ZipFile(archive) as src, zipfile.ZipFile(out, "w") as dst:
        top = next(n for n in src.namelist()).split("/", 1)[0]
        for info in src.infolist():
            data = src.read(info)
            if info.filename.endswith("/" + bp.RECORD):
                record = json.loads(data)
                record["files"].update({rel: "wheels" for rel in extra})
                data = json.dumps(record).encode()
            dst.writestr(info, data)
        for rel, data in extra.items():
            dst.writestr(f"{top}/{rel}", data)
    return out


SITE = "python/Lib/site-packages/"


class ZipCheck(unittest.TestCase):
    """check-zip's own look at what a ZIP of each kind holds, by the wheels' own distribution folders and by the files
    that only that wheel ships (a name pattern would hit Qt's designer and webview plugins, which Essentials and Addons
    ship: `plugins/designer/qwebengineview.dll`, `plugins/webview/qtwebview_webengine.dll`)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2 t340 "))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def build(self, development=False):
        where = self.tmp / ("dev" if development else "rel")
        where.mkdir()
        inputs = Inputs(where)
        return bp.build(inputs.out, inputs.wheel, inputs.downloads, inputs.manifest, run=inputs.pip,
                        python="host-python", name="goal2-0.1.0-win64", development=development)[1]

    def test_a_release_zip_with_a_trimmed_wheel_is_refused(self):
        archive = self.build()
        for rel in (SITE + "pygame/__init__.py", SITE + "pygame_ce-2.5.8.dist-info/METADATA",
                    SITE + "PySide6/Qt6WebEngineCore.dll", SITE + "PySide6/QtWebEngineProcess.exe",
                    SITE + "pyside6_webengine-6.12.0.140.dist-info/METADATA", SITE + "PySide6/Qt6Pdf.dll",
                    SITE + "pyside6_pdf-6.12.0.140.dist-info/METADATA",
                    SITE + "unicorn/__init__.py", SITE + "unicorn-2.1.4.dist-info/METADATA"):    # [designed: T347]
            with self.subTest(file=rel):
                tampered = zip_with(archive, {rel: b"x"}, self.tmp / "tampered.zip")
                with self.assertRaisesRegex(bp.BuildError, r"release ZIP holds .*" + re.escape(rel)):
                    bp.check_zip(tampered)

    def test_the_files_qt_ships_in_the_kept_wheels_are_not_taken_for_a_trimmed_one(self):
        archive = self.build()
        kept = {SITE + "PySide6/plugins/designer/qwebengineview.dll": b"d", SITE + "PySide6/plugins/webview/qtwebview_webengine.dll": b"w",
                SITE + "PySide6/QtMultimedia.pyd": b"m", SITE + "PySide6/Qt6Multimedia.dll": b"m",
                SITE + "pyside6_addons-6.12.0.dist-info/METADATA": b"a"}
        self.assertEqual(bp.check_zip(zip_with(archive, kept, self.tmp / "kept.zip"))["build"], "release")

    def test_a_development_zip_may_hold_pygame_ce_but_still_not_webengine_or_pdf(self):
        archive = self.build(development=True)
        pygame = {SITE + "pygame/__init__.py": b"x", SITE + "pygame_ce-2.5.8.dist-info/METADATA": b"x",
                  SITE + "unicorn/__init__.py": b"x", SITE + "unicorn-2.1.4.dist-info/METADATA": b"x"}      # [designed: T347]
        self.assertEqual(bp.check_zip(zip_with(archive, pygame, self.tmp / "dev.zip"))["build"], "development")
        for rel in (SITE + "PySide6/Qt6WebEngineCore.dll", SITE + "PySide6/Qt6Pdf.dll"):
            with self.subTest(file=rel):
                with self.assertRaisesRegex(bp.BuildError, r"ZIP holds .*" + re.escape(rel)):
                    bp.check_zip(zip_with(archive, {rel: b"x"}, self.tmp / "bad.zip"))


class Engine(unittest.TestCase):
    def test_the_launcher_gives_the_workers_pypyw_exe(self):
        self.assertEqual(goal2_launch.ENGINE, ("pypy", "pypyw.exe"))
        env = goal2_launch.environment(Path("root"), {})
        self.assertEqual(Path(env["GOAL2_ENGINE_PYTHON"]).name, "pypyw.exe")

    def test_the_smoke_expects_the_worker_to_be_pypyw_exe(self):
        for name in ("smoke_match.py", "smoke_window.py"):
            text = (PORTABLE / name).read_text(encoding="utf-8")
            self.assertIn('"pypyw.exe"', text, name)
            self.assertNotIn('"pypy.exe"', text, name)

    def test_the_smoke_asks_pypyw_exe_over_pipes_and_imports_qtmultimedia_from_the_package(self):
        text = (PORTABLE / "smoke.py").read_text(encoding="utf-8")
        for needle in ('"pypyw_pipes"', '"qt_multimedia"', "PySide6.QtMultimedia"):
            self.assertIn(needle, text)


class ShippedCodeNeedsNoTrimmedWheel(unittest.TestCase):
    """A guard, not a before/after: every module of the new window and the game layer imports with pygame, QtWebEngine
    and QtPdf unavailable (a lazy import inside a function is the AST test's, above)."""

    def test_the_new_window_and_the_game_layer_do_not_reach_for_unicorn_but_the_engines_guarded_import(self):
        """[designed: T347] The release ZIP does not carry unicorn. Importing every module of `goal2.ui` and `goal2.game`
        with it unavailable asks for it from one place only, `original_match/machine.py`, whose import is guarded (the kit
        imports without it, a match needs it): an unguarded `import unicorn` anywhere else in them would fail here."""
        code = textwrap.dedent("""
            import importlib, pkgutil, sys
            asked = set()
            class Blocker:
                def find_spec(self, name, path=None, target=None):
                    if name == "unicorn" or name.startswith("unicorn."):
                        frame = sys._getframe(1)       # the importer: the first frame outside the import machinery
                        while frame.f_globals.get("__name__", "").startswith(("importlib", "_frozen_importlib")):
                            frame = frame.f_back
                        asked.add(frame.f_globals.get("__name__") or "?")
                        raise ImportError(f"{name} is not in the release ZIP")
            sys.meta_path.insert(0, Blocker())
            done = 0
            for root in ("goal2.ui", "goal2.game"):
                package = importlib.import_module(root)
                for info in pkgutil.walk_packages(package.__path__, root + "."):
                    if info.name.rsplit(".", 1)[-1] == "__main__":
                        continue
                    importlib.import_module(info.name)
                    done += 1
            print("imported", done, "asked-by", sorted(asked))
        """)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(ROOT))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=tempfile.gettempdir(),
                           env=env, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertRegex(r.stdout, r"imported \d{2,}")
        asked = r.stdout.split("asked-by", 1)[1].strip()
        self.assertEqual(asked, "['goal2.engine.original_match.machine']")

    def test_the_new_window_and_the_game_layer_import_without_them(self):
        code = textwrap.dedent("""
            import importlib, pkgutil, sys
            BLOCKED = ("pygame", "PySide6.QtWebEngine", "PySide6.QtPdf")
            class Blocker:
                def find_spec(self, name, path=None, target=None):
                    if name == BLOCKED[0] or name.startswith(BLOCKED[0] + ".") or name.startswith(BLOCKED[1:]):
                        raise ImportError(f"{name} is not in the release ZIP")
            sys.meta_path.insert(0, Blocker())
            done = 0
            for root in ("goal2.ui", "goal2.game"):
                package = importlib.import_module(root)
                for info in pkgutil.walk_packages(package.__path__, root + "."):
                    if info.name.rsplit(".", 1)[-1] == "__main__":
                        continue
                    importlib.import_module(info.name)
                    done += 1
            assert not [m for m in sys.modules if m == "pygame" or m.startswith("PySide6.QtWebEngine")], "imported"
            print("imported", done)
        """)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(ROOT))
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=tempfile.gettempdir(),
                           env=env, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        self.assertRegex(r.stdout, r"imported \d{2,}")


if __name__ == "__main__":
    unittest.main()
