"""T430 (step 6 of goal2rust's career-matches plan): the season's match played by the Rust engine. The adapter against a made-up
engine, the web build that carries the module, and a whole round in a real browser with the module and without it."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

from goal2.engine.original_match.machine import DS_PARAGRAPH, MEM_SIZE, REGS
from goal2.engine.original_match.match import Event, MatchError
from goal2.game import rust_match
from goal2.tests import pypy_engine, requires
from goal2.tests.test_webapp_t393 import build_web, no_browser
from goal2.tests.test_webapp_t395 import new_career

ENGINE = build_web.ROOT / "goal2" / "webapp" / "engine"


class Files(unittest.TestCase):
    def test_the_engine_is_used_only_while_every_engine_file_is_the_proven_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "port").mkdir()
            (folder / "match.py").write_text("a")
            (folder / "port" / "engine.py").write_text("b")
            record = {name: hashlib.sha256(text).hexdigest() for name, text in (("match.py", b"a"), ("port/engine.py", b"b"))}
            self.assertTrue(rust_match.proven(record, folder))
            self.assertTrue(rust_match.proven(dict(record, **{"left_out.py": "0"}), folder))   # the web app leaves some out
            (folder / "match.py").write_text("changed")
            self.assertFalse(rust_match.proven(record, folder))
            (folder / "match.py").write_text("a")
            (folder / "new.py").write_text("c")
            self.assertFalse(rust_match.proven(record, folder))
            self.assertFalse(rust_match.proven(record, folder / "nothing"))

    def test_an_engine_of_other_files_is_not_installed_and_the_python_match_stays(self):
        self.addCleanup(rust_match.uninstall)
        self.assertFalse(rust_match.install(object(), {"match.py": "0"}))
        match = object()
        self.assertIs(rust_match.wrap(match, None), match)      # the continuation is not read without an engine
        self.assertIs(rust_match.resumable(match), match)

    def test_the_web_apps_module_is_the_recorded_one(self):
        record = json.loads((ENGINE / "rust.json").read_text(encoding="utf8"))
        self.assertEqual(hashlib.sha256((ENGINE / record["module"]).read_bytes()).hexdigest(), record["sha256"])
        self.assertIn("match.py", record["engine"])
        module, (source, name) = build_web.rust_engine()
        self.assertEqual((module.name, source.name, name), (record["module"], "rust.json", "goal2/webapp/engine/rust.json"))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "rust.json").write_text(json.dumps(dict(record, sha256="0" * 64)))
            shutil.copy(module, tmp)
            with patch.object(build_web, "COMPILED", Path(tmp)), self.assertRaises(SystemExit):
                build_web.rust_engine()


class Backend:
    """A made-up engine: the events and refusals a test gives it, over a memory of zeros."""

    def __init__(self, events):
        self.events, self.memory, self.done = list(events), bytearray(MEM_SIZE), []
        self.memory[5] = 7
        self.refusal = None

    def open(self, request):
        size = int.from_bytes(request[:4], "little")
        self.request = json.loads(request[4:4 + size]), request[4 + size:]
        return 3

    def next(self, handle):
        if not self.events:
            return rust_match.END, b""
        kind, data = self.events.pop(0)
        return rust_match.OK, json.dumps(dict(kind=kind, minute=1, score=[0, 0], data=data)).encode()

    def _said(self, what):
        self.done.append(what)
        return (rust_match.ERROR, self.refusal.encode()) if self.refusal else (rust_match.OK, b"")

    def answer(self, handle, data):
        return self._said(json.loads(data))

    def pause(self, handle):
        return self._said("pause")

    def quick(self, handle):
        return self._said("quick")

    def over(self, handle):
        return rust_match.OK, b"false" if self.events else b"true"

    def result(self, handle):
        return rust_match.OK, b'{"score": [1, 0]}'

    def regs(self, handle):
        return rust_match.OK, json.dumps({name: 9 for name in REGS if name not in ("FS", "GS")}).encode()

    def read(self, handle, linear, n):
        return bytes(self.memory[linear:linear + n])

    def close(self, handle):
        self.done.append("close")


class Machine:
    """The parts of the season's Python machine the adapter uses; the engine itself does not start in a test process (#500)."""

    load, DS = 0x823, 0x823 + DS_PARAGRAPH

    def __init__(self):
        self._memory, self.registers = bytearray(MEM_SIZE), {}

    def read(self, linear, n):
        return bytes(self._memory[linear:linear + n])

    def set_reg(self, name, value):
        self.registers[name] = value


class Base:
    """The parts of the season's Python match the adapter uses."""

    side, tables, image_header, image_tail, ports = 0, None, b"head", b"tail", True
    opts = {"first": 1, "second": 2, "index": 3, "kind": 1, "managed": 1}

    def __init__(self):
        self.m, self.st, self.configured = Machine(), {"over": False}, None

    def configure_route_entry(self, **options):
        if options.get("captain") == 0:
            raise ValueError("route entry captain must belong to the current managed eleven")
        self.configured = options


class Adapter(unittest.TestCase):
    def setUp(self):
        self.backend = Backend([("decision", {"context": "pre_match"}), ("tick", {}), ("end", {})])
        self.base = Base()
        self.match = rust_match.RustMatch(self.base, {name: 4 for name in REGS}, self.backend)

    def test_the_match_is_opened_with_the_seasons_handoff_and_what_the_python_match_accepted(self):
        with self.assertRaises(ValueError):
            self.match.configure_route_entry(captain=0)
        self.match.configure_route_entry(ticks=True)
        events = self.match.events()
        first = next(events)
        self.assertEqual(first, Event("decision", 1, (0, 0), {"context": "pre_match"}))
        header, rest = self.backend.request
        self.assertEqual((header["options"], header["load"], header["header_len"]), ({"ticks": True}, 0x823, 4))
        self.assertEqual(header["fixture"], {"first": 1, "second": 2, "index": 3, "kind": 1})
        self.assertEqual((rest[:4], rest[-4:], len(rest)), (b"head", b"tail", 8 + MEM_SIZE))

    def test_a_refused_answer_leaves_the_decision_waiting(self):
        next(self.match.events())
        waiting = self.match.waiting
        self.backend.refusal = "no"
        with self.assertRaises(ValueError):
            self.match.answer(captain=None)
        self.assertIs(self.match.waiting, waiting)
        with self.assertRaises(MatchError):
            self.match.pause()
        with self.assertRaises(MatchError):
            self.match.quick()
        self.backend.refusal = None
        self.match.answer(tactics={1: True})
        self.assertIsNone(self.match.waiting)
        self.assertEqual(self.backend.done[-1], {"tactics": {"1": True}})
        with self.assertRaises(MatchError):
            self.match.answer()

    def test_the_finished_match_is_handed_to_the_season_as_the_python_one(self):
        events = self.match.events()
        next(events)
        self.assertEqual(self.match.m.rd(5 - self.base.m.DS * 16, 1), 7)     # read from the engine's memory, not the Python one's
        with self.assertRaises(MatchError):
            self.match.result()
        with self.assertRaises(MatchError):
            rust_match.resumable(self.match)
        self.assertEqual([event.kind for event in events], ["tick", "end"])
        expected = {"score": [1, 0], "ports": {"names": ["goal2rust"], "calls": {}}}
        self.assertEqual(self.match.result(), expected)
        self.assertIs(rust_match.resumable(self.match), self.base)
        self.assertEqual((self.base.st["over"], self.base.result(), self.base.m.read(5, 1)), (True, expected, b"\x07"))
        self.assertEqual((self.base.m.registers["EAX"], self.base.m.registers["FS"], self.backend.done[-1]), (9, 4, "close"))
        self.assertEqual((self.match.over, self.match.result()), (True, expected))


def rounds_in_the_browser(folder, save, out):
    """One round through the page's worker, from the built folder `out`."""
    httpd = build_web.server(out, goal_dat=requires.CACHE / "GOAL.DAT")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        run = subprocess.run(["node", str(Path(__file__).with_name("web_engine_t430.cjs")), f"http://127.0.0.1:{httpd.server_port}/",
                              str(requires.CACHE / "GOAL.DAT"), str(save)], capture_output=True, text=True, timeout=900)
    finally:
        httpd.shutdown()
        httpd.server_close()
    return json.loads(run.stdout or json.dumps({"failure": run.stderr}))


@requires.need(slow=True, files=("GOAL.DAT", "web/pyodide-314.0.8.tgz"))
class Browser(unittest.TestCase):
    """A whole round in Chromium with the Rust engine, and without it (about four minutes)."""
    @classmethod
    def setUpClass(cls):
        reason = no_browser()
        if reason:
            raise unittest.SkipTest(reason)
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        folder = Path(temporary.name)
        shutil.copy(requires.CACHE / "GOAL.DAT", folder)
        save = pypy_engine.call("goal2.tests.test_webapp_t395:new_career", str(folder))
        out = build_web.build(folder / "web")
        with zipfile.ZipFile(out / "goal2.zip") as archive:
            cls.zipped = archive.namelist()
        cls.rust = rounds_in_the_browser(folder, save, out)
        (out / "goal2_kit.wasm").unlink()                   # a page whose engine does not load plays in Python
        cls.python = rounds_in_the_browser(folder, save, out)

    def test_the_round_is_the_same_in_both_engines(self):
        for seen in (self.rust, self.python):
            self.assertNotIn("failure", seen)
            self.assertEqual(seen["errors"], [])
        self.assertIn("goal2/webapp/engine/rust.json", self.zipped)
        self.assertEqual((self.rust["engine"], self.python["engine"]), ("rust", "python"))
        self.assertGreater(self.rust["frames"], 1000)
        for key in ("frames", "stops", "replies", "digest"):
            self.assertEqual(self.rust[key], self.python[key], key)
        print(f"the match in Chromium: {self.rust['seconds']:.1f} s in Rust, {self.python['seconds']:.1f} s in Python")


if __name__ == "__main__":
    unittest.main()
