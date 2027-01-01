"""[designed: Goal2 Lab #3] Side-bound watched management, version 1."""

from dataclasses import dataclass
import json
from uuid import uuid4

SCHEMA = "goal2/match-view/1"
COMMAND = "goal2/match-command/1"
RECEIPT = "goal2/match-receipt/1"
PUBLIC_EVENTS = frozenset(("goal", "goal_disallowed", "injury", "sending_off", "substitution",
                           "half_time", "extra_time", "shootout_kick", "full_time"))


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class SideView:
    """An immutable value. Each consumer gets a detached JSON projection."""

    json: str

    def to_wire(self):
        return json.loads(self.json)


class RefuseAction(ValueError):
    """The native adapter refused an action without consuming the decision."""


class SideDispatcher:
    """A trusted adapter binds one caller to one team. The command carries no authority."""

    def __init__(self):
        self.session = uuid4().hex
        self.revision = 0
        self.current = None
        self.snapshot = None
        self.receipts = {}

    def invalidate(self, *, expire_pending=False):
        self.current = self.snapshot = None
        if expire_pending:
            for action_id, receipt in self.receipts.items():
                if receipt["status"] == "pending":
                    self.settle(action_id, "expired")

    def publish(self, *, fixture, slot, team, phase, decision, observation, rules, actions):
        data = dict(schema=SCHEMA, observation=observation, rules=rules, actions=actions)
        position = dict(session=self.session, fixture=fixture, slot=slot, team=team, phase=phase, decision=decision)
        snapshot = encoded([position, data])
        if snapshot != self.snapshot:
            self.snapshot = snapshot
            self.revision += 1
            self.current = SideView(encoded(dict(data, identity=dict(position, revision=self.revision))))
        return self.current

    def receipt(self, action_id):
        if type(action_id) is not str:
            raise ValueError("Invalid match action ID.")
        receipt = self.receipts.get(action_id)
        return json.loads(encoded(receipt)) if receipt else None

    def settle(self, action_id, status, effective=None):
        previous = self.receipts[action_id]
        if previous["status"] != "pending" or status not in ("applied", "refused", "expired"):
            raise ValueError("The match request cannot be settled.")
        self.receipts[action_id] = dict(previous, status=status, effective=effective)

    def submit(self, command, apply):
        """Compare against the freshly published stop, then call its native adapter once."""
        fields = {"schema", "identity", "action_id", "action", "value"}
        if (type(command) is not dict or set(command) != fields or command["schema"] != COMMAND
                or type(command["action"]) is not str or type(command["identity"]) is not dict
                or type(command["action_id"]) is not str or not command["action_id"].strip()
                or len(command["action_id"]) > 96):
            return self._reply("refused", reason="invalid_command")
        action_id, action = command["action_id"], command["action"]
        active = self.current.to_wire() if self.current else None
        identity = command["identity"]
        if active and any(identity.get(key) != active["identity"][key] for key in ("slot", "team")):
            return self._reply("refused", action_id, "wrong_side")
        if action_id in self.receipts:
            return self._reply("refused", action_id, "duplicate")
        try:
            same_identity = active is not None and encoded(identity) == encoded(active["identity"])
        except (ValueError, TypeError):
            return self._reply("refused", action_id, "invalid_command")
        if not same_identity:
            return self._reply("expired", action_id, "decision_changed")
        if action not in active["actions"]:
            return self._reply("refused", action_id, "action_unavailable")
        try:
            status, effective = apply(action, command["value"], active)
        except RefuseAction:
            return self._reply("refused", action_id, "illegal_value")
        receipt = self._reply(status, action_id, effective=effective)
        self.receipts[action_id] = receipt
        if status != "refused":
            self.invalidate()
        return self.receipt(action_id)

    @staticmethod
    def _reply(status, action_id=None, reason=None, effective=None):
        return dict(schema=RECEIPT, action_id=action_id, status=status, reason=reason, effective=effective)


def tactic_state(defaults, overrides):
    """The first four team bits have a separate nullable personal instruction."""
    return dict(defaults=defaults[:4], overrides=overrides,
                effective=[defaults[index] if value is None else value for index, value in enumerate(overrides)])


def visible_events(events):
    """Event facts already emitted at this stop. Engine event payloads stay private."""
    return [dict(kind=event["kind"], minute=event["minute"], score=list(event["score"]))
            for event in events if event["kind"] in PUBLIC_EVENTS]


def visible_score(score, events):
    """[confirmed: F030] From the first shootout event the board counts kicks separately."""
    regular, shootout = None, None
    for event in events:
        if event["kind"] == "shootout":
            regular, shootout = list(event["data"]["score_120"]), [0, 0]
        elif event["kind"] == "shootout_kick":
            shootout = list(event["data"]["shootout_score"])
    if regular is not None:
        return {"score": regular, "shootout_score": shootout}
    return {"score": list(score)}


def energy_bar(energy):
    """[confirmed: F008] The card's 14-cell energy bar, not the underlying byte."""
    return energy * 14 // 32 if 0 <= energy <= 32 else None


def mark_is_current(mark, targets):
    return None if mark is None else mark == 0 or mark in targets


def require(condition):
    if not condition:
        raise RefuseAction("The requested value is not legal at this stop.")
