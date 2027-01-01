"""[designed: Goal2 Lab #3] The human's watched browser-side match adapter."""

from goal2.game.match_contract import RefuseAction, SideDispatcher, energy_bar, mark_is_current, require, tactic_state, visible_events, visible_score

BENCH = ("pause", "half_time", "extra_time", "substitution")
CHOICE = ("set_piece", "shootout_order", "substitution_opportunity")


def _player(view, word, defaults, targets):
    record = view.record(word)
    overrides = [bool(record[15] & 1 << bit) if record[15] & 16 << bit else None for bit in range(4)]
    mark = view.marking_word(word) if word in view.squad and record[16] & 64 else None
    return dict(player=word, position=record[6], energy_bar=energy_bar(record[14]), available=view.available(word),
                tactics=tactic_state(defaults, overrides), marking=mark, marking_current=mark_is_current(mark, targets))


class BrowserSide:
    def __init__(self):
        self.dispatch = SideDispatcher()
        self.queued = None

    def invalidate(self, day):
        self.dispatch.invalidate()
        if self.queued and (day is None or day.driver is not None and day.driver.status in ("complete", "lost", "resumed")):
            self.dispatch.settle(self.queued, "expired")
            self.queued = None
        elif self.queued:
            self.view(day)

    def view(self, day):
        from goal2.game.selected_bench import split

        if day.at_menu:
            view = day.controller.view
            phase, decision, minute, score = "pre_match", view.decision, 0, [0, 0]
            data = {}
        elif day.driver is not None and day.driver.waiting is not None and day.view is not None:
            waiting = day.driver.waiting
            view, event = day.view, waiting["event"]
            if view.snapshot.decision != waiting["decision"]:
                self.dispatch.invalidate()
                return None
            data = view.snapshot.data
            phase, decision, minute, score = data["context"], waiting["decision"], event["minute"], list(event["score"])
        else:
            self.dispatch.invalidate()
            return None

        country, sides = day.season.managed_country, view.sides
        slot = sides.index(country)
        fixture = day.fixture
        own = {"team": country}
        opposition = {"team": sides[1 - slot]}
        played = day.driver.events_since(0)[:day._told] if not day.at_menu else []
        observations = dict(minute=minute, **visible_score(score, played), own=own, opponent=opposition, events=visible_events(played))
        rules = dict(mode="watched_management", profile="browser_owner", fixture_kind=fixture.kind,
                     direct_player_input=False, substitutions_left=None, substitutions_now=None)
        actions = {"hold": {"default": "resume"}}
        if phase == "pre_match" or phase in BENCH:
            eleven, bench, extras = (view.eleven, view.bench, view.extras) if phase == "pre_match" else split(data)
            bench = [*bench, *extras]
            team_mask = view.countries[country][0x2D]
            defaults = [bool(team_mask & 1 << bit) for bit in range(8)]
            targets = [word for word in view.opponents[1:11] if word and view.available(word)]
            players = [_player(view, word, defaults, targets) for word in (*eleven, *bench) if word]
            own.update(eleven=list(eleven), bench=list(bench), tactics=defaults, players=players)
            opposition["eleven"] = [dict(player=word, position=view.record(word)[6]) if word else None
                                    for word in view.opponents[:11]]
            self._bench_actions(actions, rules, view, phase, data, players, eleven, bench)
            if phase == "extra_time":
                observations["prompt"] = {"half": data["half"]}
        elif phase in CHOICE:
            self._choices(actions, observations, view, phase, data)
        elif phase == "post_match":
            actions = {"hold": {"default": "finish"}, "finish": {}}
        else:
            actions = {}
        if self.queued and (phase in ("substitution_opportunity", "substitution", "post_match") or data.get("request_substitution") is False):
            self.dispatch.settle(self.queued, "applied" if phase in ("substitution_opportunity", "substitution") else "expired",
                                 {"offered": True} if phase in ("substitution_opportunity", "substitution") else None)
            self.queued = None
        return self.dispatch.publish(fixture=[fixture.index, fixture.kind, *sides], slot=slot, team=country,
                                     phase=phase, decision=decision, observation=observations, rules=rules, actions=actions)

    @staticmethod
    def _bench_actions(actions, rules, view, phase, data, players, eleven, bench):
        pre = phase == "pre_match"
        editable = pre or phase in ("pause", "extra_time") or data.get("substitutions_now") is True
        available = [row["player"] for row in players if row["available"]]
        editable_players = [w for w in available if w in view.squad]
        if editable:
            actions["set_team_tactic"] = {"elements": list(range(1, 9))}
        if editable and phase != "extra_time" and (phase != "pause" or data.get("substitutions_now") is False):
            actions["set_player_tactic"] = {"players": editable_players, "elements": list(range(1, 5))}
            actions["set_position"] = {"players": editable_players, "positions": list(range(14))}
            if pre:
                markers = {str(w): [None, 0, *view.marking_targets] for w in editable_players if view.can_mark(w)}
            else:
                markers = {str(w): list(view.marking_targets(w)) for w in editable_players if view.marking_targets(w)}
            actions["set_marking"] = {"targets": markers}
        if pre:
            actions.update(hold={"default": "captain_default"}, kickoff={"available": list(view.captain_choices)})
            actions["exchange"] = {"outgoing": [w for w in eleven if w in available], "incoming": [w for w in bench if w in available]}
            return
        rules.update(substitutions_left=data["substitutions_left"], substitutions_now=data["substitutions_now"] is True
                     and phase in ("half_time", "substitution"))
        if rules["substitutions_now"] and rules["substitutions_left"]:
            # An injured starter can come off. An already dismissed or withdrawn player cannot.
            outgoing = [w for w in eleven if w and not view.record(w)[16] & 0x24]
            incoming = [w for w in bench if w in available]
            if outgoing and incoming:
                actions["exchange"] = {"outgoing": outgoing, "incoming": incoming}
        if phase == "pause" and data.get("substitutions_now") is False and type(data.get("request_substitution")) is bool:
            actions["request_substitution"] = {"pending": data["request_substitution"],
                                               "values": [False, True] if rules["substitutions_left"] else [False]}
        actions["resume"] = {}

    @staticmethod
    def _choices(actions, observation, view, phase, data):
        if phase == "substitution_opportunity":
            actions.update(hold={"default": "timeout"}, offer={"values": ["accept", "timeout"]})
            observation["prompt"] = {"keeper_unavailable": bool(data.get("keeper_unavailable"))}
        else:
            observation["own"]["eleven"] = list(view.eleven)
            available = list(data["available"])
            if phase == "set_piece":
                actions.update(hold={"default": "current_taker"}, taker={"available": available})
                observation["prompt"] = {"role": data["role"], "current": data["current"]}
            else:
                actions.update(hold={"default": "native_order"}, shootout_order={"available": available, "maximum": data["takers"]})

    def submit(self, day, command):
        self.view(day)
        receipt = self.dispatch.submit(command, lambda action, value, active: self._apply(day, action, value, active))
        if receipt["status"] == "pending":
            self.queued = receipt["action_id"]
        return receipt

    def receipt(self, action_id):
        return self.dispatch.receipt(action_id)

    def _apply(self, day, action, value, active):
        from goal2.webapp.match import Refused

        decision, phase = (active["identity"][key] for key in ("decision", "phase"))
        limits = active["actions"][action]
        try:
            if action in ("hold", "resume", "finish", "kickoff", "taker", "offer", "shootout_order"):
                return self._answer(day, action, value, phase, decision, limits)
            values, player = _edit(action, value, limits)
            if phase == "pre_match":
                day.controller.edit(**values)
                refused = day._confirm()
            else:
                refused = day.contract_edit(decision, phase, values)
        except Refused as exc:
            raise RefuseAction(str(exc)) from exc
        if refused:
            return "refused", None
        read = self.view(day).to_wire()
        own = read["observation"]["own"]
        if action == "request_substitution":
            if self.queued:
                self.dispatch.settle(self.queued, "expired")
                self.queued = None
            actual = read["actions"][action]["pending"]
            return ("pending" if actual else "applied") if actual is value else "refused", {"requested": actual}
        if action == "set_team_tactic":
            observed = own["tactics"][value[0] - 1]
        elif action == "exchange":
            observed = value[1] in own["eleven"] and value[0] not in own["eleven"]
            if phase != "pre_match":
                observed = observed and read["rules"]["substitutions_left"] == active["rules"]["substitutions_left"] - 1
            return ("applied" if observed else "refused"), {"eleven": own["eleven"]}
        else:
            row = next(row for row in own["players"] if row["player"] == player)
            if action == "set_player_tactic":
                observed = row["tactics"]["overrides"][value[1] - 1]
                return ("applied" if observed is value[-1] else "refused"), {"player": player, "tactics": row["tactics"]}
            observed = row["position" if action == "set_position" else "marking"]
        return ("applied" if observed == value[-1] else "refused"), {"value": observed}

    @staticmethod
    def _answer(day, action, value, phase, decision, limits):
        hold = action == "hold"
        require(not hold or value is None)
        if phase == "pre_match":
            require(hold or type(value) is int and value in limits["available"])
            screens = day.kick_off(value)
            return ("refused" if day.at_menu else "applied"), {"screen": screens[-1]["screen"]}
        if phase == "post_match":
            require(value is None)
            day.answer(decision, "play")
            return "applied", {"review_acknowledged": True}
        if phase == "set_piece":
            require(hold or type(value) is int and value in limits["available"])
            reply = day.answer(decision, "taker", player=value)
        elif phase == "shootout_order":
            require(hold or type(value) is list and 0 < len(value) <= limits["maximum"]
                    and all(type(w) is int and w in limits["available"] for w in value) and len(set(value)) == len(value))
            reply = day.answer(decision, "order", order=[] if hold else value)
        elif phase == "substitution_opportunity":
            require(hold or value in limits["values"])
            reply = day.answer(decision, "offer" if value == "accept" else "pass")
        else:
            require(value is None)
            reply = day.answer(decision, "play")
        stop = reply.get("stop")
        return ("refused" if stop and stop["said"] else "applied"), {"phase": stop["context"] if stop else "play"}


def _edit(action, value, limits):
    if action == "request_substitution":
        require(type(value) is bool and value in limits["values"])
        return {action: value}, None
    require(type(value) is list and len(value) == (3 if action == "set_player_tactic" else 2))
    first, last = value[0], value[-1]
    require(type(first) is int)
    if action == "set_team_tactic":
        require(first in limits["elements"] and type(last) is bool)
        return {"tactics": {first: last}}, None
    if action == "exchange":
        require(type(last) is int and first in limits["outgoing"] and last in limits["incoming"])
        return {"substitutions": [value]}, None
    if action == "set_player_tactic":
        element = value[1]
        require(first in limits["players"] and type(element) is int and element in limits["elements"]
                and (last is None or type(last) is bool))
        return {"own_tactics": {first: {element: last}}}, first
    if action == "set_position":
        require(first in limits["players"] and type(last) is int and last in limits["positions"])
        return {"positions": {first: last}}, first
    require((last is None or type(last) is int) and last in limits["targets"].get(str(first), ()))
    return {"marking": {first: last}}, first
