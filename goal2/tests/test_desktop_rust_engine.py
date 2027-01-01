"""[designed: desktop opt-in] Compare the two real engines on authored fixture state."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from goal2.game import rust_match
from goal2.tests import pypy_engine


def fixture_entry(kind):
    from goal2.engine.original_match.image import COUNTRIES_PTR, NAMES_PTR, PLAYERS_PTR, Image
    from goal2.engine.original_match.machine import REGS
    from goal2.engine.original_match.match import (
        ENTRY_BP, ENTRY_SP, FIXTURES_PTR, GAME_PTR, INITIALS_PTR, SS_PARAGRAPH, Fixture, Match,
    )
    from goal2.engine.original_match.port.startup import title
    from goal2.game import engine_tables
    from goal2.tests.test_prematch_view_t170x import synthetic

    tables = engine_tables.load()
    image = Image.from_state(synthetic()[0]["state"], tables)
    players, countries = b"".join(image.players()), b"".join(image.countries())
    image.memory = title(tables, load=image.load, year=1992, tick=257)

    def write(at, words, size=2):
        data = b"".join(word.to_bytes(size, "little") for word in words)
        image.memory[at:at + len(data)] = data

    context = dict.fromkeys(REGS, 0)
    context.update(CS=image.load + 0x791, EIP=0xF1F6, SS=image.load + SS_PARAGRAPH,
                   ESP=ENTRY_SP, EBP=ENTRY_BP, DS=image.DS, ES=image.DS, EFLAGS=2)
    for pointer, records in ((PLAYERS_PTR, players), (COUNTRIES_PTR, countries)):
        at = image.far(pointer)
        image.memory[at:at + len(records)] = records
    for player in range(1, 41):
        name = f"Player{player}".encode()
        write(image.far(NAMES_PTR) + 11 * player, (len(name), *name), 1)
        write(image.far(INITIALS_PTR) + player, (ord("A"),), 1)
    write(image.far(GAME_PTR) + 0x26, (1, 2))
    write(image.far(GAME_PTR) + 0x3C, (2,), 1)
    write(image.far(FIXTURES_PTR), (0, kind, 7, 8))
    at = image.DS * 16 + FIXTURES_PTR
    offset, segment = (int.from_bytes(image.memory[i:i + 2], "little") for i in (at, at + 2))
    write(context["SS"] * 16 + ENTRY_SP, (0x6F1D, image.load + 14, offset, segment))
    for first in (1, 21):
        for offset, position in enumerate((0, 2, 2, 3, 4, 5, 7, 8, 9, 12, 13)):
            write(image.far(PLAYERS_PTR) + 20 * (first + offset) + 6, (position,), 1)
    state = image.state(tables)
    match = Match.from_route_entry(image, Fixture(7, 8, index=1, kind=kind), context)
    return state, match, context


def drive_fixture(kind, library):
    """Run the desktop season worker through a synthetic handoff and the final board."""
    from goal2.engine.original_match.machine import MEM_SIZE, REGS
    from goal2.engine.original_match.route import RoundStep
    from goal2.game.season_worker import SeasonWorker

    rust_match.uninstall()
    if library:
        rust_match.install_desktop(library)
    state, base, context = fixture_entry(kind)
    worker = SeasonWorker()
    request = 0

    def send(action, **fields):
        nonlocal request
        request += 1
        return worker.dispatch(dict(op="season", action=action, request=request, **fields))

    try:
        send("open", state=state)
        step = RoundStep("match", state, (), (), base, SimpleNamespace(pending_context=context))
        with patch("goal2.game.season.route.play_round", return_value=step):
            send("advance")
        match = worker.session.pending_match
        assert isinstance(match, rust_match.RustMatch) == bool(library)
        send("configure", frames=True, post_match_review=True)
        frames, events = [], []
        quick = False
        for _ in range(1000):
            reply = send("next", count=32)
            frames.extend(reply["frames"])
            events.extend(reply["events"])
            if reply["decision"] is not None:
                context = reply["events"][-1]["data"]["context"]
                if context == "post_match" and kind != 1:
                    # The synthetic qualifying fixture has no enclosing tournament group to update.
                    # Compare the played match and the state at its final review before that update.
                    assert quick and len(frames) >= 128
                    return dict(frames=frames, events=events, board=reply["events"][-1]["data"]["board"],
                                records=match.records_after(), memory=sha256(match.m.read(0, MEM_SIZE)).hexdigest())
                answer = {"post_match_exit": True} if context == "post_match" else {}
                send("answer", decision=reply["decision"], answer=answer)
            elif len(frames) >= 128 and not quick and not reply["over"]:
                assert send("quick")["quick"]
                quick = True
            if reply["exhausted"]:
                break
        assert match.over and reply["exhausted"] and quick and len(frames) >= 128
        result = dict(match.result())
        ports = result.pop("ports")
        assert (ports == rust_match.ENGINE_RECORD) == bool(library)
        base = rust_match.resumable(match)
        return dict(frames=frames, events=events, result=result, records=base.records_after(),
                    memory=sha256(base.m.read(0, MEM_SIZE)).hexdigest(), registers={r: base.m.reg(r) for r in REGS})
    finally:
        worker.close()
        rust_match.uninstall()


class DesktopRust(unittest.TestCase):
    def test_bad_library_record_keeps_the_python_match(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "kit.so"
            path.write_bytes(b"test artifact")
            path.with_suffix(".json").write_text(json.dumps({"sha256": "wrong"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "differs from its build record"):
                rust_match.install_desktop(path)
        match = object()
        self.assertIs(rust_match.wrap(match, None), match)

    def worker_ready(self, path):
        from goal2.game.engine_python import worker_command
        from goal2.game.engine_server import read_packet

        run = subprocess.run(
            worker_command("goal2.game.engine_server"), input=b"", capture_output=True, timeout=30,
            env=dict(os.environ, GOAL2_RUST_LIBRARY=str(path)),
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        header, _ = read_packet(BytesIO(run.stdout))
        self.assertEqual(header["kind"], "ready")
        return header["value"], run.stderr

    def test_unavailable_library_does_not_prevent_worker_startup(self):
        with tempfile.TemporaryDirectory() as folder:
            ready, stderr = self.worker_ready(Path(folder) / "missing")
        self.assertEqual(ready["season_match_engine"], "pypy")
        self.assertIn(b"using PyPy", stderr)

    @unittest.skipUnless(os.environ.get(rust_match.DESKTOP_LIBRARY_ENV), "build and opt in to the desktop Rust kit")
    def test_same_friendly_and_competitive_fixtures(self):
        library = os.environ[rust_match.DESKTOP_LIBRARY_ENV]
        ready, _ = self.worker_ready(library)
        self.assertEqual((ready["implementation"], ready["season_match_engine"]), ("PyPy", "rust"))
        for kind in (1, 2):
            with self.subTest(kind=kind):
                target = f"{__name__}:drive_fixture"
                plain = pypy_engine.start(target, kind, None)
                rust = pypy_engine.start(target, kind, library)
                left, right = plain.result(timeout=240), rust.result(timeout=240)
                for field in left:
                    self.assertEqual(json.dumps(left[field], sort_keys=True),
                                     json.dumps(right[field], sort_keys=True), field)
