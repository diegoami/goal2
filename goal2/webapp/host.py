"""[designed: T393, #1130] The Python side of the web app, in the page's Web Worker under Pyodide (static/worker.js).

One `Host` holds the player's GOAL.DAT and career and answers the page's requests; every answer is JSON-able. The rules, the names and the
card's fields are the desktop's own readers: no career rule is copied here. There is no child process in a browser, so the engine is called
where the desktop sends a request to its PyPy worker.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

SHIRTS = 0x9D80         # [confirmed: F008/F002, original 1771:157D; T200] three colours a country, as goal2/ui/kits.py's TABLE


class Host:
    REQUESTS = ("load", "opening", "browse", "card", "start", "desk")

    def __init__(self, folder):
        self.goal_dat_path = Path(folder) / "GOAL.DAT"
        self.goal_dat = self.tables = self.clock = self.career = None
        self.worlds = {}

    def request(self, name, text="{}"):
        """The page's entry: a request's name and its arguments as JSON; the answer, or {"error": why}, as JSON."""
        if name not in self.REQUESTS:
            raise ValueError(f"unknown request {name!r}")
        try:
            answer = getattr(self, name)(**json.loads(text))
        except ValueError as exc:       # the readers' and the engine's own refusals, in words for the player
            answer = {"error": str(exc)}
        return json.dumps(answer, ensure_ascii=False)

    def load(self):
        """Check the GOAL.DAT the page put at `goal_dat_path` [confirmed: F002 R001, its size and SHA-256]. `compiled`: whether the engine runs with
        its compiled part (T394); without it the results are the same and slower."""
        from goal2.data import goaldat
        from goal2.engine.original_match.port import _compiled
        from goal2.game import engine_tables
        data = self.goal_dat_path.read_bytes()
        goaldat.load(data)              # refuses any other file
        self.goal_dat, self.tables = data, engine_tables.load()
        self.worlds, self.career = {}, None
        return {"ok": True, "compiled": _compiled.native is not None}

    @staticmethod
    def _start_year(year):
        """[confirmed: NG-9, 1771:9B85] The clock's year + 1, rounded up to even."""
        if type(year) is not int or not 1980 <= year <= 2099:
            raise ValueError("The starting year must be from 1980 to 2099.")    # the years DOS's clock answers (NG-9)
        return year + 1 + (year + 1) % 2

    def opening(self, year):
        """S03's line: the start year and its first competition for the clock's `year`."""
        from goal2.desktop.model import STAGES
        from goal2.game.campaign import opening_calendar
        start = self._start_year(year)
        return {"start": start, "competition": STAGES[opening_calendar(start)[1]]}

    def _state(self, country, name=""):
        from goal2.engine.original_match import route
        return route.new_game(self.goal_dat, self.tables, date=self.clock.date.isoformat(), time=self.clock.time, country=country,
                              manager_name=name)

    def _world(self, country):
        """[designed: T328, native_new_game.browser_world] The world whose card of `country` is the card before any choice. The second
        world serves one country only, so it is made when that country is looked at."""
        from goal2.engine.original_match.image import Image
        from goal2.game.native_new_game import BROWSE
        chosen = BROWSE[1] if country == BROWSE[0] else BROWSE[0]
        if chosen not in self.worlds:
            self.worlds[chosen] = Image.from_state(self._state(chosen), self.tables)
        return self.worlds[chosen]

    def browse(self, year, now):
        """S04's list for the clock's `year`: both orders and the shirts. `now` is the page's local time, ISO, the career's clock."""
        from goal2.desktop.native_countries import GROUP, native_countries, ordered
        from goal2.game import native_new_game
        self.clock = native_new_game.clock(self._start_year(year), datetime.datetime.fromisoformat(now))
        self.worlds = {}
        image = self._world(None)
        rows = native_countries(image)
        shirts = [image.rd(SHIRTS + 3 * row[0], 1) for row in rows]
        return {"group": GROUP, "countries": [dict(number=row[0], name=row[1], world=row[2], continental=row[4], shirt=shirt)
                                              for row, shirt in zip(rows, shirts)],
                "by_world": [row[0] for row in ordered(rows, False)], "by_continent": [row[0] for row in ordered(rows, True)]}

    def card(self, country):
        """The country card's fields and the career's first match with that country."""
        from goal2.desktop.native_countries import native_first_match
        from goal2.desktop.native_team_info import read_card
        from goal2.game.country_card import CODE_LINE, characteristic_view
        image = self._world(country)
        card = read_card(image, country)
        traits = card["characteristics"]
        return {"name": card["name"], "status": card["status"], "skill": card["skill"] or "", "manager": card["manager"],
                "world": card["world"], "top_world": card["top_world"], "continent": card["continent"],
                "continental": card["continental"], "top_continental": card["top_continental"], "formation": card["formation"],
                "strips": card["strips"], "eleven": [[code, CODE_LINE.get(code, "unknown")] for code in card["eleven"]],
                "skills": [[bar["line"], bar["cells"]] for bar in card["team_skills"]["bars"]],
                "team_tactics": card["team_tactics"], "player_defaults": card["player_defaults"],
                "averages": [[row["field"], row["text"]] for row in traits["numbers"]],
                "characteristics": [[row["field"], cells] for row, cells in
                                    zip(traits["descriptors"], characteristic_view(traits["descriptors"]))],
                "first": native_first_match(image, country)}

    def start(self, country, name):
        """A career: the native new game with the player's country and name at the browser's clock; the news it opens with."""
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.native_new_game import _capture_welcome
        from goal2.game.season_publication import SeasonCampaign
        name = name.strip()
        if not name:
            raise ValueError("Type the manager's name.")
        if self.clock is None:
            raise ValueError("Choose the country first.")
        state, pages = _capture_welcome(self.goal_dat, self.tables, self.clock.date, self.clock.time, country, name)
        self.career = NativeSaveOwner(SeasonCampaign.new_career(state))
        self.worlds = {}
        return {"pages": pages}

    def desk(self):
        """S06: the manager's desk of the open career."""
        from goal2.desktop.core_roles import role_code
        from goal2.desktop.model import CHAMPIONSHIPS, CONTINENTS, MANAGER, PHASES, STAGES, WORLD_CUP
        if self.career is None:
            raise ValueError("No career is open.")
        view = self.career.desk_view(data_path=self.goal_dat_path)
        championship = {name.casefold(): CHAMPIONSHIPS[number] for number, name in CONTINENTS.items()}
        if view.stage in PHASES:        # as goal2/ui/native_desk.py
            title = WORLD_CUP if view.stage >= 5 else championship.get(view.team.continent.casefold(), STAGES[view.stage])
            phase = view.stage_word.strip()
        else:
            title, phase = STAGES.get(view.stage, view.stage_word), ""

        def country(team):
            return dict(name=team.name, world=team.world_rank, continent=team.continent, continental=team.continent_rank)
        campaign = self.career.campaign
        return {"year": view.year, "title": title, "phase": phase, "manager": view.manager.name.strip() or MANAGER, "rating": view.rating,
                "number": view.manager.number, "team": country(view.team), "sacked": view.sacked,
                "opponent": None if view.fixture is None else {**country(view.fixture.opponent), "kind": view.fixture.text},
                "squad": [[role_code({"position": row.position, "code": row.code}), row.line, row.name] for row in view.squad + view.extras],
                "capacity": campaign.squad_capacity, "free": campaign.extra_squad.count(None)}
