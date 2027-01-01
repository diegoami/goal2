"""[designed: Goal2 Lab #2] One build-authorized action in the retained browser fixture."""

from uuid import uuid4

from goal2.game.match_contract import COMMAND, RefuseAction, SideDispatcher, require
from goal2.game.prematch_seam import PrematchSeam


class OpponentTrial:
    """Hold or set Eire's defence in the recorded Holland–Eire starting fixture."""

    def __init__(self, arm):
        if arm not in ("hold", "full_pitch"):
            raise ValueError("Unknown browser opponent trial arm.")
        self.arm = arm
        self.run_id = uuid4().hex
        self.match = self.receipt = None
        self.reported_live = False
        self.dispatch = SideDispatcher()

    def prematch(self, match, **options):
        eligible = ([match.opts[key] for key in ("index", "kind", "first", "second", "managed")]
                    == [9, 1, 8, 20, 20] and not options.get("extra_players"))
        if eligible and self.match is None:
            options["debug_run_id"] = self.run_id
            seam = PrematchSeam(match, **options)
            self.match = match
            return seam
        return PrematchSeam(match, **options)

    def report(self, context):
        if self.match is None:
            return None
        debug = self.match.headless_debug
        identity = debug.view()["identity"] if context == "pre_match" and self.receipt is None else None
        return {"arm": self.arm, "context": context, "identity": identity, "engine": debug.observe(),
                "applications": self.receipt["applications"] if self.receipt else 0}

    def submit(self, identity):
        if self.match is None or self.receipt is not None:
            raise ValueError("The opposing trial decision is unavailable or already consumed.")
        if not isinstance(identity, dict) or type(identity.get("fixture")) is not list:
            raise ValueError("Invalid opposing trial identity.")
        # The request carries authority for this exact stop. The build supplies the action.
        fields = {"run_id", "fixture", "phase", "decision", "revision", "slot", "team"}
        if set(identity) != fields:
            raise ValueError("Invalid opposing trial identity.")
        view = self.policy_view()
        native = self.match.headless_debug.view()["identity"]
        supplied = dict(identity, fixture=tuple(identity["fixture"]))
        if any(type(supplied[key]) is not type(native[key]) for key in fields) or any(type(n) is not int for n in supplied["fixture"]):
            raise ValueError("Invalid opposing trial identity.")
        if (supplied["slot"], supplied["team"]) != (native["slot"], native["team"]):
            raise ValueError("headless debug command must target the opponent slot and country")
        if supplied["revision"] != native["revision"]:
            raise ValueError("stale or consumed headless debug revision")
        if supplied != native:
            raise ValueError("The opposing trial identity does not name this decision and side.")
        action, value = ("hold", None) if self.arm == "hold" else ("set_team_tactic", [5, True])
        result = self.policy_submit(dict(schema=COMMAND, identity=view["identity"], action_id="browser-opponent", action=action, value=value))
        if result["status"] != "applied":
            raise ValueError("The opposing trial action was refused.")
        return self.receipt

    def policy_view(self):
        if self.match is None or self.receipt is not None:
            self.dispatch.invalidate()
            return None
        try:
            native = self.match.headless_debug.view()
        except ValueError:
            self.dispatch.invalidate()
            return None
        identity = native["identity"]
        slot = identity["slot"]
        own, other = (native["readback"]["teams"][index] for index in (slot, 1 - slot))
        actions = {"hold": {"default": "native_setup"}} if self.arm == "hold" else {"set_team_tactic": {"elements": [5], "values": [True]}}
        return self.dispatch.publish(fixture=list(identity["fixture"]), slot=slot, team=identity["team"],
                                     phase="pre_match", decision=identity["decision"], actions=actions,
                                     rules=dict(mode="watched_management", profile="browser_proof", fixture_kind=identity["fixture"][1],
                                                direct_player_input=False, substitutions_left=None, substitutions_now=None),
                                     observation=dict(minute=0, score=[0, 0], events=[],
                                                      own={"team": own["team"], "tactics": [bool(own["tactics"] & 1 << bit) for bit in range(8)],
                                                           "eleven": list(own["eleven"])},
                                                      opponent={"team": other["team"], "eleven": [dict(player=w) for w in other["eleven"]]})).to_wire()

    def policy_submit(self, command):
        self.policy_view()
        return self.dispatch.submit(command, self._apply)

    def _apply(self, action, value, active):
        require(value is None if action == "hold" else type(value) is list and len(value) == 2
                and type(value[0]) is int and value[0] == 5 and value[1] is True)
        debug = self.match.headless_debug
        action = {"action": "hold"} if self.arm == "hold" else {
            "action": "set_team_tactic", "tactic": "defence_system", "value": self.arm,
        }
        native = debug.view()["identity"]
        try:
            self.receipt = debug.submit(**native, action_id="browser-opponent", **action)
        except ValueError as exc:
            raise RefuseAction(str(exc)) from exc
        return "applied", {"defence_system": self.receipt["after"]["teams"][native["slot"]]["defence_system"]}

    def before_answer(self, match):
        if self.match is not None and match is self.match and self.receipt is None:
            identity = self.match.headless_debug.view()["identity"]
            self.submit(dict(identity, fixture=list(identity["fixture"])))
