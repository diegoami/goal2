"""[designed: Goal2 Lab #2] One build-authorized action in the retained browser fixture."""

from uuid import uuid4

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
        command = dict(identity, fixture=tuple(identity["fixture"]), action_id="browser-opponent")
        action = {"action": "hold"} if self.arm == "hold" else {
            "action": "set_team_tactic", "tactic": "defence_system", "value": self.arm,
        }
        self.receipt = self.match.headless_debug.submit(**command, **action)
        return self.receipt

    def before_answer(self, match):
        if self.match is not None and match is self.match and self.receipt is None:
            identity = self.match.headless_debug.view()["identity"]
            self.submit(dict(identity, fixture=list(identity["fixture"])))
