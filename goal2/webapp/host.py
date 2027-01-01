"""[designed: T393, #1130] The Python side of the web app, in the page's Web Worker under Pyodide (static/worker.js).

One `Host` holds the player's GOAL.DAT and career and answers the page's requests; every answer is JSON-able. The rules, the names and the
card's fields are the desktop's own readers: no career rule is copied here. There is no child process in a browser, so the engine is called
where the desktop sends a request to its PyPy worker.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from goal2.game import rust_match

SHIRTS = 0x9D80         # [confirmed: F008/F002, original 1771:157D; T200] three colours a country, as goal2/ui/kits.py's TABLE


def page_card(shown, player):
    """A player's card (goal2/game/player_card.py) as the page draws it."""
    fields = ("full_name", "age", "caps", "goals", "height", "foot", "position", "club_position", "cards", "readiness", "skills", "tactics", "mark")
    return dict({name: shown[name] for name in fields}, player=player, code=shown["role"], line=shown["line"], stars=shown["performance_bar"],
                characteristics=[[name, word, bar] for name, word, bar, _ in shown["characteristics"]])


def team_page(image, country, opponent):
    """S10's page of `country`: its card's fields and the eight settings."""
    from goal2.core import views
    from goal2.desktop.native_team_info import read_card
    from goal2.game.country_card import characteristic_view
    card = read_card(image, country)
    traits = card["characteristics"]
    return {"country": card["name"], **{name: card[name] for name in ("status", "manager", "formation", "strips", "world", "top_world",
                                                                      "continent", "continental", "top_continental")},
            "skill": card["skill"] or "", "opponent": opponent,
            "skills": [[bar["line"], bar["cells"]] for bar in card["team_skills"]["bars"]],
            "averages": [[row["field"], row["text"]] for row in traits["numbers"]],
            "characteristics": [[row["field"], cells] for row, cells in zip(traits["descriptors"], characteristic_view(traits["descriptors"]))],
            "tactics": [{name: row[name] for name in ("element", "name", "word")} for row in views.team_tactics(image, country)["rows"]]}


def rust_engine():
    """[designed: owner, 2026-12-28, step 6] Play the season's matches in Rust when the page loaded the engine and goal2's engine files are
    the ones it was proven against (goal2/game/rust_match.py). Returns which engine plays."""
    try:
        from js import goal2Kit
        from pyodide.ffi import to_js
    except ImportError:
        return "python"                  # outside the browser, or the page has no Rust engine
    if not goal2Kit:
        return "python"
    record = json.loads((Path(__file__).parent / "engine" / "rust.json").read_text(encoding="utf8"))
    return "rust" if rust_match.install(rust_match.BrowserBackend(goal2Kit, to_js), record["engine"]) else "python"


class Host:
    REQUESTS = ("load", "opening", "browse", "card", "start", "desk", "squad", "position", "own_tactic", "pick", "move", "fill", "assistant",
                "team", "team_tactic", "fixtures", "watch", "friendly", "opponents", "opponent", "save", "not_kept", "open", "close",
                "round", "menu", "kick_off", "play", "answer", "finish", "leave", "record", "opponent_trial",
                "match_view", "match_command", "match_receipt", "opponent_policy_view", "opponent_policy_command")

    DURING = ("kick_off", "play", "answer", "finish", "leave", "load", "record", "match_view", "match_command", "match_receipt",
              "opponent_policy_view", "opponent_policy_command")
    AT_MENU = ("menu", "squad", "position", "own_tactic", "pick", "move", "team", "team_tactic", "opponent_trial")

    def __init__(self, folder, opponent_arm=None):
        self.goal_dat_path = Path(folder) / "GOAL.DAT"
        self.goal_dat = self.tables = self.clock = self.career = None
        self.worlds = {}
        self.day = None                 # the round being played (match.py)
        self.match_side = None          # lazily bind the human capability, only when requested
        self.assisted = None            # the campaign and the revision the assistant left, for a second request on the same page (T183l)
        self.opponent_arm = opponent_arm
        self.engine = "python" if opponent_arm is not None else rust_engine()     # which engine plays the matches

    def request(self, name, text="{}"):
        """The page's entry: a request's name and its arguments as JSON; the answer, or {"error": why}, as JSON."""
        if name not in self.REQUESTS:
            raise ValueError(f"unknown request {name!r}")
        previous_day = self.day
        try:
            if self.day is not None and name not in self.DURING and not (name in self.AT_MENU and self.day.at_menu):
                raise ValueError("Finish the round first.")
            answer = getattr(self, name)(**json.loads(text))
        except ValueError as exc:       # the readers' and the engine's own refusals, in words for the player
            answer = {"error": str(exc)}
        if self.match_side is not None:
            if self.day is not previous_day:
                self.match_side.invalidate(None)
                self.match_side = None
            elif "error" not in answer and name in ("kick_off", "play", "answer", "finish", "position", "own_tactic", "pick", "move", "team_tactic"):
                self.match_side.invalidate(self.day)
        if self.opponent_arm is not None and "error" not in answer:
            self._opponent_report(name, answer)
        if self.career is not None:
            answer["unsaved"] = self.career.unsaved or self.day is not None     # a round being played is lost with the page, too
        return json.dumps(answer, ensure_ascii=False)

    def _opponent_report(self, name, answer):
        if name.startswith("match_") or name.startswith("opponent_policy_"):
            return                    # these routes carry only the versioned projection or receipt
        trial = self.day.trial if self.day else None
        if trial is None or trial.match is None:
            answer["opponent_readback"] = None
        elif self.day.at_menu and name in ("round", "menu", "opponent_trial", "team", "team_tactic"):
            answer["opponent_readback"] = trial.report("pre_match")
        elif answer.get("stop"):
            answer["opponent_readback"] = trial.report(answer["stop"]["context"])
        elif answer.get("frames") and not trial.reported_live:
            trial.reported_live = True
            answer["opponent_readback"] = trial.report("play")

    def opponent_trial(self, identity=None):
        """[designed: Lab #2] Bind the proof build's own action to the held stop."""
        from goal2.webapp.match import Refused
        if self.opponent_arm is None or self.day is None or not self.day.at_menu:
            raise Refused("The opposing trial is unavailable.")
        return {"opponent_receipt": self.day.trial.submit(identity)}

    def match_view(self):
        """[designed: Lab #3] The human controller is bound by the held fixture."""
        if self.day is None or self.day.fixture.watched:
            return {"view": None}
        if self.match_side is None:
            from goal2.webapp.match_contract import BrowserSide
            self.match_side = BrowserSide()
        view = self.match_side.view(self.day)
        return {"view": view.to_wire() if view else None}

    def match_command(self, command=None):
        from goal2.game.match_contract import SideDispatcher
        if self.day is None or self.day.fixture.watched or self.match_side is None:
            return {"receipt": SideDispatcher._reply("expired", reason="decision_changed")}
        return {"receipt": self._round(lambda day: self.match_side.submit(day, command))}

    def match_receipt(self, session=None, action_id=None):
        side = self.match_side
        return {"receipt": side.receipt(action_id) if side is not None and side.dispatch.session == session else None}

    def opponent_policy_view(self):
        trial = self.day.trial if self.opponent_arm is not None and self.day is not None else None
        return {"view": trial.policy_view() if trial is not None else None}

    def opponent_policy_command(self, command=None):
        from goal2.game.match_contract import SideDispatcher
        trial = self.day.trial if self.opponent_arm is not None and self.day is not None else None
        receipt = trial.policy_submit(command) if trial is not None else SideDispatcher._reply("expired", reason="decision_changed")
        return {"receipt": receipt}

    def load(self):
        """Check the GOAL.DAT the page put at `goal_dat_path` [confirmed: F002 R001, its size and SHA-256]. `compiled`: whether the engine runs with
        its compiled part (T394); without it the results are the same and slower."""
        from goal2.data import goaldat
        from goal2.engine.original_match.port import _compiled
        from goal2.game import engine_tables
        data = self.goal_dat_path.read_bytes()
        goaldat.load(data)              # refuses any other file
        self.goal_dat, self.tables = data, engine_tables.load()
        self.leave()
        self.worlds, self.career = {}, None
        return {"ok": True, "compiled": _compiled.native is not None, "engine": self.engine}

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
        from goal2.game import native_new_game
        self.clock = native_new_game.clock(self._start_year(year), datetime.datetime.fromisoformat(now))
        self.worlds = {}
        return self._ranking(self._world(None))

    @staticmethod
    def _ranking(image):
        """The 128 countries of a world, and their order by continent and in the world."""
        from goal2.desktop.native_countries import GROUP, native_countries, ordered
        from goal2.game.difficulty import level
        from goal2.ui.panels import CONTINENT_COLOUR
        rows = native_countries(image)
        shirts = [image.rd(SHIRTS + 3 * row[0], 1) for row in rows]
        return {"group": GROUP, "countries": [dict(number=row[0], name=row[1], world=row[2], continental=row[4], shirt=shirt,
                                                    colour=CONTINENT_COLOUR[row[3]], level=level(row[2], row[4], row[3]))
                                              for row, shirt in zip(rows, shirts)],
                "by_world": [row[0] for row in ordered(rows, False)], "by_continent": [row[0] for row in ordered(rows, True)]}

    def card(self, country):
        """The country card's fields and the career's first match with that country."""
        from goal2.desktop.native_countries import native_first_match
        image = self._world(country)
        return dict(self._team_card(image, country), first=native_first_match(image, country))

    @staticmethod
    def _team_card(image, country):
        from goal2.desktop.native_team_info import read_card
        from goal2.game.country_card import CODE_LINE, characteristic_view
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
                                    zip(traits["descriptors"], characteristic_view(traits["descriptors"]))]}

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
        campaign = self._campaign()
        view = self.career.desk_view(data_path=self.goal_dat_path)
        from goal2.ui.panels import CONTINENT_COLOUR
        continent = {name.casefold(): number for number, name in CONTINENTS.items()}
        championship = {name: CHAMPIONSHIPS[number] for name, number in continent.items()}
        if view.stage in PHASES:        # as goal2/ui/native_desk.py
            title = WORLD_CUP if view.stage >= 5 else championship.get(view.team.continent.casefold(), STAGES[view.stage])
            phase = view.stage_word.strip()
        else:
            title, phase = STAGES.get(view.stage, view.stage_word), ""

        def country(team):
            return dict(name=team.name, world=team.world_rank, continent=team.continent, continental=team.continent_rank,
                        colour=CONTINENT_COLOUR.get(continent.get(team.continent.casefold()), 7))
        # `kind`: the banner of the title, a continent's number or the World Cup's (goal2/ui/panels.py)
        return {"year": view.year, "kind": "world" if title == WORLD_CUP else next((number for number, name in CHAMPIONSHIPS.items() if name == title), None), "title": title, "phase": phase, "manager": view.manager.name.strip() or MANAGER, "rating": view.rating,
                "number": view.manager.number, "team": country(view.team), "sacked": view.sacked,
                "opponent": None if view.fixture is None else {**country(view.fixture.opponent), "kind": view.fixture.text},
                "squad": [[role_code({"position": row.position, "code": row.code}), row.line, row.name] for row in view.squad + view.extras],
                "capacity": campaign.squad_capacity, "free": campaign.extra_squad.count(None), "save": self.career.save_name}

    # -- the squad (S08, S09) ------------------------------------------------------------------------------------------
    def _campaign(self):
        if self.career is None:
            raise ValueError("No career is open.")
        return self.career.campaign

    def _model(self):
        from goal2.desktop.native_squad_model import NativeSquadModel
        return NativeSquadModel(self._campaign(), self.goal_dat_path)

    def _edit(self, action, result):
        """Publish one engine edit on the career, as the desktop does with its worker's reply; the original's refusal, in words, or None."""
        from goal2.desktop.native_squad_model import REFUSALS
        campaign = self._campaign()
        if result.get("refusal") is not None:
            return REFUSALS[result["refusal"]]
        campaign.publish_management(result["state"], action=action, revision=campaign.revision, input_hash=result["input_hash"],
                                    output_hash=result["output_hash"])
        return None

    def squad(self, said=None):
        """S08: the twenty and the extra places, the pool, and every player's card. `said`: what the last edit has to say. At the menu before a
        match this and the edits below are those of the held match, made by its engine; the career has them once the round is published."""
        if self.day is not None:
            return self.day.squad(said or "")
        from goal2.game.player_card import card
        model = self._model()

        def row(source):
            if source["id"] is None:
                return None
            return dict(page_card(card(model.state, source["id"], model.goaldat), source["id"]), code=source["role"], line=source["line"])
        view = model.view()
        rows = view["players"][:20]
        for word in model.campaign.extra_squad:
            rows.append(next((row for row in view["players"][20:] if row["id"] == word), {"id": None}))
        return {"country": view["country_name"], "capacity": model.campaign.squad_capacity, "squad": [row(source) for source in rows],
                "pool": [row(source) for source in model.pool_view()["reserves"]], "said": said or ""}

    def position(self, player, key):
        """R, the next position, R- the one before, or C, the club position."""
        from goal2.game.native_position import edit_position
        if self.day is not None:
            return self.squad(self.day.change(lambda model: model.club_position(player) if key == "C" else model.set_position(player, -1 if key == "R-" else 1)))
        return self.squad(self._edit("player-position", edit_position(self._campaign().state, player, key)))

    def own_tactic(self, player, element):
        """The next step of a line of his own tactics; line 5, at the menu before a match, is the man he marks."""
        from goal2.game.native_own_tactic import cycle_own_tactic
        if self.day is not None:
            return self.squad(self.day.change(lambda model: model.step_mark(player) if element == 5 else model.own_tactic(player, element)))
        return self.squad(self._edit("player-tactic", cycle_own_tactic(self._campaign().state, player, element)))

    def _pool_refusal(self, player):
        """[confirmed: F031/DEA6] The original's own gate on a pool player: no change of squad during the finals or on tour."""
        from goal2.desktop.native_squad_model import REFUSALS
        from goal2.game.native_roster_move import check_pool_pick
        return REFUSALS.get(check_pool_pick(self._campaign().state, player)["refusal"])

    def pick(self, player):
        """The first Enter on a pool player."""
        if self.day is not None:
            return {"said": ""}
        return {"said": self._pool_refusal(player) or ""}

    def move(self, first, second):
        """The second Enter. A player of an extra place is a pool word that the career holds beside the twenty [designed: T336], so he
        changes places with a pool player there, and with one of the twenty through the original's own exchange."""
        from goal2.game.native_roster_move import move_player
        if self.day is not None:
            pair = (first, second) if first in self.day.controller.view.squad else (second, first)
            return self.squad(self.day.change(lambda model: model.exchange(*pair)))
        campaign = self._campaign()
        extras = [word for word in (first, second) if word in campaign.extra_squad]
        if len(extras) != 1:
            return self.squad(self._edit("squad-move", move_player(campaign.state, first, second)))
        extra, other = extras[0], second if first == extras[0] else first
        place = campaign.extra_squad.index(extra)
        if other not in {row["id"] for row in self._model().view()["players"][:20]}:
            return self.fill(place, other)
        refused = self._edit("squad-move", move_player(campaign.state, other, extra))
        if refused is None:
            campaign.fill_extra(place, other)
        return self.squad(refused)

    def fill(self, place, player):
        """A pool player into an extra place [designed: T336]."""
        refused = self._pool_refusal(player)
        if refused is None:
            self._model().fill_extra(place, player)
        return self.squad(refused or "Extra place filled.")

    def assistant(self):
        """[confirmed: T183a/F031] A: the original assistant's twenty, as the desktop asks for it (goal2/game/native_assistant_job.py)."""
        from goal2.desktop.native_squad_model import REFUSALS, assistant_said
        from goal2.game import native_extended
        from goal2.game.season_worker import SeasonWorker
        campaign, worker = self._campaign(), SeasonWorker()
        worker.dispatch({"op": "season", "request": 1, "action": "open", "state": campaign.state})
        held, places = campaign.canonical_hash, campaign.squad_capacity - 20
        offer = worker.assistant({"op": "season_assistant", "request": 1, "action": "prepare", "input_hash": held,
                                  "prepared_page": self.assisted == (campaign, campaign.revision), "extra_places": places})
        if not offer["selection"]["allowed"]:
            return self.squad(REFUSALS[offer["selection"]["refusal"]])
        reply = worker.assistant({"op": "season_assistant", "request": 2, "action": "commit", "proposal": offer["proposal"]})
        extras = reply["selection"].get("extra_squad") if places else None
        if extras is not None:
            native_extended.validate(campaign.squad_capacity, extras, reply["state"])
        self._edit("select-twenty", {"state": reply["state"], "input_hash": held, "output_hash": reply["observation"]["output_hash"]})
        if extras is not None:
            campaign.set_extra_squad(extras)
        self.assisted = campaign, campaign.revision
        return self.squad(assistant_said(reply["selection"]))

    # -- the team's tactics (S10) --------------------------------------------------------------------------------------
    def team(self, said=""):
        from goal2.core import views
        from goal2.engine.original_match.image import Image
        from goal2.game.native_squad_menu import active_manager
        if self.day is not None:
            return dict(self.day.team(), said=said)
        image = Image.from_state(self._campaign().state, self.tables)
        opponent = views.desk(image)["opponent"]
        return dict(team_page(image, active_manager(image)[0], opponent["name"] if opponent else ""), said=said)

    def team_tactic(self, element):
        from goal2.game.native_team_tactic import toggle_team_tactic
        if self.day is not None:
            return self.team(self.day.change(lambda model: self.day.set_team_tactic(element)))
        self._edit("team-tactic", toggle_team_tactic(self._campaign().state, element))
        return self.team()

    # -- the fixture list (S11) ----------------------------------------------------------------------------------------
    def fixtures(self, said=""):
        from goal2.game.fixture_words import EDIT_NOTE, action
        from goal2.ui.panels import country_ink
        self._campaign()
        listing = self.career.fixture_list()
        rows = []
        for row in listing["rows"]:
            happens, enter, answer = action(row, True, True)
            rows.append({"number": row["fixture_id"], "watch": row["watch"], "own": row["own"], "kind": row["kind"], "kind_name": row["kind_name"],
                         "sides": [[row[side + "_name"], country_ink(row[side], row["own"] and row[side] == listing["managed"])] for side in ("first", "second")],
                         "happens": happens, "enter": enter, "answer": answer})
        return {"round": listing["round"], "rows": rows, "empty": listing.get("empty_text", ""), "note": EDIT_NOTE, "said": said}

    def watch(self, fixture):
        """Enter on another country's match: the original's tick [T356]."""
        from goal2.game.native_fixture_watch import toggle_fixture_watch
        campaign = self._campaign()
        watched = self.career.finish_fixture_watch(dict(toggle_fixture_watch(campaign.state, fixture), revision=campaign.revision))
        return self.fixtures("You will watch this match." if watched else "This match gets an automatic result.")

    def friendly(self, fixture, opponent=None):
        """Enter on the player's own friendly: cancelled, or arranged again with `opponent` [T357]."""
        from goal2.game.fixture_words import FRIENDLY_SAID
        from goal2.game.native_friendly_edit import edit_friendly
        campaign = self._campaign()
        outcome = self.career.finish_friendly_edit(dict(edit_friendly(campaign.state, fixture, opponent), revision=campaign.revision))
        return self.fixtures(FRIENDLY_SAID[outcome])

    def opponents(self):
        """The list a new opponent is picked from, and the player's own country, which cannot be picked. [confirmed: 1771:26B9, purpose 4; T424]"""
        from goal2.engine.original_match.image import Image
        image = Image.from_state(self._campaign().state, self.tables)
        own, = image.managed_countries()
        return {**self._ranking(image), "own": own}

    def opponent(self, country):
        """The card of a country on that list."""
        from goal2.engine.original_match.image import Image
        return self._team_card(Image.from_state(self._campaign().state, self.tables), country)

    # -- the round (S14 to S20) ------------------------------------------------------------------------------------------
    def _round(self, work):
        """One step of the round. One that fails ends it, and the career stays as it was before *play next game*; a refused answer does not."""
        from goal2.webapp.match import Refused
        if self.day is None:
            raise ValueError("No round is being played.")
        try:
            screens = work(self.day)
        except Refused:
            raise
        except Exception:
            self.leave()
            raise
        if isinstance(screens, list) and screens[-1]["screen"] == "desk":
            self.day = None
        return screens

    def round(self):
        """*Play next game*: the screens up to the first match, or to the desk when the round has none of the player's."""
        from goal2.data import goaldat
        from goal2.webapp.match import MatchDay
        if self.career is None:
            raise ValueError("No career is open.")
        if self.career.desk_view(data_path=self.goal_dat_path).sacked:
            raise ValueError("The manager has been dismissed.")
        from goal2.webapp.opponent_trial import OpponentTrial
        trial = OpponentTrial(self.opponent_arm) if self.opponent_arm is not None else None
        self.day = MatchDay(self.career, goaldat.load(self.goal_dat), self.goal_dat_path, trial)
        return {"screens": self._round(lambda day: day.begin())}

    def menu(self):
        """The menu before the match again, with what was changed there."""
        return {"screens": self._round(lambda day: [day.menu()])}

    def kick_off(self, captain=None):
        return {"screens": self._round(lambda day: day.kick_off(captain))}

    def play(self, count, key=None):
        return self._round(lambda day: day.play(count, key))

    def answer(self, **chosen):
        from goal2.webapp.match import Refused
        if (not {"decision", "action"} <= chosen.keys()
                or chosen.keys() - {"decision", "action", "player", "order", "pair", "element"}):
            raise Refused("Invalid match answer fields.")
        return self._round(lambda day: day.answer(**chosen))

    def finish(self):
        return {"screens": self._round(lambda day: day.finish())}

    def leave(self):
        """The round is given up: nothing of it is published."""
        if self.day is not None:
            self.day.close()
            self.day = None
        if self.match_side is not None:
            self.match_side.invalidate(None)
            self.match_side = None
        return {}

    # -- saved games (S02, S21) ----------------------------------------------------------------------------------------
    def _saved(self, path):
        from goal2.ui import saves
        name, when = saves.read_meta(path)
        return dict(self.career.summary(), name=name, saved=when.isoformat())

    def save(self, name):
        """The career as the desktop's save of that name (goal2/ui/saves.py). The worker hands the page the bytes of `file`; the page
        keeps them in the browser and says `not_kept` when it could not."""
        from goal2.ui import saves
        self._campaign()
        path = saves.write(self.career, self.goal_dat_path.with_name("saves"), name)
        return dict(self._saved(path), file=str(path))

    def record(self, name, goal):
        """[designed: T181, T398] A goal the page has shown, as the desktop's recording of that name (goal2/ui/replays.py), checked and written by the
        same code. The worker hands the page the bytes of `file`; the page keeps them in the browser."""
        from goal2.ui import replays
        path = replays.write(self.goal_dat_path.with_name("recordings"), "goal", name, goal)
        return {"name": replays.read(path)["name"], "file": str(path)}

    def not_kept(self):
        """The browser did not keep the last save: the career is unsaved again."""
        self._campaign()
        self.career.saved = None
        return {}

    def close(self):
        """Back to the title page: no career is open."""
        self.career = None
        return {}

    def open(self):
        """The save the page put beside GOAL.DAT, this browser's own or a file from the desktop, read by the desktop's validating loader."""
        from goal2.ui import saves
        path = self.goal_dat_path.with_name("save.g2game")
        if not saves.is_native(path):
            raise ValueError("This save is from goal2's first version, which this page cannot play.")
        self.career = saves.load(path, None, native=True)
        return self._saved(path)
