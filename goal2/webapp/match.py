"""[designed: T396, #1130] The match day of the web app, in the page's Web Worker: one round from the desk's *play next game* to its publication.

The desktop's own parts play it: NativeSeasonOwner enters the round, PrematchController holds the pre-match menu, NativeMatchDriver the match and
SeasonPublication the result. A browser has no child process, so `LocalEngine` answers in the place of the desktop's PyPy process; every packet is
checked by those parts as on the desktop. The page asks for a few pitch samples at a time and shows them at its own pace; it holds no rule.
"""
from __future__ import annotations

import json
import queue
import threading
import time
from types import SimpleNamespace

from goal2.desktop.native_match_model import (HeldModel, NativeEventNames, NativeRoundIdentity, SubstitutionOffers, asks_watch, stopped_card,
                                              substitution_text, suggested_captain, watched_state)
from goal2.engine.original_match.image import Image
from goal2.game.native_driver import NativeMatchDriver
from goal2.game.native_season import NativeSeasonOwner
from goal2.game.season import SeasonSession
from goal2.game.season_worker import SeasonRequestError, SeasonWorker, validate_request
from goal2.game.watched_jobs import MatchEngine

QUICK_STEP = .5         # seconds of a quick result before the page hears of it
ROLES = {2: "corner", 3: "penalty", 4: "free kick", 5: "goal kick"}     # [confirmed: F030, DS:0A29]
QUEUED = "Substitution requested. The bench opens at the next stoppage."
BENCH = ("half_time", "extra_time", "substitution", "pause")


class Refused(ValueError):
    """An answer the stop does not take: the match stands as it was. Any other error ends the round."""


class LocalEngine:
    """EngineProcess's season operations in this process: the same worker, its replies put as the pipe's reader puts them."""

    process = pid = None
    generation, cancel_deadline, busy = 0, 0, False

    def __init__(self, reply):
        self.reply, self.worker, self.requests = reply, None, 0

    @property
    def season_active(self):
        return self.worker is not None

    def season_open(self, state, *, keys=None, watch=False):
        self.worker = SeasonWorker()
        self._send("open", state=state, keys=keys, **({"watch": True} if watch else {}))

    def season_request(self, action, **values):
        if self.worker is None:
            raise ValueError("no live season; explicitly open a state/2")
        self._send(action, **values)

    def _send(self, action, **values):
        # as the pipe carries it: JSON, checked before it is sent
        header = json.loads(json.dumps(dict(op="season", request=self.requests + 1, action=action, **values), allow_nan=False))
        validate_request(header)
        self.requests += 1
        try:
            result = self.worker.dispatch(header)
        except Exception as exc:        # as goal2/game/engine_server.py: a refused request leaves the match as it was, any other failure ends it
            lost = not isinstance(exc, SeasonRequestError)
            if lost:
                self.worker = None
            self.reply("season_error", {"request": self.requests, "error": f"{type(exc).__name__}: {exc}", "lost": lost})
        else:
            self.reply("season", result)

    def close(self):
        self.worker = None


class LocalMatchEngine(MatchEngine):
    def __init__(self):
        self.engine = LocalEngine(self._reply)
        self.bridges, self.game, self.match, self._lock = [], None, None, threading.Lock()


class LocalSeason(NativeSeasonOwner):
    def __init__(self, career, *args, **options):
        career._match_engine = LocalMatchEngine()
        super().__init__(career, *args, **options)

    def close(self):
        """At once: there is no process to wait for, and a browser has no thread to wait with."""
        if self._closing:
            return
        self._closing, self._phase = True, "closing"
        if self.controller is not None:
            self.controller.detach()
        self.shared.release(self)
        self.shared.leave(self.owner, self)
        self._disposed.set()


class MatchDay(SubstitutionOffers):
    """One round. `begin`, `kick_off` and `finish` answer the screens to show, in order; `play` the next samples of the match, up to its next
    stop; `answer` the player's answer to that stop."""

    def __init__(self, career, goaldat, data_path):
        from goal2.game.season_publication import SeasonPublication
        campaign = career.campaign
        self.goaldat = goaldat
        self.owner = NativeRoundIdentity(goaldat, career.desk_view(data_path=data_path), campaign.name_intent)
        self.publication, self.revision = SeasonPublication(campaign), campaign.revision
        self.squad_capacity, self.name_intent = campaign.squad_capacity, dict(campaign.name_intent)     # HeldModel reads both
        self.earlier = []               # the round's observations up to each watched match: each holds only what was played since the one before
        self.entry = self.results = self.driver = self.names = self.model = self.view = None
        self.wanted = None              # what a pause was asked for: "bench" or "substitution"
        self.requested, self.note = False, ""
        self.clock = 0
        extras = [word for word in campaign.extra_squad if word is not None]
        self.season = LocalSeason(career, campaign.state, frames=True, post_match_review=True, extra_players=extras, watch=True,
                                  owner_substitutions=True)

    @property
    def controller(self):
        return self.season.controller

    @property
    def fixture(self):
        return self.season.fixture

    @property
    def quick(self):
        return self.driver.quick

    def close(self):
        self.publication.cancel()
        self.season.close()

    # -- the round, from the desk to the desk ----------------------------------------------------------------------------
    def _observation(self):
        observation, = self.season.take_observations()
        return observation

    @staticmethod
    def _news(*packets):
        from goal2.game.bulletin_view import native_bulletins
        pages = native_bulletins(*(packet["observation"] for packet in packets if packet is not None))
        return [{"screen": "news", "pages": pages}] if pages else []

    def begin(self):
        if self.season.poll() != "boundary":
            raise ValueError(self.season.message)
        self._observation()
        self.season.press()
        return self._onward()

    def _onward(self):
        """[confirmed: T156-R1 steps 41-48, 262-270] The screens up to the next match or the desk, in goal2/ui/native_match_day.py's order."""
        screens = []
        while True:
            status = self.season.poll()
            if status == "watching":
                self.earlier.append(self._observation())
                return screens + [self._kick_off()]
            if status == "prematch":
                from goal2.game.native_round_view import NativeRoundResults
                self.entry = self._observation()
                self.results = NativeRoundResults(self.entry, self.fixture, self.goaldat.country_names, None)
                self.model = HeldModel(self, self.owner)
                self.results.before["results"][:0] = self._earlier_rows(self.entry)
                return screens + [{"screen": "round", "after": False, "rows": self.results.before["results"], "match": self.results.before["match"]},
                                  self.menu()]
            if status != "boundary":
                raise ValueError(self.season.message or "The round could not continue.")
            observation = self._observation()
            if self.season.boundary_status in SeasonSession.PRESS_PAUSES:
                screens += self._news(observation)
                self.season.press()
                continue
            return screens + self._round_over(observation) + [{"screen": "desk"}]

    def _earlier_rows(self, packet):
        from goal2.game.native_round_view import RoundFixtureRows
        fixtures = RoundFixtureRows(packet["state"], self.goaldat.country_names)
        return [row for seen in self.earlier for row in fixtures.rows(seen["observation"])]

    def _round_over(self, observation):
        from goal2.game.native_round_view import completed_round_results
        if self.results is not None:
            before, after = self.results.before, self.results.after(observation)
            screens = [{"screen": "round", "after": True, "settled": before["results"], "match": after["match"], "rows": after["results"]}]
        else:
            rows = self._earlier_rows(observation) + completed_round_results(observation, self.goaldat.country_names, None)["results"]
            screens = [{"screen": "round", "after": True, "settled": [], "match": None, "rows": rows}] if rows else []
        campaign = self.publication.campaign
        if campaign.revision != self.revision:
            raise ValueError("The career changed while the round was open.")
        self.publication.complete_native(self.season, observation)
        if self.driver is not None:
            campaign.remember_explicit_names(self.driver.name_intent)
        self.season.close()
        return screens + self._news(*self.earlier, self.entry, observation)

    # -- S15 and S16 before the match ------------------------------------------------------------------------------------
    def _side(self, state, goaldat, country, eleven=None):
        """A side of S15: its formation and eleven."""
        from goal2.game import roles
        from goal2.game.player_card import card
        if eleven is None:
            record = state.countries[country]
            eleven = [int.from_bytes(record[2 * k:2 * k + 2], "little") for k in range(11)]
        lines = roles.tables(state)[1]
        positions = [state.players[word][6] for word in eleven]
        shown = [card(state, word, goaldat, in_match=True) for word in eleven]
        return {"country": goaldat.country_names[country],
                "formation": "-".join(str(sum(1 for p in positions if p < 14 and lines[p] == line)) for line in (1, 2, 3)),
                "eleven": [[row["role"], row["line"], row["full_name"]] for row in shown]}

    def _match(self, state, goaldat, sides, eleven):
        """What S15 shows of a match, the home side (side B, F031) first."""
        from goal2.desktop.model import kind_word
        managed = self.season.managed_country
        return {"teams": [self._side(state, goaldat, country, eleven if country == managed else None) for country in reversed(sides)],
                "kind": kind_word(self.fixture.kind, self.fixture.stage), "kits": self._kits(Image.from_memory_component(state.mem), sides)}

    @staticmethod
    def _kits(image, sides):
        from goal2.ui.kits import compute
        kits = compute(lambda offset: image.rd(offset, 1), *sides)
        return {"shirt": list(kits.shirt), "keeper": list(kits.keeper)}

    def menu(self, said=""):
        from goal2.webapp.host import page_card
        view, state, goaldat = self.controller.view, self.model.state, self.model.goaldat
        current = suggested_captain(state)
        if current not in view.captain_choices:
            current = next(iter(view.captain_choices), view.eleven[0])
        return {"screen": "menu", **self._match(state, goaldat, view.sides, view.eleven), "asks_watch": asks_watch(self.model, self.fixture),
                "captain": {"players": [page_card(self.model.card(word), word) for word in view.eleven], "current": current,
                            "available": list(view.captain_choices)}, "said": said}

    def kick_off(self, captain):
        """[confirmed: E031 C38] The captain, then the match; the original can refuse the eleven, and the menu stays."""
        controller, refusal = self.controller, ""
        controller.play(captain=captain)
        while controller.status not in ("handoff", "ready", "lost"):
            kind, value = self.season.replies.get(timeout=60)
            controller.receive(kind, value)
            if kind == "season":        # [confirmed: T132, Match._route_menu] a refused eleven comes with the renewed decision
                refusal = next((event["data"]["refused"] for event in value.get("events", ()) if event["data"].get("refused")), refusal)
        if controller.status == "lost":
            raise ValueError(controller.message)
        if controller.status == "ready":
            return [self.menu(refusal or controller.message)]
        return [self._kick_off()]

    # -- S17 -------------------------------------------------------------------------------------------------------------
    def _kick_off(self):
        """The match's start for the page: the sides, their colours and the marks' letters."""
        from goal2.desktop.model import kind_word
        from goal2.desktop.pygame_viewer import DRAW_ORDER
        from goal2.desktop.watched import pitch_identity
        from goal2.game import engine_tables
        fixture, sides = self.fixture, (self.fixture.side_a, self.fixture.side_b)
        if fixture.watched:
            image = Image.from_state(self.season.boundary_state, engine_tables.load())
            state = watched_state(image, self.owner.state)
        else:
            state = self.controller.view.display_state(self.owner.state)
            image = Image.from_memory_component(state.mem)
        self.driver = NativeMatchDriver(self.season)
        self.driver.name_intent = self.name_intent | self.driver.name_intent
        self.names = NativeEventNames(image, self.goaldat, self.driver)
        self._offers_from, self._told, self._refused = 0, 0, 0
        self.wanted, self.requested, self.note = None, False, ""
        identity = pitch_identity(SimpleNamespace(state=state, goaldat=self.goaldat), fixture)
        return {"screen": "pitch", **identity, "kind": kind_word(fixture.kind, fixture.stage), "kits": self._kits(image, sides), "order": DRAW_ORDER}

    def play(self, count, key=None):
        """The next `count` samples at most, with the events up to them, to the next stop or the end. `key`: "quick" (R), "bench" (Esc) or
        "substitution" (Enter)."""
        driver, frames, until = self.driver, [], time.monotonic() + QUICK_STEP
        self.note = ""
        if key == "quick" and not driver.quick:
            driver.quick_result()       # as goal2/ui/native_pitch.py: the samples stop, and the engine takes the original's R at its next key poll
            driver.request_quick()
        elif key in ("bench", "substitution"):
            self.wanted = key
        while len(frames) < count and time.monotonic() < (until if driver.quick else float("inf")):
            if self.wanted and driver.status == "playing" and not driver.pause_outstanding:
                driver.request_pause()
            frame = self._tick()
            if frame is not None:
                driver.painted(frame["sequence"])
                frames.append(dict(frame, watermark=frame["watermark"] - driver.event_base))
            if driver.refused_pauses > self._refused:       # the shoot-out and the end take no pause
                self._refused, self.wanted, self.note = driver.refused_pauses, None, driver.message
            if driver.status == "complete":
                return self._told_so_far(frames, over=True)
            if driver.status == "decision" and not self._pass_by():
                return self._told_so_far(frames, stop=self._stop())
        return self._told_so_far(frames)

    def _tick(self):
        self.clock += 1                 # the page paces the samples, so the driver's own pace never waits
        frame = self.driver.tick(self.clock)
        if self.driver.status == "lost":
            raise ValueError(f"The match stopped: {self.driver.error}")
        return frame

    def _settle(self):
        """Until the driver has its reply to a request at a stop. Held, as under the desktop's bench: it reads the reply and plays nothing."""
        self.driver.set_held(True)
        while self.driver.pending:
            self._tick()
        self.driver.set_held(False)

    def _told_so_far(self, frames, **more):
        events = [self.names.event(event) for event in self.driver.events_since(self._told)]
        self._told += len(events)
        return {"frames": frames, "events": events, "note": self.note, "requested": self.requested, **more}

    def _read(self):
        """The verified view of the current stop."""
        self.driver.request_view()
        self._settle()
        if self.driver.stopped_view is None:
            raise ValueError(self.driver.message or "The match could not be read.")
        return self.driver.stopped_view

    def _pass_by(self):
        """The stops that never reach the page: an offer after R [T388], and the pause that Enter's request goes through [T372]."""
        driver = self.driver
        waiting = driver.waiting
        data = waiting["event"]["data"]
        if self.passes_offer(data):
            driver.answer({"opportunity": "timeout"})
            return True
        if data["context"] != "pause" or self.wanted != "substitution":
            if data["context"] in BENCH + ("substitution_opportunity", "post_match"):
                self.wanted = None      # the bench it asked for is here, or there is none to come
            return False
        view, self.wanted = self._read(), None
        data = view.snapshot.data
        if data["substitutions_left"] and data["request_substitution"] is False:
            driver.answer_pause(waiting["decision"], {"edit_only": True, "request_substitution": True})
            self._settle()
            view = self._read()
            data = view.snapshot.data
        self.requested = bool(data["request_substitution"])
        self.note = QUEUED if self.requested else "No substitutions left." if not data["substitutions_left"] else "The request was refused."
        driver.answer_pause(driver.waiting["decision"], {})
        return True

    # -- the stops: S16, S18, S19 and S20 ----------------------------------------------------------------------------------
    def _stop(self, said=""):
        """What the page shows of the stop the match waits on, read from its verified view."""
        from goal2.game.memory_names import overlay
        from goal2.game.native_choice import opportunity_duration
        waiting = self.driver.waiting
        event, self.view = waiting["event"], self._read()
        data, state = self.view.snapshot.data, self.view.display_state(self.owner.state)
        goaldat = overlay(self.goaldat, state.mem, explicit=self.driver.name_intent)
        context = data["context"]
        self.requested = context not in ("substitution_opportunity", "substitution", "post_match") and bool(data.get("request_substitution"))
        stop = {"decision": waiting["decision"], "context": context, "minute": event["minute"], "score": list(event["score"]), "said": said or data.get("refused") or ""}
        if context == "substitution_opportunity":
            text = substitution_text(SimpleNamespace(goaldat=goaldat), SimpleNamespace(data=data))
            return dict(stop, text=text, ms=opportunity_duration(data))
        if context in ("set_piece", "shootout_order"):
            return dict(stop, players=[self._player(state, goaldat, word) for word in self.view.eleven], current=data.get("current"),
                        available=data["available"], what=ROLES.get(data.get("role"), "set piece"), takers=data.get("takers", 0))
        phase = {"post_match": "full", "half_time": "half", "extra_time": "extra", "substitution": "stop"}.get(context, "pause")
        stop["board"] = self._board(phase, data, state, goaldat)
        if context in BENCH:
            from goal2.game import selected_bench
            words, injured = [*self.view.squad, *selected_bench.split(data)[2]], data.get("injured") or ()
            stop.update(self._match(state, goaldat, self.view.sides, self.view.eleven), left=data["substitutions_left"],
                        now=data["substitutions_now"] is True and context != "extra_time", requested=data.get("request_substitution"),
                        unlimited=self.fixture.kind == 1 or data["substitutions_left"] == 255,
                        players=[word and dict(self._player(state, goaldat, word), hurt=word in injured) or None for word in words])
        return stop

    def _player(self, state, goaldat, word):
        from goal2.webapp.host import page_card
        return page_card(stopped_card(state, goaldat, self.view, word), word)

    def _board(self, phase, data, state, goaldat):
        """S20's values; the names are those of the stopped match."""
        from goal2.desktop.native_match_model import full_name
        from goal2.game.match_board import COUNTERS, board, stopped_board, summary_bar
        final = data["board"] if phase == "full" else None
        values = board(self.driver.events, phase, bool(self.driver.quick), final_board=final, stop_board=None if final else stopped_board(state.mem))
        name = lambda word: full_name(SimpleNamespace(goaldat=goaldat), word)       # noqa: E731
        best = values["man_of_the_match"]
        return {"phase": phase, "quick": values["quick"], "score": values["score"], "half_time": values["half_time"],
                "scorers": [[[name(word), minute] for word, minute in side] for side in values["scorers"]],
                "counters": [[label, values["counters"][key]] for key, label in COUNTERS],
                "bars": [summary_bar(*pair) for pair in values["bars"]], "best": name(best) if best else ""}

    def answer(self, decision, action, player=None, order=None, pair=None):
        """The player's answer: "play" on, a "taker" (`player`, None for no key), an "order", an "offer" taken or "pass"ed, a substitution
        (`pair`: off, on) or the "request" for one turned on or off. An edit answers with the stop it returns to."""
        driver = self.driver
        waiting = driver.waiting
        if waiting is None or waiting["decision"] != decision:
            raise Refused("The match has gone on since.")
        context = waiting["event"]["data"]["context"]
        edit = action in ("substitute", "request")
        if action in ("taker", "order", "offer", "pass"):
            try:
                driver.answer_choice(decision, {"taker": player} if action == "taker" else {"shootout_order": order} if action == "order"
                                     else {"opportunity": "accept" if action == "offer" else "timeout"})
            except ValueError as exc:
                raise Refused(str(exc)) from exc
            if context == "substitution_opportunity":
                self.offer_answered()
        elif context == "post_match":
            driver.answer({"post_match_exit": True})
        else:
            change = {"substitutions": [pair]} if action == "substitute" else {"request_substitution": not self.view.snapshot.data["request_substitution"]}
            values = {"edit_only": True, **change} if edit else {}
            try:
                if context == "half_time":
                    driver.answer_half_time(values)
                else:
                    {"pause": driver.answer_pause, "substitution": driver.answer_substitution, "extra_time": driver.answer_extra_time}[context](decision, values)
            except ValueError as exc:   # refused before it was sent: the stop is as it was
                return self._told_so_far([], stop=self._stop(str(exc)))
        self._settle()
        if driver.status != "decision":
            return {}
        refused = next((event["data"].get("reason") for event in driver.events_since(self._told) if event["kind"] == "refused"), "")
        return self._told_so_far([], stop=self._stop(driver.message or refused))

    def finish(self):
        """After the whistle: the match goes back to the round, which goes on to the next one or to its end."""
        self.driver.resume()
        while self.driver.status != "resumed":
            self._tick()
        self.name_intent |= self.driver.name_intent
        return self._onward()
