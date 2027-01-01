"""[designed: Goal2 Lab #3] Policy projection for the pinned local debug worker."""

from goal2.game.match_contract import RefuseAction, SideDispatcher, energy_bar, mark_is_current, require, tactic_state, visible_events, visible_score

CHOICES = {"set_piece": "taker", "opponent_set_piece": "taker", "shootout_order": "shootout_order",
           "opponent_shootout_order": "shootout_order", "opponent_captain": "kickoff"}
OPPONENT_CHOICES = ("opponent_captain", "opponent_set_piece", "opponent_shootout_order")


def _eligible_targets(team):
    return [row["player"] for row in team["players"] if row["available"] and row["position"] >= 2 and row["player"] in team["eleven"]]


def _project_team(team, targets):
    defaults = [bool(team["tactics"] & 1 << bit) for bit in range(8)]
    players = [dict(player=row["player"], position=row["position"], available=row["available"],
                    energy_bar=energy_bar(row["energy"]), tactics=tactic_state(defaults, row["own"]), marking=row["marking"],
                    marking_current=mark_is_current(row["marking"], targets))
               for row in team["players"]]
    return dict(team=team["team"], eleven=list(team["eleven"]), bench=list(team["bench"]), tactics=defaults, players=players)


class HeadlessContract:
    def __init__(self, profile):
        self.profile = profile
        self.sides = (SideDispatcher(), SideDispatcher())
        self.events = []
        self.score_events = []
        self.event = None
        self.end = self.last_identity = None
        self.ended = False
        self.queued = {}

    def record(self, reply, debug):
        events = reply.get("events", [])
        self.ended = reply["exhausted"]
        self.events.extend(visible_events(events))
        self.score_events.extend(event for event in events if event["kind"] in ("shootout", "shootout_kick"))
        for event in events:
            if event["kind"] == "decision":
                self.event = event
            elif event["kind"] == "full_time":
                self.end = event
        if self.queued and debug is not None:
            self._read_pending(events, debug)

    def reset_stop(self):
        for side in self.sides:
            side.invalidate()
        self.event = None

    def advanced(self, debug):
        self._read_pending((), debug, advanced=True)
        self.reset_stop()

    def finish(self):
        self.reset_stop()
        for side in self.sides:
            side.invalidate(expire_pending=True)
        self.queued.clear()

    def receipt(self, session, action_id):
        side = next((side for side in self.sides if side.session == session), None)
        return side.receipt(action_id) if side else None

    def view(self, debug):
        if self.event is None or debug is None:
            if self.ended and self.end is not None and self.last_identity is not None:
                identity = self.last_identity
                slot = identity["slot"]
                fixture = list(identity["fixture"])
                rules = dict(mode="watched_management", profile=self.profile, fixture_kind=fixture[1],
                             direct_player_input=False, substitutions_left=None, substitutions_now=None)
                match_end = dict(minute=self.end["minute"], **visible_score(self.end["score"], self.score_events), own={"team": identity["team"]},
                                 opponent={"team": fixture[3 - slot]}, events=self.events)
                view = self.sides[slot].publish(fixture=fixture, slot=slot, team=identity["team"],
                                             phase="post_match", decision=None, observation=match_end, rules=rules, actions={})
                return view, identity, None
            return None
        phase = self.event["data"]["context"]
        try:
            native = debug.view() if phase == "pre_match" else debug.live_view()
        except ValueError:
            return None
        identity = native["identity"]
        if identity is None:
            return None
        slot, country = identity["slot"], identity["team"]
        self.last_identity = identity
        if phase == "pre_match":
            teams = native["readback"]["teams"]
            team, opponent = teams[slot], teams[1 - slot]
        else:
            team, opponent = native["team"], debug.observe()["teams"][1 - slot]
        source = team if phase == "pre_match" or phase in ("pause", "half_time", "extra_time", "substitution", "opponent_substitution") else None
        targets = _eligible_targets(opponent) if source is not None else []
        own = _project_team(source, targets) if source is not None else {"team": country, "eleven": list(team["eleven"])}
        other = {"team": opponent["team"]}
        if source is not None:
            # At the equivalent visible team screen, only opposing starters and roles.
            positions = {row["player"]: row["position"] for row in opponent.get("players", ())}
            other["eleven"] = [dict(player=word, position=positions.get(word)) if word else None for word in opponent["eleven"]]
        observations = dict(minute=self.event["minute"], **visible_score(self.event["score"], self.score_events), own=own,
                            opponent=other, events=self.events)
        prompt = {field: self.event["data"][field] for field in ("half", "role", "current", "keeper_unavailable")
                  if field in self.event["data"] and phase in ("extra_time", "set_piece", "opponent_set_piece", "substitution_opportunity")}
        if prompt:
            observations["prompt"] = prompt
        actions = self._actions(phase, native["actions"], own, targets)
        rules = dict(mode="watched_management", profile=self.profile, fixture_kind=identity["fixture"][1], direct_player_input=False,
                     substitutions_left=team["substitutions_left"] if source is not None else None,
                     substitutions_now="exchange" in actions if source is not None else None)
        view = self.sides[slot].publish(fixture=list(identity["fixture"]), slot=slot, team=country, phase=phase,
                                     decision=identity["decision"], observation=observations, rules=rules, actions=actions)
        return view, identity, team

    @staticmethod
    def _actions(phase, native, own, targets):
        default = {"pre_match": "native_setup", "set_piece": "current_taker", "opponent_set_piece": "current_taker",
                   "shootout_order": "native_order", "opponent_shootout_order": "native_order",
                   "opponent_captain": "native_captain", "substitution_opportunity": "timeout"}.get(phase, "resume")
        actions = {"hold": {"default": default}}
        fields = native.get("configure_team", native.get("edit", {})).get("fields", [])
        if fields:
            available = [row["player"] for row in own["players"] if row["available"]]
            actions["set_team_tactic"] = {"elements": [5]}
            actions["set_player_tactic"] = {"players": available, "elements": list(range(1, 5))}
            # Positional and eligibility checks use the current XI again in the engine.
            actions["set_marking"] = {"targets": {str(row["player"]): [None, 0, *targets] for row in own["players"]
                                                  if row["available"] and row["position"] >= 2}}
            if phase == "pre_match":
                actions["configure_team"] = {"fields": fields}
        if "exchange" in native:
            actions["exchange"] = {"outgoing": [word for word in own["eleven"] if word],
                                   "incoming": [row["player"] for row in own["players"] if row["available"] and row["player"] in own["bench"]]}
        if "offer" in native:
            actions["offer"] = {"values": ["accept", "timeout"], "keeper_unavailable": native["offer"]["keeper_unavailable"]}
        if phase in CHOICES and phase in native:
            available = list(native[phase]["available"])
            actions[CHOICES[phase]] = {"available": available}
            if "shootout_order" in phase:
                actions[CHOICES[phase]]["maximum"] = len(available)
        request = native.get("request_substitution", native.get("opponent_request_substitution"))
        if request is not None:
            actions["request_substitution"] = {"pending": request["pending"], "values": [False, True]}
        if "position" in native or "opponent_position" in native:
            actions["set_position"] = {"players": [row["player"] for row in own["players"] if row["available"] and row["position"]],
                                       "positions": list(range(1, 14))}
        return actions

    def submit(self, debug, command):
        current = self.view(debug)
        if current is None:
            identity = command.get("identity") if type(command) is dict else None
            old = self.receipt(identity.get("session"), command["action_id"]) if type(identity) is dict and type(command.get("action_id")) is str else None
            return SideDispatcher._reply("refused", old["action_id"], "duplicate") if old else SideDispatcher._reply("expired", reason="decision_changed")
        _, native, team = current
        slot = native["slot"]
        side = self.sides[slot]
        receipt = side.submit(command, lambda action, value, active: self._apply(debug, native, team, action, value, active))
        if receipt["status"] == "pending":
            if command["action"] == "request_substitution":
                for earlier, pending in list(self.queued.items()):
                    if pending[:3] == (slot, native["phase"], command["action"]):
                        side.settle(earlier[1], "expired")
                        del self.queued[earlier]
            self.queued[slot, receipt["action_id"]] = (slot, native["phase"], command["action"], command["value"], team["managed"],
                                                       len(getattr(debug, "opponent_choices", ())))
        return receipt

    def _apply(self, debug, identity, team, action, value, active):
        phase = identity["phase"]
        limits = active["actions"][action]
        key, desired = _native_command(phase, team, action, value, limits)
        action_id = "contract/" + active["identity"]["session"] + "/" + str(active["identity"]["revision"])
        try:
            if phase == "pre_match":
                receipt = debug.submit(**identity, action_id=action_id, action="hold" if action == "hold" else "configure_team", setup=desired)
            else:
                receipt = debug.submit_live(**identity, action_id=action_id, action=key, value=desired)
        except ValueError as exc:
            raise RefuseAction(str(exc)) from exc
        if receipt["status"] == "queued" or action == "hold" and phase in (*CHOICES, "substitution_opportunity"):
            return "pending", None
        if action == "hold":
            return "applied", {"default": limits["default"]}
        after = receipt["after"]["teams"][identity["slot"]] if phase == "pre_match" else receipt["after"]
        other = debug.observe()["teams"][1 - identity["slot"]]
        own = _project_team(after, _eligible_targets(other))
        checked = _matches(action, value, own)
        return ("applied" if checked else "refused"), {"own": own}

    def _read_pending(self, events, debug, advanced=False):
        """Settle commands from confirmed native events or stop readbacks, never just from submission."""
        for (slot, action_id), pending in list(self.queued.items()):
            status, effective = self._pending_result(events, debug, *pending, advanced=advanced)
            if status:
                self.sides[slot].settle(action_id, status, effective)
                del self.queued[slot, action_id]

    @staticmethod
    def _pending_result(events, debug, slot, phase, action, value, managed, cursor, *, advanced):
        if advanced:
            if action == "hold" or action == "offer" and value == "timeout":
                return "applied", {"default_used": True}
            if action == "request_substitution" and not managed and value is False:
                return "applied", {"requested": False}
        if phase in OPPONENT_CHOICES:
            for choice in debug.opponent_choices[cursor:]:
                if choice["phase"] == phase and choice["submitted"] == value:
                    actual = choice["effective"]
                    checked = actual[:len(value)] == value if action == "shootout_order" else actual == value
                    return ("applied" if checked else "refused"), {"value": actual}
        for event in events:
            kind, data = event["kind"], event["data"]
            if action == "taker" and kind == "set_piece" and data.get("team") == slot:
                actual = data.get("player")
                return ("applied" if actual == value else "refused"), {"player": actual}
            if action == "shootout_order" and kind == "shootout_kick" and data.get("team") == slot:
                rank, actual = data["round"], data["player"]
                if rank <= len(value) and actual != value[rank - 1]:
                    return "refused", {"player": actual}
                if rank == len(value):
                    return "applied", {"value": value}
            if action == "request_substitution" and kind == "decision":
                stop = data.get("context")
                offers = ("substitution_opportunity", "substitution") if managed else ("opponent_substitution",)
                if value and stop in offers:
                    return "applied", {"offered": True}
                if value is False and data.get("request_substitution") is False:
                    return "applied", {"requested": False}
            if action == "offer" and kind == "decision" and data.get("context") == "substitution":
                return "applied", {"phase": "substitution"}
            if action == "offer" and kind == "decision":
                return "expired", None
            if kind == "full_time":
                return "expired", None
        if action == "set_position" and events:
            own = debug.observe()["teams"][slot]
            actual = next(row["position"] for row in own["players"] if row["player"] == value[0])
            return ("applied" if actual == value[-1] else "refused"), {"position": actual}
        return None, None


def _native_command(phase, team, action, value, limits):
    if action == "hold":
        require(value is None)
        return "hold", None
    if action == "configure_team":
        require(type(value) is dict and value and not value.keys() - set(limits["fields"]))
        return "configure_team", value
    if action in ("taker", "kickoff", "shootout_order"):
        if action == "shootout_order":
            require(type(value) is list and bool(value))
        return phase, value
    if action in ("offer", "exchange", "request_substitution"):
        if action == "offer":
            require(value in limits["values"])
        if action == "request_substitution" and not team["managed"]:
            action = "opponent_request_substitution"
        return action, value
    require(type(value) is list and len(value) == (3 if action == "set_player_tactic" else 2) and type(value[0]) is int)
    first, last = value[0], value[-1]
    if action == "set_team_tactic":
        require(first in limits["elements"] and type(last) is bool)
        return "edit", {"defence_system": "full_pitch" if last else "half_pitch"}
    if action == "set_marking":
        require((last is None or type(last) is int) and last in limits["targets"].get(str(first), ()))
        return "edit", {"marking": [[first, last]]}
    if action == "set_position":
        require(first in limits["players"] and type(last) is int and last in limits["positions"])
        return ("position" if team["managed"] else "opponent_position"), [value]
    element = value[1]
    require(first in limits["players"] and type(element) is int and element in limits["elements"]
            and (last is None or type(last) is bool))
    current = list(next(row["own"] for row in team["players"] if row["player"] == first))
    current[element - 1] = last
    return "edit", {"own_tactics": [[first, current]]}


def _matches(action, value, own):
    if action == "configure_team":
        return all(_matches("set_position", entry, own) for entry in value.get("positions", [])) and all(
            _matches("set_marking", entry, own) for entry in value.get("marking", [])) and all(
            _matches("set_player_tactic", [word, element, desired], own)
            for word, values in value.get("own_tactics", []) for element, desired in enumerate(values, 1)) and (
            "eleven" not in value or own["eleven"] == value["eleven"]) and (
            "defence_system" not in value or own["tactics"][4] == (value["defence_system"] == "full_pitch"))
    if action == "set_team_tactic":
        return own["tactics"][value[0] - 1] is value[-1]
    if action == "exchange":
        return value[0] not in own["eleven"] and value[-1] in own["eleven"]
    row = next(row for row in own["players"] if row["player"] == value[0])
    if action == "set_player_tactic":
        return row["tactics"]["overrides"][value[1] - 1] is value[-1]
    return row["position" if action == "set_position" else "marking"] == value[-1]
