"""[designed: owner, 2026-12-28, step 6; goal2rust T83] The season's pending match played by the Rust engine of diegoami/goal2rust.

The season builds its Python `Match` as always. When a Rust engine is installed and the vendored engine files are the ones that engine was
proven against, `wrap` puts a `RustMatch` in its place: the same interface as far as goal2 uses it, the match itself played in Rust, the
memory, registers and result copied into the Python match before the season resumes. Otherwise the Python match is used unchanged.

[designed] A result carries the record of the engine's parts that ran (`ports`): a Rust match names `goal2rust` there, with no calls of
Python ports. Everything else in it is the Python match's.

[derived] The season keeps a log of the match's writes to the two random seeds (`route.py` `_watch_seed`); a match played in Rust adds
nothing to it, and nothing in goal2 reads it.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
from pathlib import Path

from goal2.engine.original_match.machine import MEM_SIZE, REGS, Machine
from goal2.engine.original_match.match import Event, Match, MatchError

ENGINE = Path(__file__).resolve().parents[1] / "engine" / "original_match"
OK, END, ERROR = 0, 1, 2
ENGINE_RECORD = {"names": ["goal2rust"], "calls": {}}
_installed = None                       # (backend, the engine files it was proven against), or None: the Python engine
DESKTOP_LIBRARY_ENV = "GOAL2_RUST_LIBRARY"


def proven(record, folder=ENGINE):
    """Whether every engine file present is one the Rust engine was proven against, unchanged. A file the build leaves out (the web
    app carries no window modules) cannot run and does not count; a new or changed one sends the match to Python."""
    present = {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in Path(folder).rglob("*.py")}
    return bool(present) and all(record.get(name) == digest for name, digest in present.items())


def install(backend, record):
    """Play season matches on `backend` while the engine files match `record` ({path under goal2/engine/original_match: sha256}).
    False, and the Python engine stays, when they do not."""
    global _installed
    _installed = (backend, dict(record)) if proven(record) else None
    return _installed is not None


def uninstall():
    global _installed
    _installed = None


def install_desktop(path):
    """[designed: desktop opt-in] Load the native kit and the build record beside it in the PyPy worker."""
    uninstall()
    library = Path(path).resolve()
    record = json.loads(library.with_suffix(".json").read_text(encoding="utf-8"))
    if hashlib.sha256(library.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("the Rust library differs from its build record")
    engine = record["engine"]
    if not isinstance(engine, dict) or not proven(engine):
        raise ValueError("the Rust library was proven against a different match engine")
    if not install(CtypesBackend(library), engine):
        raise ValueError("the match engine changed while loading the Rust library")


def wrap(match, continuation):
    """The season's pending match: Rust's face on it when a Rust engine is installed, else the Python match itself (or no match)."""
    if match is None or _installed is None:
        return match
    return RustMatch(match, continuation.pending_context, _installed[0])


def resumable(match):
    """What `route.resume_round` takes: the Python match, with a Rust match's outcome copied into it."""
    return match.completed() if isinstance(match, RustMatch) else match


def discard(match):
    """Release an abandoned native session on the worker thread that opened it."""
    if isinstance(match, RustMatch):
        match.close()


class Memory:
    """The guest memory of a Rust match, read as the Python machine is read."""

    word_at, rd, far, rd_far = Machine.word_at, Machine.rd, Machine.far, Machine.rd_far
    io_tap = None

    def __init__(self, backend, handle, load, ds):
        self.backend, self.handle, self.load, self.DS = backend, handle, load, ds

    def read(self, linear, n):
        if linear < 0 or n < 0 or linear + n > MEM_SIZE:
            raise MatchError(f"memory read outside the machine: {linear}+{n}")
        return self.backend.read(self.handle, linear, n)


class RustMatch:
    """`Match` as far as goal2 uses it: configure_route_entry, events, answer, pause, quick, waiting, over, result, records_after, and the
    reads of memory that draw the pitch and name the squads."""

    _country, _squad, _pool, _player, _available = Match._country, Match._squad, Match._pool, Match._player, Match._available

    def __init__(self, base, context, backend):
        self.base, self.context, self.backend = base, dict(context), backend
        self.handle = None
        self.options = {}
        self._waiting = self._outcome = None

    side = property(lambda self: self.base.side)
    opts = property(lambda self: self.base.opts)
    tables = property(lambda self: self.base.tables)
    image_header = property(lambda self: self.base.image_header)
    image_tail = property(lambda self: self.base.image_tail)

    @property
    def m(self):
        return self.base.m if self.handle is None else self._memory

    def configure_route_entry(self, **options):
        # the Python match checks them, refuses as it always did and keeps them in `opts`
        self.base.configure_route_entry(**options)
        self.options = options

    def _call(self, done, error=MatchError):
        status, out = done
        if status == ERROR:
            raise error(out.decode("utf-8", "replace"))
        return status, out

    def _open(self):
        base = self.base
        header = dict(load=base.m.load, context=self.context, options=self.options, header_len=len(base.image_header),
                      fixture={key: base.opts[key] for key in ("first", "second", "index", "kind")})
        packet = json.dumps(header).encode()
        self.handle = self.backend.open(len(packet).to_bytes(4, "little") + packet + base.image_header
                                        + base.m.read(0, MEM_SIZE) + base.image_tail)
        self._memory = Memory(self.backend, self.handle, base.m.load, base.m.DS)

    def events(self):
        if self.handle is None:
            self._open()
        while True:
            self._waiting = None                            # taking the next event without an answer plays on
            status, out = self._call(self.backend.next(self.handle))
            if status == END:
                return
            event = json.loads(out)
            if event["kind"] == "decision":
                self._waiting = event["data"]
            yield Event(event["kind"], event["minute"], tuple(event["score"]), event["data"])

    @property
    def waiting(self):
        return self._waiting

    def answer(self, **answer):
        if self.handle is None or self._waiting is None:
            raise MatchError("no decision is waiting")
        # [derived] a refused answer leaves the decision waiting: the season treats it as Python's ValueError
        self._call(self.backend.answer(self.handle, json.dumps(answer).encode()), ValueError)
        self._waiting = None

    def pause(self):
        if self.handle is None:
            raise MatchError("the match has not started")
        self._call(self.backend.pause(self.handle))

    def quick(self):
        if self.handle is None:
            raise MatchError("the match has not started")
        self._call(self.backend.quick(self.handle))

    @property
    def over(self):
        if self._outcome is not None:
            return True
        return self.handle is not None and self._call(self.backend.over(self.handle))[1] == b"true"

    def result(self):
        if not self.over:
            raise MatchError("the match is not over")
        if self._outcome is not None:
            return self._outcome
        result = json.loads(self._call(self.backend.result(self.handle))[1])
        if getattr(self.base, "ports", None):
            result["ports"] = {key: value.copy() for key, value in ENGINE_RECORD.items()}
        return result

    def records_after(self, tables=None):
        return Match.records_after(self, tables)

    def completed(self):
        """The Python match as the Rust one left it: memory, registers, over and result. The season resumes with it."""
        if not self.over:
            raise MatchError("the match is not over")
        if self._outcome is None:
            result = self.result()
            registers = json.loads(self._call(self.backend.regs(self.handle))[1])
            base = self.base
            base.m._memory[:MEM_SIZE] = self.backend.read(self.handle, 0, MEM_SIZE)
            for name in REGS:                               # FS and GS: nothing in a match touches them
                base.m.set_reg(name, registers.get(name, self.context[name]))
            base.st["over"] = True
            base.result = lambda: result
            self._outcome = result
            self.close()
        return self.base

    def close(self):
        if self.handle is not None:
            self.backend.close(self.handle)
            self.handle = None


class CtypesBackend:
    """The Rust engine as a shared library (goal2rust crates/goal2-kit)."""

    def __init__(self, path):
        lib = ctypes.CDLL(str(path))
        handle, pointer, size = ctypes.c_uint32, ctypes.c_void_p, ctypes.c_size_t
        for name, result, arguments in (
                ("kit_alloc", pointer, [size]), ("kit_open", handle, [pointer, size]), ("kit_next", handle, [handle]),
                ("kit_answer", handle, [handle, pointer, size]), ("kit_pause", handle, [handle]), ("kit_quick", handle, [handle]),
                ("kit_over", handle, [handle]), ("kit_result", handle, [handle]), ("kit_regs", handle, [handle]),
                ("kit_memory", pointer, [handle]), ("kit_memory_len", size, [handle]), ("kit_close", None, [handle]),
                ("kit_out_ptr", pointer, []), ("kit_out_len", size, [])):
            function = getattr(lib, name)
            function.restype, function.argtypes = result, arguments
        self.lib = lib

    def _out(self):
        return ctypes.string_at(self.lib.kit_out_ptr(), self.lib.kit_out_len())

    def _given(self, data):
        pointer = self.lib.kit_alloc(len(data))
        ctypes.memmove(pointer, data, len(data))
        return pointer, len(data)

    def open(self, request):
        handle = self.lib.kit_open(*self._given(request))
        if not handle:
            raise MatchError(self._out().decode("utf-8", "replace"))
        return handle

    def next(self, handle):
        return self.lib.kit_next(handle), self._out()

    def answer(self, handle, data):
        return self.lib.kit_answer(handle, *self._given(data)), self._out()

    def pause(self, handle):
        return self.lib.kit_pause(handle), self._out()

    def quick(self, handle):
        return self.lib.kit_quick(handle), self._out()

    def over(self, handle):
        return self.lib.kit_over(handle), self._out()

    def result(self, handle):
        return self.lib.kit_result(handle), self._out()

    def regs(self, handle):
        return self.lib.kit_regs(handle), self._out()

    def read(self, handle, linear, n):
        start = self.lib.kit_memory(handle)
        if not start or linear + n > self.lib.kit_memory_len(handle):
            raise MatchError(f"no memory of match {handle} at {linear}+{n}")
        return ctypes.string_at(start + linear, n)

    def close(self, handle):
        self.lib.kit_close(handle)


class BrowserBackend:
    """The Rust engine as WebAssembly in the page's worker (goal2/webapp/static/kit.js holds it)."""

    def __init__(self, kit, to_js):
        self.kit, self.to_js = kit, to_js

    def _pair(self, reply):
        status, out = reply.to_py() if hasattr(reply, "to_py") else reply
        return int(status), bytes(out)

    def open(self, request):
        handle, out = self._pair(self.kit.open(self.to_js(request)))
        if not handle:
            raise MatchError(out.decode("utf-8", "replace"))
        return handle

    def next(self, handle):
        return self._pair(self.kit.next(handle))

    def answer(self, handle, data):
        return self._pair(self.kit.answer(handle, self.to_js(data)))

    def pause(self, handle):
        return self._pair(self.kit.pause(handle))

    def quick(self, handle):
        return self._pair(self.kit.quick(handle))

    def over(self, handle):
        return self._pair(self.kit.over(handle))

    def result(self, handle):
        return self._pair(self.kit.result(handle))

    def regs(self, handle):
        return self._pair(self.kit.regs(handle))

    def read(self, handle, linear, n):
        return bytes(self._pair((OK, self.kit.read(handle, linear, n)))[1])

    def close(self, handle):
        self.kit.close(handle)
