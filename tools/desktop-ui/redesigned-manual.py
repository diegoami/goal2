#!/usr/bin/env python3
"""[designed: T262, #862] Capture the redesigned window through player-facing routes."""

import argparse
import csv
import hashlib
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[2]


class Capture:
    def __init__(self, app, target, offered, output, limit):
        from PySide6.QtCore import Qt
        from goal2.desktop import fixed_page
        from goal2.ui.window import Window

        self.app, self.target, self.offered, self.output, self.limit = app, target, offered, output, limit
        self.Window, self.Qt, self.fixed_page = Window, Qt, fixed_page
        self.rows = []
        self.window = None

    def start(self):
        self.window = self.Window(self.target, choose=lambda: str(self.offered))
        self.window.resize(1440, 1080)
        self.window.show()
        self.window.start()
        self.app.processEvents()

    def key(self, label, repeats=1):
        from PySide6.QtTest import QTest

        for _ in range(repeats):
            QTest.keyClick(self.window, getattr(self.Qt.Key, f"Key_{label}"))
            self.app.processEvents()

    def type(self, text):
        from PySide6.QtTest import QTest

        QTest.keyClicks(self.window, text)
        self.app.processEvents()

    def require(self, kind):
        screen = self.window.current()
        if type(screen).__name__ != kind:
            raise RuntimeError(f"Expected {kind}, saw {type(screen).__name__}")
        return screen

    def wait(self, predicate, description, tick=None):
        deadline = time.monotonic() + self.limit
        while time.monotonic() < deadline:
            self.app.processEvents()
            if predicate():
                return
            if tick is not None:
                tick()
            time.sleep(0.005)
        raise TimeoutError(description)

    def capture(self, name, kind, reached):
        from PySide6.QtCore import QRect

        screen = self.require(kind)
        self.app.processEvents()
        problems = self.fixed_page.problems(self.window)
        stop = getattr(screen, "stop_box", None)
        if stop is not None and stop.open:
            key_area = QRect(screen.key_bar.mapTo(screen, screen.key_bar.rect().topLeft()), screen.key_bar.size())
            if stop.geometry().contains(key_area):
                # [designed: T262] The opaque S18 overlay owns these pixels while it is open.
                problems = [p for p in problems if not (p.startswith(("enterBar ", "enterText "))
                            and " squeezed below " in p)]
        if problems:
            raise RuntimeError(f"{name} does not fit: {problems}")
        path = self.output / "images" / f"{name}.png"
        if not self.window.grab().save(str(path)):
            raise OSError(f"Could not save {path}")
        self.rows.append((name, f"images/{name}.png", f"python/{self.app.platformName()}", reached,
                          hashlib.sha256(path.read_bytes()).hexdigest()))
        print(f"{name} {kind}", flush=True)

    def setup(self):
        self.start()
        self.capture("first-import", "ImportScreen", "Open the new window with an empty data folder")
        self.key("Return")
        self.capture("fresh-start", "StartScreen", "Choose the prepared source folder on the import page")
        self.key("N")
        self.key("Tab")
        self.type("2026")
        self.key("Tab")
        self.capture("new-game", "NewGameScreen", "Press N and set the optional year to 2026")
        self.key("Return")
        country = self.require("CountryScreen")
        index = next(i for i, row in enumerate(country.order) if row[0] == 20)
        self.key("Down", index - country.index)
        self.wait(lambda: country.previewed == 20, "Holland's card did not settle")
        self.capture("choose-country", "CountryScreen", "Accept one manager and browse to Holland")
        self.key("Return")
        self.type("K Ees")
        self.capture("name-manager", "CountryScreen", "Accept Holland and type the manager's name")
        self.key("Return")
        self.capture("desk", "DeskScreen", "Confirm the manager's name")
        return self.require("DeskScreen")

    def option(self, desk, index):
        self.require("DeskScreen")
        delta = index - desk.cursor
        self.key("Down" if delta > 0 else "Up", abs(delta))
        self.key("Return")

    def management(self, desk):
        for index, name, kind, action in (
            (0, "team-info", "TeamInfoScreen", "Team info"),
            (1, "fixtures", "FixturesScreen", "Fixture list"),
            (2, "tournament", "TournamentScreen", "Tournament"),
            (3, "history", "HistoryScreen", "History"),
            (4, "squad", "SquadScreen", "Select squad"),
        ):
            self.option(desk, index)
            self.capture(name, kind, f"Choose {action} on the desk")
            if kind == "SquadScreen":
                self.key("T")
                self.capture("player-tactics", "PlayerTacticsScreen", "Press T on the selected squad player")
                self.key("Escape")
                self.key("Right")
                self.capture("pool", "SquadScreen", "Press Right in the squad to show the pool")
            self.key("Escape")
        self.key("T")
        self.capture("team-tactics", "TeamTacticsScreen", "Press T on the desk")
        self.key("Escape")
        self.key("F1")
        self.capture("desk-help", "HelpScreen", "Press F1 on the desk")
        self.key("Escape")

    def half_time_change(self):
        from goal2.game.eligibility import info

        self.key("Escape")
        bench = self.require("BenchScreen")
        answer = bench.answer

        def available(word):
            return answer.position(word) != 0 and word not in answer.injured and info(answer.record(word))["available"]

        outgoing = next(word for word in answer.eleven if available(word))
        incoming = next(word for word in answer.bench if available(word))
        self.capture("half-time-bench", "BenchScreen", "Press Escape from the half-time board")
        for word in (outgoing, incoming):
            while bench.current() != word:
                self.key("Down" if answer.words().index(word) > bench.row else "Up")
            self.key("Return")
            self.wait(lambda: not bench.pending, "The half-time edit was not acknowledged")
        if incoming not in bench.answer.eleven or outgoing not in bench.answer.bench:
            raise RuntimeError("The selected half-time pair was not confirmed")
        self.capture("confirmed-change", "BenchScreen", "Select an outgoing outfielder and an available reserve")
        self.key("Escape")

    def match(self, desk):
        fixture = desk.model.state.campaign.next_fixture.fixture_id
        self.option(desk, 5)
        round_screen = self.require("RoundScreen")
        self.wait(lambda: not round_screen.arriving, "The pre-match results did not settle")
        self.capture("round-before", "RoundScreen", "Choose Play next game and let the results arrive")
        self.key("Return")
        self.capture("match-menu", "MenuScreen", "Press Enter from the pre-match round")
        self.key("Return")
        self.capture("captain", "ChooseScreen", "Activate Play before kick-off")
        self.key("C")
        pitch = self.require("PitchScreen")
        self.wait(lambda: pitch.controller.drawn >= 0 and bool(pitch.pitch.painted), "No painted pitch sample")
        self.capture("live-pitch", "PitchScreen", "Accept the computer captain and wait for the first painted sample")
        self.key("Space")
        self.capture("commentary", "PitchScreen", "Pause the pitch to read commentary")
        self.key("Space")
        self.key("Right", 4)
        half = False
        saved_summary = False

        def react():
            nonlocal half, saved_summary
            screen = self.window.current()
            kind = type(screen).__name__
            if pitch.controller.error:
                raise RuntimeError(pitch.controller.error)
            if kind == "PitchScreen" and screen.stop_box.open:
                box = screen.stop_box
                if not any(row[0] == "match-stop" for row in self.rows):
                    self.capture("match-stop", kind, "A live decision stops the pitch and uses its key line")
                self.key("Escape" if box.timed else "N" if box.answers else "Space")
            elif kind == "ChooseScreen":
                if not any(row[0] == "set-piece" for row in self.rows):
                    self.capture("set-piece", kind, "The engine asks for a set-piece taker during play")
                self.key("C")
            elif kind == "BoardScreen":
                if screen.phase == "half" and not half:
                    half = True
                    self.capture("half-time-board", kind, "The watched match reaches half time")
                    self.half_time_change()
                elif screen.save_summary:
                    self.capture("full-time-board", kind, "The watched match reaches full time")
                    self.key("Y")
                    self.type("First match")
                    self.capture("name-summary", type(self.window.current()).__name__, "Agree to save the match summary")
                    self.key("Return")
                    saved_summary = True
                else:
                    self.key("Return")
            elif kind == "MenuScreen":
                for _ in range(len(screen.options)):
                    if screen.highlighted() is screen.play:
                        self.key("Return")
                        break
                    self.key("Down")
                else:
                    raise RuntimeError("The cursor did not reach Play or Exit")
            elif kind == "RoundScreen" and screen.after is not None and not screen.arriving:
                self.capture("round-after", kind, "Exit from the full-time menu and let the remaining results arrive")
                self.key("Return")
            elif kind == "BenchScreen" and not screen.pending:
                self.key("Escape")

        self.wait(lambda: self.window.current() is desk, "The watched match did not return to the desk", react)
        next_fixture = desk.model.state.campaign.next_fixture.fixture_id
        if not half or not saved_summary or pitch.controller.outcome is None or fixture == next_fixture:
            raise RuntimeError("The match did not publish the substitution, summary and next fixture")
        self.capture("desk-after-match", "DeskScreen", "Return to the desk after publishing the round")

    def save_and_reopen(self):
        view = self.window.career.view()
        self.key("F7")
        self.type("After round one")
        self.capture("save-career", "SaveScreen", "Press F7 and type a name for the career")
        self.key("Return")
        if self.require("DeskScreen").model.unsaved:
            raise RuntimeError("The career did not save")
        self.key("F10")
        self.capture("quit", "QuestionScreen", "Press F10 after saving")
        self.key("Y")
        self.start()
        self.capture("continue-career", "StartScreen", "Reopen the window over the same temporary save folder")
        self.key("Return")
        if self.require("DeskScreen").model.view() != view:
            raise RuntimeError("The reopened career differs from the saved career")
        self.capture("reopened-desk", "DeskScreen", "Continue the saved career at its next fixture")
        self.key("F3")
        self.capture("saved-goals", "RecordingsScreen", "Press F3 on the reopened desk")
        self.key("Escape")
        self.key("F4")
        self.capture("saved-summaries", "RecordingsScreen", "Press F4 on the reopened desk")
        self.key("Return")
        self.capture("reopened-summary", "BoardScreen", "Open the summary from the completed watched match")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--setup-only", action="store_true", help="capture setup and management without starting the worker")
    parser.add_argument("--platform", choices=("offscreen", "windows"), default="offscreen")
    parser.add_argument("--limit", type=float, default=900, help="seconds allowed per asynchronous step")
    args = parser.parse_args()
    os.environ["QT_QPA_PLATFORM"] = args.platform
    sys.path.insert(0, str(ROOT))

    from PySide6.QtWidgets import QApplication
    from goal2.desktop import data_setup
    from goal2.ui import theme

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "images").mkdir(exist_ok=True)
    app = QApplication([])
    theme.install(app)
    with TemporaryDirectory(prefix="goal2-manual-") as folder:
        offered = Path(folder) / "source"
        offered.mkdir()
        for name, _ in data_setup.TEMPLATE_MANIFEST:
            shutil.copy2(args.cache / name, offered / name)
        capture = Capture(app, data_setup.Paths(Path(folder) / "user"), offered, args.out, args.limit)
        try:
            desk = capture.setup()
            capture.management(desk)
            if not args.setup_only:
                capture.match(desk)
                capture.save_and_reopen()
        finally:
            if capture.window is not None:
                capture.window.leave()
                app.processEvents()
        with (args.out / "image-provenance.tsv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(("screen", "image", "route", "reached", "png_sha256"))
            writer.writerows(capture.rows)


if __name__ == "__main__":
    main()
