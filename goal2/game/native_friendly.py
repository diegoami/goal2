"""[designed: owner, 2026-12-11, #509 gap 3; T332] The standalone friendly on a native new game, with no template.

The standalone friendly (S02's **F**, `goal2/ui/friendly.py`) used to play on the template career, a game read from the
E010 half-time savestate. Here it plays on a private native new game (`native_new_game.new_game`, upstream T143): the
vendored `Match` writes the friendly's fixture record at the game's fixture cursor ([A923]+0x26, `Fixture.index` None
there) and plays it on the sealed port under PyPy, as every watched match plays (#500). The new game is private: it is
never a career, never saved, and its overwritten fixture slot never leaves the engine process.

[measured: main session, 2026-12-11, vendored engine of a02bfa01] A native new game at DOS 1992-03-04 with country 37
chosen plays a friendly 37 v 23 at its cursor (1361) to full time under PyPy: 4231 ticks, 2 goals, a half time, a
substitution decision and the full time (`goal2/tests/test_native_friendly_t332.py` plays one through the window's
bridge).

The engine process receives the game as `document(...)`, through the same `open` request as a session save; the engine
server tells them apart by the document's format (`is_document`).
"""
from __future__ import annotations

import json
from types import SimpleNamespace

FORMAT = "goal2-native-friendly"
_PREFIX = b'{"format":"' + FORMAT.encode("ascii") + b'"'


def document(state, managed, captain) -> bytes:
    """The native friendly's game for the engine process: the native new game's state, the managed country (the
    chosen one) and the captain (a player word, or 0 for the original's own pick at kick-off)."""
    if not isinstance(state, dict):
        raise ValueError("a native new game's state is required")
    _integer(managed, 1, 128, "managed country")
    _integer(captain, 0, 3060, "captain")
    return json.dumps({"format": FORMAT, "managed": managed, "captain": captain, "state": state},
                      separators=(",", ":"), allow_nan=False).encode("utf8")


def is_document(raw) -> bool:
    return bytes(raw[:len(_PREFIX)]) == _PREFIX


class NativeFriendly:
    """The engine process's open native friendly: its state and who plays it."""

    def __init__(self, raw):
        if not is_document(raw):
            raise ValueError("not a native friendly")
        value = json.loads(bytes(raw).decode("utf8"))
        if not isinstance(value, dict) or set(value) != {"format", "managed", "captain", "state"}:
            raise ValueError("invalid native friendly")
        _integer(value["managed"], 1, 128, "managed country")
        _integer(value["captain"], 0, 3060, "captain")
        self.state, self.managed, self.captain = value["state"], value["managed"], value["captain"]

    def player(self):
        """What `watched_match._drive_match` reads of the game: the managed country, the captain, the twenty."""
        return SimpleNamespace(managed_country=self.managed, captain=self.captain, squad_capacity=20)

    def image(self, fixture):
        """A fresh image of the new game for `fixture`: a friendly of the managed country against another, at the
        game's own fixture cursor."""
        from goal2.engine.original_match import Fixture, Image
        from goal2.game import engine_tables
        if not isinstance(fixture, Fixture):
            raise ValueError("a source Fixture is required")
        image = Image.from_state(self.state, engine_tables.load())
        check_fixture(fixture, self.managed, image.fixture_index())
        return image


def check_fixture(fixture, managed, cursor):
    """[designed: T332] A native friendly is kind 1 between two distinct countries, the managed one among them, at the
    new game's fixture cursor (so no index is invented)."""
    for value, name in ((fixture.first, "first country"), (fixture.second, "second country")):
        _integer(value, 1, 128, name)
    if fixture.kind != 1 or fixture.first == fixture.second:
        raise ValueError("a native friendly is a friendly between two distinct countries")
    if managed not in (fixture.first, fixture.second):
        raise ValueError("managed country must be a fixture endpoint")
    if fixture.index != cursor:
        raise ValueError(f"a native friendly plays at the new game's fixture cursor {cursor}, not {fixture.index}")


def game_state(image, managed):
    """The window's view of the new game, as `prematch_view.display_state` makes one from native memory: the records,
    the managed country's twenty (its first eleven the eleven) and the memory, with no campaign."""
    from goal2.game.state import GameState
    countries = image.countries()
    squad = image.squad(managed)
    return GameState(image.players(), countries, managed, list(squad), image.rd(0x7B62), image.rd(0x8336), {}, b"",
                     image.memory_component(), starting_eleven=list(squad[:11]),
                     country_tactics=countries[managed][0x2D])


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}")
