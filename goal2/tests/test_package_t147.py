"""[designed: owner, 2026-11-02, T147] The portable Windows build (tools/build_portable.py, tools/portable/).

From given inputs (fake interpreter archives served by file:// URLs, a fake goal2 wheel, pip replaced by a fake that
unpacks what it is asked to install) the build lays out `python/`, `pypy/` and the launcher, records where every file
came from and zips it; it refuses a download whose SHA-256 differs from the manifest, an unhashed requirement and an
original-game file; the launcher gives the workers the bundled PyPy and passes its arguments through, and
goal2.cmd starts the new window (T169, which made it the default on 2026-12-13); goal2-desktop.cmd starts the
superseded desktop with the same environment. [designed: T225] The release build ships goal2.cmd and the player's
README only, check-zip refuses goal2-desktop.cmd in it, and only a development build has goal2-desktop.cmd. The real build and its packaged smoke run on Windows in
.github/workflows/package.yml; `CorePath` runs the smoke's player path (tools/portable/smoke_core.py) from the source
tree under GOAL2_SLOW=1."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from goal2.tests import requires

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "portable"))
import build_portable as bp  # noqa: E402
import goal2_launch  # noqa: E402

PTH = "python313.zip\r\n.\r\n\r\n# Uncomment to run site.main() automatically\r\n#import site\r\n"
PREFIX = "pypy3.11-v7.3.23-win64/"


def write_zip(path, members):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


class FakePip:
    """pip's stand-in: the hash-pinned wheels become a few PySide6-like files (an .exe and a .dat among them, as Qt's
    are) and a console-script launcher; a wheel path is unpacked, with goal2's own console-script .exe beside it."""

    def __init__(self):
        self.calls = []

    def __call__(self, argv, check=False):
        self.calls.append(argv)
        target = Path(argv[argv.index("--target") + 1])
        target.mkdir(parents=True, exist_ok=True)
        if "-r" in argv:
            for rel, data in {"PySide6/Qt6Core.dll": b"qt", "PySide6/designer.exe": b"tool",
                              "PySide6/resources/icudtl.dat": b"icu", "Scripts/pyside6-designer.exe": b"x"}.items():
                (target / rel).parent.mkdir(parents=True, exist_ok=True)
                (target / rel).write_bytes(data)
        else:
            with zipfile.ZipFile(argv[-2] if argv[-1] == "--no-compile" else argv[-1]) as zf:
                zf.extractall(target)
            (target / "Scripts").mkdir(exist_ok=True)
            (target / "Scripts" / "goal2.exe").write_bytes(b"launcher")
        return subprocess.CompletedProcess(argv, 0)


class Inputs:
    """A manifest, its archives and requirements, and a goal2 wheel, in a temporary folder."""

    def __init__(self, tmp: Path, wheel_extra=None, tamper=None):
        self.tmp = tmp
        src = tmp / "src"
        src.mkdir()
        cpython = write_zip(src / "python-3.13.17-embed-amd64.zip", {
            "python.exe": b"MZ cpython", "pythonw.exe": b"MZ cpythonw", "python313.dll": b"dll",
            "vcruntime140.dll": b"vc", "vcruntime140_1.dll": b"vc1", "python313.zip": b"stdlib", "python313._pth": PTH})
        pypy = write_zip(src / "pypy3.11-v7.3.23-win64.zip", {
            PREFIX + "pypy.exe": b"MZ pypy", PREFIX + "pypyw.exe": b"MZ pypyw", PREFIX + "libpypy3.11-c.dll": b"lib",
            PREFIX + "Lib/os.py": b"", PREFIX + "Lib/site-packages/README.txt": b"site"})
        members = {"goal2/__init__.py": b"", "goal2/desktop/__main__.py": b"",
                   "goal2-0.1.0.dist-info/METADATA": b"Name: goal2\n"}
        members.update(wheel_extra or {})
        self.wheel = write_zip(tmp / "goal2-0.1.0-py3-none-any.whl", members)
        self.requirements = src / "requirements-win64.txt"
        self.requirements.write_text("# pinned\nshiboken6==6.12.0 --hash=sha256:" + "a" * 64 + "\n")
        self.development_requirements = src / "requirements-win64-development.txt"       # [designed: T340]
        self.development_requirements.write_text("# a development build's\npygame-ce==2.5.8 --hash=sha256:" + "b" * 64 + "\n")
        manifest = {"cpython": {"version": "3.13.17", "url": cpython.as_uri(), "strip": "",
                                "sha256": hashlib.sha256(cpython.read_bytes()).hexdigest()},
                    "pypy": {"version": "7.3.23", "url": pypy.as_uri(), "strip": PREFIX,
                             "sha256": hashlib.sha256(pypy.read_bytes()).hexdigest()},
                    "wheels": {"requirements": self.requirements.name,
                               "development_requirements": self.development_requirements.name, "platform": "win_amd64",
                               "python_version": "3.13", "implementation": "cp", "abi": "cp313"}}
        if tamper:
            manifest[tamper]["sha256"] = "0" * 64
        self.manifest = src / "manifest.json"
        self.manifest.write_text(json.dumps(manifest))
        self.downloads, self.out = tmp / "downloads", tmp / "out"
        self.pip = FakePip()

    def build(self, **options):
        return bp.build(self.out, self.wheel, self.downloads, self.manifest, run=self.pip, python="host-python",
                        name="goal2-0.1.0-win64", **options)


class Layout(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2 t147 "))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def test_optional_rust_dll_and_build_record_are_packaged_together(self):
        inputs = Inputs(self.tmp)
        dll = self.tmp / "goal2_kit.dll"
        dll.write_bytes(b"test DLL")
        manifest = dll.with_suffix(".json")
        manifest.write_text(json.dumps({"sha256": hashlib.sha256(dll.read_bytes()).hexdigest()}))
        folder, archive, _ = inputs.build(rust_kit=dll)
        with zipfile.ZipFile(archive) as zipped:
            for artifact in (dll, manifest):
                self.assertEqual(zipped.read(f"{folder.name}/rust/{artifact.name}"), artifact.read_bytes())
        self.assertEqual(bp.check_folder(folder)["files"]["rust/goal2_kit.dll"], "goal2rust")
        bp.check_zip(archive)
        dll.write_bytes(b"mismatched DLL")
        with self.assertRaisesRegex(bp.BuildError, "differs from its build record"):
            inputs.build(rust_kit=dll)

    def test_the_build_lays_out_python_pypy_and_the_launcher_and_zips_them(self):
        inputs = Inputs(self.tmp)
        folder, archive, stats = inputs.build()
        self.assertEqual(folder, inputs.out / "goal2-0.1.0-win64")
        for rel in ("python/python.exe", "python/pythonw.exe", "python/Lib/site-packages/goal2/__init__.py",
                    "python/Lib/site-packages/PySide6/Qt6Core.dll", "pypy/pypy.exe", "pypy/Lib/os.py",
                    "pypy/Lib/site-packages/goal2/__init__.py", "pypy/vcruntime140.dll", "pypy/vcruntime140_1.dll",
                    "goal2.cmd", "goal2_launch.py", "README.txt", bp.RECORD):
            self.assertTrue((folder / rel).is_file(), rel)
        # [designed: T225] the release build: no development launcher; the README with Windows line ends
        self.assertFalse((folder / "goal2-desktop.cmd").exists())
        readme = (folder / "README.txt").read_bytes()
        self.assertEqual(readme, (ROOT / "tools/portable/README.txt").read_text(encoding="utf-8")
                         .replace("\n", "\r\n").encode("utf-8"))
        # the archive prefix is stripped; PyPy gets goal2 only, never the UI's wheels; no console-script launchers
        self.assertFalse((folder / "pypy" / PREFIX).exists())
        self.assertFalse((folder / "pypy/Lib/site-packages/PySide6").exists())
        for target in ("python/Lib/site-packages", "pypy/Lib/site-packages"):
            self.assertFalse((folder / target / "Scripts").exists(), target)
        # the embeddable CPython reaches its site-packages
        self.assertEqual((folder / "python/python313._pth").read_bytes(),
                         b"python313.zip\r\n.\r\nLib\\site-packages\r\nimport site\r\n")
        self.assertIn(b"\r\n", (folder / "goal2.cmd").read_bytes())
        self.assertNotIn(b"\n", (folder / "goal2.cmd").read_bytes().replace(b"\r\n", b""))
        # pip: the wheels hash-checked for the bundled CPython, goal2's wheel into both interpreters
        wheels, ui, engine = inputs.pip.calls
        site = str(folder / "python/Lib/site-packages")
        self.assertEqual(wheels[wheels.index("--target") + 1], site)
        for flag in ("--require-hashes", "--no-deps", "--only-binary"):
            self.assertIn(flag, wheels)
        self.assertEqual(wheels[wheels.index("--platform") + 1], "win_amd64")
        self.assertEqual(wheels[wheels.index("--abi") + 1], "cp313")
        self.assertEqual(wheels[wheels.index("-r") + 1], str(inputs.requirements))
        self.assertEqual(ui[ui.index("--target") + 1], site)
        self.assertIn(str(inputs.wheel), ui)
        self.assertEqual("--no-compile" in ui, sys.version_info[:2] != (3, 13))     # .pyc only for its own version
        self.assertEqual(engine[engine.index("--target") + 1], str(folder / "pypy/Lib/site-packages"))
        self.assertIn("--no-compile", engine)
        # the record: every file and its source
        record = json.loads((folder / bp.RECORD).read_text())
        self.assertEqual(set(record["files"]), bp.files_of(folder) - {bp.RECORD})
        self.assertEqual(record["files"]["python/python.exe"], "cpython")
        self.assertEqual(record["files"]["pypy/pypy.exe"], "pypy")
        self.assertEqual(record["files"]["pypy/vcruntime140.dll"], "cpython")
        self.assertEqual(record["files"]["python/Lib/site-packages/PySide6/designer.exe"], "wheels")
        self.assertEqual(record["files"]["pypy/Lib/site-packages/goal2/__init__.py"], "goal2")
        self.assertEqual(record["files"]["goal2.cmd"], "launcher")
        self.assertEqual(record["files"]["README.txt"], "readme")
        self.assertEqual(record["build"], "release")
        # the ZIP: one folder, the same files, and its own check passes
        with zipfile.ZipFile(archive) as zf:
            names = {n for n in zf.namelist() if not n.endswith("/")}
        self.assertEqual(names, {f"goal2-0.1.0-win64/{r}" for r in bp.files_of(folder)})
        self.assertEqual(bp.check_zip(archive)["entries"], len(names))
        self.assertEqual((stats["zip_bytes"], stats["files"]), (archive.stat().st_size, len(names)))
        # the downloads were fetched from the manifest's URLs and kept
        self.assertEqual(sorted(p.name for p in inputs.downloads.iterdir()),
                         ["pypy3.11-v7.3.23-win64.zip", "python-3.13.17-embed-amd64.zip"])

    def test_a_download_whose_sha256_differs_from_the_manifest_is_refused(self):
        for which in ("cpython", "pypy"):
            with self.subTest(download=which):
                (self.tmp / which).mkdir()
                inputs = Inputs(self.tmp / which, tamper=which)
                with self.assertRaisesRegex(bp.BuildError, "is not the manifest's .*; refused"):
                    inputs.build()
                self.assertFalse(any(inputs.downloads.glob(f"{'pypy' if which == 'pypy' else 'python'}*.zip")))
                self.assertEqual(inputs.pip.calls, [])
                self.assertFalse((inputs.out / "goal2-0.1.0-win64.zip").exists())

    def test_a_cached_download_that_was_changed_is_refused(self):
        inputs = Inputs(self.tmp)
        inputs.downloads.mkdir()
        (inputs.downloads / "python-3.13.17-embed-amd64.zip").write_bytes(b"not the pinned file")
        with self.assertRaisesRegex(bp.BuildError, "python-3.13.17-embed-amd64.zip: SHA-256 .* refused"):
            inputs.build()
        self.assertFalse((inputs.downloads / "python-3.13.17-embed-amd64.zip").exists())

    def test_a_requirement_without_version_and_sha256_is_refused(self):
        inputs = Inputs(self.tmp)
        for line in ("shiboken6==6.12.0", "shiboken6 --hash=sha256:" + "a" * 64):
            with self.subTest(line=line):
                inputs.requirements.write_text(line + "\n")
                with self.assertRaisesRegex(bp.BuildError, "not pinned by version and SHA-256"):
                    inputs.build()

    def test_the_real_manifest_pins_every_download(self):
        manifest = json.loads(bp.MANIFEST.read_text())
        for key in ("cpython", "pypy"):
            self.assertRegex(manifest[key]["sha256"], r"^[0-9a-f]{64}$")
            self.assertIn(manifest[key]["version"].split()[0], manifest[key]["url"])
        self.assertTrue(manifest["cpython"]["url"].endswith("-embed-amd64.zip"))
        self.assertIn("pypy3.11-", manifest["pypy"]["url"])
        lines = bp.requirements_hashed(bp.PORTABLE / manifest["wheels"]["requirements"])
        names = {l.split("==")[0] for l in lines}
        self.assertLessEqual({"pyside6"}, names)
        self.assertNotIn("pygame-ce", names)          # [designed: T340] a development build's only
        self.assertNotIn("unicorn", names)            # [designed: T347] likewise
        development = bp.requirements_hashed(bp.PORTABLE / manifest["wheels"]["development_requirements"])
        self.assertEqual({l.split("==")[0] for l in development}, {"pygame-ce", "unicorn"})


class Originals(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2 t147 "))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def test_an_original_game_file_in_the_folder_is_refused(self):
        for name in ("goal2/GOAL.DAT", "goal2/data/GOAL.EXE", "goal2/x.sav", "goal2/y.g2save", "goal2/z.bat"):
            with self.subTest(file=name):
                (self.tmp / name.replace("/", "_")).mkdir()
                inputs = Inputs(self.tmp / name.replace("/", "_"), wheel_extra={name: b"original bytes"})
                with self.assertRaisesRegex(bp.BuildError, r"original-game file type .*" + Path(name).name + r" \(from goal2\)"):
                    inputs.build()
                self.assertFalse((inputs.out / "goal2-0.1.0-win64.zip").exists())

    def test_the_zip_check_refuses_an_unrecorded_file_and_an_original_s_bytes(self):
        inputs = Inputs(self.tmp)
        _, archive, _ = inputs.build()
        originals = self.tmp / "cache"
        originals.mkdir()
        (originals / "GOAL.EXE").write_bytes(b"MZ pypy")              # the bytes of an entry, under an original's name
        with self.assertRaisesRegex(bp.BuildError, "pypy/pypy.exe is the original-game file .*GOAL.EXE"):
            bp.check_zip(archive, originals)
        (originals / "GOAL.EXE").write_bytes(b"the original game")
        self.assertEqual(bp.check_zip(archive, originals)["originals_compared"], 1)
        with zipfile.ZipFile(archive, "a") as zf:
            zf.writestr("goal2-0.1.0-win64/GOAL.DAT", b"slipped in")
        with self.assertRaisesRegex(bp.BuildError, r"entries outside the record: \['GOAL.DAT'\]"):
            bp.check_zip(archive)

    def test_the_zip_check_needs_originals_to_compare_with(self):
        inputs = Inputs(self.tmp)
        _, archive, _ = inputs.build()
        (self.tmp / "empty").mkdir()
        with self.assertRaisesRegex(bp.BuildError, "no original-game file under"):
            bp.check_zip(archive, self.tmp / "empty")


class Launcher(unittest.TestCase):
    def test_prefers_the_bundled_rust_kit_and_respects_overrides(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertNotIn("GOAL2_RUST_LIBRARY", goal2_launch.environment(root, {}))
            library = root / "rust" / "goal2_kit.dll"
            library.parent.mkdir()
            library.touch()
            self.assertEqual(goal2_launch.environment(root, {})["GOAL2_RUST_LIBRARY"], str(library))
            self.assertEqual(goal2_launch.environment(root, {"GOAL2_RUST_LIBRARY": ""})["GOAL2_RUST_LIBRARY"], "")
            self.assertEqual(goal2_launch.environment(root, {"goal2_rust_library": "other.dll"}),
                             {"goal2_rust_library": "other.dll", "GOAL2_ENGINE_PYTHON": str(root / "pypy" / "pypyw.exe"),
                              "PYTHONSAFEPATH": "1", "PYTHONNOUSERSITE": "1"})

    def test_it_gives_the_workers_the_bundled_pypy_and_passes_its_arguments_through(self):
        root = Path(tempfile.gettempdir()) / "goal2 portable ä"
        seen = {}

        def run(module, run_name, alter_sys):
            seen.update(module=module, run_name=run_name, argv=list(sys.argv), env=dict(os.environ))
        with patch.dict(os.environ, {"PYTHONPATH": "elsewhere", "PYTHONHOME": "x", "KEEP": "1"}), \
                patch.object(sys, "argv", ["goal2_launch.py"]):
            goal2_launch.main(["--data", "my data/GOAL.DAT", "--help"], root=root, run=run)
        self.assertEqual((seen["module"], seen["run_name"]), ("goal2.ui", "__main__"))
        self.assertEqual(seen["argv"][1:], ["--data", "my data/GOAL.DAT", "--help"])
        env = seen["env"]
        self.assertEqual(env["GOAL2_ENGINE_PYTHON"], str(root / "pypy" / "pypyw.exe"))
        self.assertEqual((env["PYTHONSAFEPATH"], env["PYTHONNOUSERSITE"], env["KEEP"]), ("1", "1", "1"))
        self.assertNotIn("PYTHONPATH", env)
        self.assertNotIn("PYTHONHOME", env)

    def test_its_own_folder_is_the_root(self):
        seen = {}
        with patch.dict(os.environ, {}), patch.object(sys, "argv", ["goal2_launch.py", "--x"]):
            goal2_launch.main(run=lambda *a, **k: seen.update(env=os.environ["GOAL2_ENGINE_PYTHON"], argv=sys.argv[1:]))
        self.assertEqual(seen, {"env": str(Path(goal2_launch.__file__).resolve().parent / "pypy" / "pypyw.exe"),
                                "argv": ["--x"]})

    def test_it_runs_the_new_window_with_the_arguments(self):
        # [designed: T169, 2026-12-13] the default is the new window, whose files are GOAL.DAT alone
        r = subprocess.run([sys.executable, str(ROOT / "tools/portable/goal2_launch.py"), "--help"],
                           capture_output=True, text=True, cwd=tempfile.gettempdir(),
                           env=dict(os.environ, PYTHONPATH=str(ROOT)), timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("goal2's new window", r.stdout)
        self.assertIn("--data-root", r.stdout)

    def test_the_cmd_starts_the_launcher_under_pythonw_with_every_argument(self):
        text = (ROOT / "tools/portable/goal2.cmd").read_text()
        self.assertIn('"%~dp0python\\pythonw.exe" "%~dp0goal2_launch.py" %*\n', text)
        self.assertIn("exit /b %ERRORLEVEL%", text)


def cmd_arguments(name):
    """The launcher's own arguments in a tools/portable/*.cmd: what its pythonw.exe line passes to goal2_launch.py
    before the player's (%*)."""
    lines = [l for l in (ROOT / "tools/portable" / name).read_text().splitlines() if l.startswith('"%~dp0python')]
    assert len(lines) == 1, lines
    head, sep, rest = lines[0].partition('"%~dp0goal2_launch.py"')
    assert head == '"%~dp0python\\pythonw.exe" ' and sep and rest.endswith(" %*"), lines[0]
    return rest[:-len(" %*")].split()


class DesktopLauncher(unittest.TestCase):
    """[designed: owner, 2026-11-03, T169; 2026-12-13] goal2-desktop.cmd: the superseded desktop (goal2.desktop) beside
    goal2.cmd, which starts the new window (goal2.ui); the same environment from the same goal2_launch.py."""

    def launch(self, args, env):
        seen = {}

        def run(module, run_name, alter_sys):
            seen.update(module=module, run_name=run_name, argv=list(sys.argv), env=dict(os.environ))
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["goal2_launch.py"]):
            goal2_launch.main(args, root=Path(tempfile.gettempdir()) / "goal2 portable ä", run=run)
        return seen

    def test_the_desktop_cmd_starts_the_launcher_under_pythonw_with_window_desktop_and_every_argument(self):
        text = (ROOT / "tools/portable/goal2-desktop.cmd").read_text()
        self.assertIn('"%~dp0python\\pythonw.exe" "%~dp0goal2_launch.py" --window desktop %*\n', text)
        self.assertIn("exit /b %ERRORLEVEL%", text)
        self.assertEqual(cmd_arguments("goal2-desktop.cmd"), ["--window", "desktop"])
        self.assertEqual(cmd_arguments("goal2.cmd"), [])

    def test_goal2_cmd_starts_the_new_window_and_the_desktop_cmd_the_desktop(self):
        for cmd, module in (("goal2-desktop.cmd", "goal2.desktop"), ("goal2.cmd", "goal2.ui")):
            with self.subTest(cmd=cmd):
                seen = self.launch(cmd_arguments(cmd) + ["--data-root", "my data ä", "--help"], {})
                self.assertEqual((seen["module"], seen["run_name"]), (module, "__main__"))
                self.assertEqual(seen["argv"], [module, "--data-root", "my data ä", "--help"])

    def test_its_environment_is_goal2_cmd_s(self):
        outside = {"PYTHONPATH": "elsewhere", "PYTHONHOME": "x", "PYTHONSTARTUP": "s.py", "KEEP": "1", "PATH": "p"}
        old, new = (self.launch(cmd_arguments(cmd), outside)["env"] for cmd in ("goal2-desktop.cmd", "goal2.cmd"))
        self.assertEqual(new, old)
        self.assertEqual(new["GOAL2_ENGINE_PYTHON"],
                         str(Path(tempfile.gettempdir()) / "goal2 portable ä" / "pypy" / "pypyw.exe"))
        self.assertEqual((new["PYTHONSAFEPATH"], new["PYTHONNOUSERSITE"], new["KEEP"]), ("1", "1", "1"))
        for dropped in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"):
            self.assertNotIn(dropped, new)

    def test_a_window_it_does_not_know_is_refused(self):
        for args in (["--window"], ["--window", "old"]):
            with self.subTest(args=args), self.assertRaisesRegex(SystemExit, "--window takes one of desktop, new"):
                self.launch(args, {})

    def test_it_runs_the_desktop_with_the_arguments(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools/portable/goal2_launch.py"), "--window", "desktop", "--help"],
                           capture_output=True, text=True, cwd=tempfile.gettempdir(),
                           env=dict(os.environ, PYTHONPATH=str(ROOT)), timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("goal2 desktop country management", r.stdout)
        self.assertIn("--core-boot", r.stdout)

    def test_it_is_in_a_development_build_s_launchers_record_and_zip(self):
        # [designed: T225] only a development build has it; the release build has goal2.cmd only
        self.assertNotIn("goal2-desktop.cmd", bp.LAUNCHER)
        self.assertIn("goal2-desktop.cmd", bp.DEVELOPMENT_LAUNCHER)
        tmp = Path(tempfile.mkdtemp(prefix="goal2 t169 "))
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        inputs = Inputs(tmp)
        folder, archive, _ = bp.build(inputs.out, inputs.wheel, inputs.downloads, inputs.manifest, run=inputs.pip,
                                      python="host-python", name="goal2-0.1.0-win64", development=True)
        data = (folder / "goal2-desktop.cmd").read_bytes()
        self.assertEqual(data, (ROOT / "tools/portable/goal2-desktop.cmd").read_text().replace("\n", "\r\n").encode())
        record = json.loads((folder / bp.RECORD).read_text())
        self.assertEqual(record["files"]["goal2-desktop.cmd"], "launcher")
        self.assertEqual(record["files"]["goal2.cmd"], "launcher")
        self.assertEqual(record["build"], "development")
        with zipfile.ZipFile(archive) as zf:
            self.assertEqual(zf.read("goal2-0.1.0-win64/goal2-desktop.cmd"), data)
        self.assertEqual(bp.check_zip(archive)["build"], "development")


class Release(unittest.TestCase):
    """[designed: main session, 2026-11-13, T225; #705] v0.1's ZIP: goal2.cmd only, the player's README, its file list."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="goal2 t225 "))
        self.addCleanup(__import__("shutil").rmtree, self.tmp, True)

    def test_the_release_zip_has_goal2_cmd_only_and_its_check_says_so(self):
        _, archive, _ = Inputs(self.tmp).build()
        summary = bp.check_zip(archive)
        self.assertEqual(summary["build"], "release")
        self.assertEqual(summary["top_level"], ["README.txt", "goal2.cmd", "goal2_launch.py"])
        listed = bp.zip_list(archive)
        self.assertEqual(len(listed), summary["entries"])
        self.assertFalse([line for line in listed if line.endswith("/goal2-desktop.cmd")])
        self.assertTrue([line for line in listed if line.endswith(" goal2-0.1.0-win64/goal2.cmd")])

    def test_check_zip_refuses_the_development_launcher_in_a_release_zip(self):
        _, archive, _ = Inputs(self.tmp).build()
        tampered = self.tmp / "tampered.zip"
        with zipfile.ZipFile(archive) as src, zipfile.ZipFile(tampered, "w") as dst:
            for info in src.infolist():
                data = src.read(info)
                if info.filename.endswith("/" + bp.RECORD):
                    record = json.loads(data)
                    record["files"]["goal2-desktop.cmd"] = "launcher"
                    data = json.dumps(record).encode()
                dst.writestr(info, data)
            dst.writestr("goal2-0.1.0-win64/goal2-desktop.cmd", b"@echo off\r\n")
        with self.assertRaisesRegex(bp.BuildError, "release ZIP holds the development launcher goal2-desktop.cmd"):
            bp.check_zip(tampered)

    def test_check_zip_writes_the_file_list(self):
        _, archive, _ = Inputs(self.tmp).build()
        listing = self.tmp / "zip-files.txt"
        self.assertEqual(bp.main(["check-zip", str(archive), "--list", str(listing)]), 0)
        self.assertEqual(listing.read_text(encoding="utf-8").splitlines(), bp.zip_list(archive))

    def test_the_readme_says_what_the_player_needs_where_it_goes_and_the_limits(self):
        from goal2.desktop import data_setup
        text = (ROOT / "tools/portable/README.txt").read_text(encoding="utf-8")
        self.assertIn(f"goal2 {bp.version()} for Windows", text)
        # [designed: T169, 2026-12-13] the new window needs GOAL.DAT alone; GOAL.HLP and GOAL.EXE are optional
        for name, _ in data_setup.WINDOW_MANIFEST + data_setup.WINDOW_OPTIONAL + ((data_setup.BOOT_NAME, ""),):
            self.assertIn(name, text)
        self.assertEqual([name for name, _ in data_setup.WINDOW_MANIFEST], ["GOAL.DAT"])
        self.assertIn("It needs one file", text)
        self.assertNotIn(data_setup.TEMPLATE_NAME, text)           # the superseded window's file, no player's
        self.assertIn("goal2 contains no file of the original game", text)
        self.assertIn("Double-click goal2.cmd", text)
        self.assertNotIn("goal2-desktop.cmd", text)
        # the folders data_setup uses on Windows, and the default save's name
        target = data_setup.paths(data_setup.user_root({"LOCALAPPDATA": "C:\\L"}, "win32"))
        self.assertEqual([p.name for p in (target.root, target.data, target.saves)], ["goal2", "data", "saves"])
        self.assertEqual(target.root.parent.name, "L")
        self.assertIn("%LOCALAPPDATA%\\goal2\\data", text)
        self.assertIn("%LOCALAPPDATA%\\goal2\\saves", text)
        self.assertIn(".g2game", text)
        self.assertNotIn(data_setup.SAVE_NAME, text)               # the superseded window's save
        self.assertIn("short kick and whistle cues", text)
        self.assertIn("F9 toggles sound", text)
        self.assertTrue(all(ord(c) < 128 for c in text), "the README is plain ASCII for Notepad")


@requires.need(modules=("unicorn", "PySide6", "pygame"), files=("GOAL.EXE", "GOAL.DAT"), slow=True)
class CorePath(unittest.TestCase):
    """[designed: T225, item 4] The packaged smoke's player path (tools/portable/smoke_core.py), from the source tree:
    the first start's import of GOAL.EXE and GOAL.DAT, a new career booted from that GOAL.EXE, one watched match in
    the pitch window to full time."""

    def test_the_player_path_from_goal_exe_to_full_time(self):
        tmp = Path(tempfile.mkdtemp(prefix="goal2 t225 core "))
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        out = tmp / "core.json"
        env = dict(os.environ, PYTHONPATH=str(ROOT), QT_QPA_PLATFORM="offscreen", SDL_VIDEODRIVER="dummy",
                   SDL_AUDIODRIVER="dummy")
        r = subprocess.run([sys.executable, str(ROOT / "tools/portable/smoke_core.py"), "--cache", str(requires.CACHE),
                            "--at", str(tmp / "at"), "--out", str(out)], capture_output=True, text=True,
                           cwd=tempfile.gettempdir(), env=env, timeout=3000)
        seen = json.loads(out.read_text()) if out.is_file() else None
        self.assertEqual(r.returncode, 0, (seen or {}).get("steps") or r.stderr[-3000:])
        steps = seen["steps"]
        self.assertEqual(steps["first_run_import"]["data"], ["GOAL.DAT", "GOAL.EXE"])
        self.assertTrue(steps["first_run_import"]["core_boot"].endswith("GOAL.EXE"))
        self.assertEqual(steps["new_career"]["at"], "manager-menu")
        match = steps["watched_match"]
        self.assertIn("full-time", match["stops"])
        self.assertEqual((match["at"], seen["exceptions"]), ("manager-menu", []))


if __name__ == "__main__":
    unittest.main()
