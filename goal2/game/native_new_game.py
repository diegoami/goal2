"""[designed: T328, #509] A native new career's start: the clock, the country browser's worlds and the career's state.

The vendored `route.new_game` (upstream T143, T327) builds the original's one-manager game at its first manager menu
from GOAL.DAT and the vendored tables, with no template and no Unicorn. S04 uses it three times, all at one date and
time (`Clock`):

- the browser's world, a new game with `BROWSE[0]` chosen, gives the list, the ranks and every country's card;
- a second world with `BROWSE[1]` chosen gives `BROWSE[0]`'s own card, which the first shows as the human's;
- the career is the new game with the player's country and manager's name.

[measured: main session, 2026-12-10, vendored 8255673f] Two new games at the same date and time that differ in the
country chosen differ only in the two chosen countries' manager bytes, the managed pool from player 2561, the managed
fixtures' marks, three bytes of the game block and one of DS:A91F. So a country's card in a world where another country
is chosen is its card before the choice, as the original's browser shows it (t156-005-country-holland.png: each
country with its own manager); the chosen country's card differs in its manager and its skill fields
(`goal2/tests/test_ui_native_new_career_t328.py` visits both).
"""
from __future__ import annotations

import datetime
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from goal2.engine.original_match.image import GAME_PTR, Image

ROOT = Path(__file__).resolve().parents[2]
MODULE = "goal2.game.native_new_game"
TIMEOUT_S = 600

# [designed: T328] The countries chosen in the browser's two worlds: GOAL.DAT's first two (Albania, Austria).
BROWSE = (1, 2)


@dataclass(frozen=True, slots=True)
class Clock:
    """The DOS date and time one new career starts from, read once when S04 opens."""
    date: datetime.date
    time: tuple[int, int, int, int]


def dos_year(start_year):
    """[derived: upstream NG-9, F033; T327's test: DOS 1992 starts the 1994 season] The DOS year whose new game starts
    `start_year`'s season: the game's season is the DOS year + 1 made even, so S03's even start year less two maps back
    to it. The two seasons proved press by press, 1990 and 1992 (upstream E042), are of this form."""
    if type(start_year) is not int or start_year % 2:
        raise ValueError('A native new game starts in an even year.')
    return start_year - 2


def clock(start_year, now=None):
    """[designed: T328; F032 Randomize seeds DS:7B62 from DOS's time] The clock of a new career: today's month and day
    in `dos_year(start_year)` (28 February for 29 February) and the time now, to the hundredth."""
    now = datetime.datetime.now() if now is None else now
    year = dos_year(start_year)
    day = now.day if (now.month, now.day) != (2, 29) else 28
    return Clock(datetime.date(year, now.month, day),
                 (now.hour, now.minute, now.second, now.microsecond // 10000))


def new_games(goal_dat, at, games):
    """[designed: T328; owner, 2026-11-01, #500: the sealed port plays under `engine_python()`, never in the UI's
    process] The vendored native new games at `at` (a Clock), one per (country, manager's name) of `games`, made in one
    worker process under PyPy from the GOAL.DAT at `goal_dat` (a path), as goal2's states. A refused name or country
    raises ValueError with the new game's own words."""
    return _request(goal_dat, at, games)['states']


def _request(goal_dat, at, games, *, welcome=False):
    from goal2.game.engine_python import worker_command
    request = {"goal_dat": str(goal_dat), "date": at.date.isoformat(), "time": list(at.time),
               "games": [[country, name] for country, name in games], "welcome": welcome}
    result = subprocess.run(worker_command(MODULE), cwd=ROOT, input=json.dumps(request).encode("utf8"),
                            capture_output=True, timeout=TIMEOUT_S)
    if result.returncode != 0:
        raise RuntimeError(f"the native new game failed: {result.stderr.decode('utf8', 'replace')[-2000:]}")
    reply = json.loads(result.stdout.decode("utf8"))
    if "error" in reply:
        raise ValueError(reply["error"])
    return reply


def new_game(goal_dat, at, country, manager_name=""):
    """One native new game (`new_games`) with `country` chosen and the manager's name."""
    return new_games(goal_dat, at, [(country, manager_name)])[0]


def new_game_with_bulletins(goal_dat, at, country, manager_name):
    """[designed: S05, v0.2 carryover audit] Return the career and the news its startup actually presents."""
    reply = _request(goal_dat, at, [(country, manager_name)], welcome=True)
    return reply['states'][0], reply['bulletins']


def _capture_welcome(goal_dat, tables, clock_date, time, country, manager_name):
    """Observe the sealed startup's existing key waits and decode their completed pages."""
    from goal2.engine.original_match.image import MEM_BASE, state_of
    from goal2.engine.original_match.machine import MEM_SIZE
    from goal2.engine.original_match.news import capture_news_page, news_pages
    from goal2.engine.original_match.port import newgame
    from goal2.engine.original_match.route import NAME_LENGTH, NEW_GAME_LOAD, TICKS_PER_SECOND
    from goal2.game.bulletin_view import bulletin_columns

    if not (len(manager_name) <= NAME_LENGTH and all(0x20 <= ord(c) < 0x7F for c in manager_name)):
        raise ValueError(f"the manager's name is at most {NAME_LENGTH} printable ASCII characters: {manager_name!r}")

    pages = []

    class WelcomePause(newgame.Pauses):
        def press(self, machine, keys, site):
            if site == self.SITE:
                rows, = news_pages(capture_news_page(machine))
                pages.append(bulletin_columns(lambda row, left, right: rows[row][left:right + 1]))
            return super().press(machine, keys, site)

    hour, minute, second, hundredth = time
    tick = int((hour * 3600 + minute * 60 + second + hundredth / 100) * TICKS_PER_SECOND)
    keys = [newgame.Choose(country), *map(ord, manager_name), 0x0D, WelcomePause()]
    machine, _, site = newgame.to_menu(tables, goal_dat, load=NEW_GAME_LOAD, year=clock_date.year,
                                      tick=tick, time=time, keys=keys)
    if site != '000E:75D1':
        raise ValueError(f'the new game stopped at {site} before the first manager menu')
    image = Image.__new__(Image)
    image.header, image.memory = bytes(MEM_BASE), bytearray(machine.read(0, MEM_SIZE))
    image.load, image.tables, image.DS = machine.load, tables, machine.DS
    return state_of(image, tables), pages


def worlds(goal_dat, at, tables):
    """The browser's two worlds, `BROWSE`'s countries chosen with the game's own names, as images."""
    return [Image.from_state(state, tables) for state in new_games(goal_dat, at, [(c, "") for c in BROWSE])]


def browser_world(worlds, country):
    """The world whose card of `country` is the card before any choice: the first, unless `country` is its chosen one."""
    first, second = worlds
    return second if country == BROWSE[0] else first


def season(image):
    """The game record's season word +0x3A and stage byte +0x3C. [confirmed: upstream T143 tests/test_port_new_game.py
    ThroughTitleStructure at 8255673f; F025]"""
    game = image.far(GAME_PTR)
    return int.from_bytes(image.memory[game + 0x3A:game + 0x3C], 'little'), image.memory[game + 0x3C]


def main():
    """The worker: a request on stdin (`new_games`'), the states or the refusal on stdout."""
    from goal2.engine.original_match import route
    from goal2.game import engine_tables
    request = json.loads(sys.stdin.buffer.read().decode("utf8"))
    goal_dat = Path(request["goal_dat"]).read_bytes()
    tables = engine_tables.load()
    try:
        if request.get('welcome'):
            (country, name), = request['games']
            state, bulletins = _capture_welcome(goal_dat, tables, datetime.date.fromisoformat(request['date']),
                                                tuple(request['time']), country, name)
            reply = {'states': [state], 'bulletins': bulletins}
        else:
            states = [route.new_game(goal_dat, tables, date=request["date"], time=tuple(request["time"]),
                                     country=country, manager_name=name) for country, name in request["games"]]
            reply = {"states": states}
    except ValueError as exc:
        reply = {"error": str(exc)}
    sys.stdout.buffer.write(json.dumps(reply, separators=(",", ":")).encode("utf8"))


if __name__ == "__main__":
    main()
