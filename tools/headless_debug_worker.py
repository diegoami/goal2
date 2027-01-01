"""[designed: Goal2 Lab #13] Local JSON-lines worker for the retained debug match."""

import argparse
from contextlib import contextmanager
from functools import partial
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


UPSTREAM = "eac15c7110b0585d984a177c91abdb9e05305b97"
BASE_MATCH = "61335a338cce8dda344084c3842954cd32978b64f03f6cbcabeb1da8d0e5954c"
ENGINE_FILES = {
    "match.py": "d6133fe6362df8bc019c2f8f15b686192a4cbe585141ccb3aea26a448bf67746",
    "headless_debug.py": "ba9c4892aa132b90c3acffb2d3d4a9916e59c71c3e05e41b64eb6f486fa3f898",
}
SETUP_UPSTREAM = "eaac10d63776131f6307ecb2411002a59edd1fbc"
SETUP_FILES = {
    **ENGINE_FILES,
    "match.py": "038c1ef227ffa9c45d8bce0dcb8191a3ddb24b5c1a2999e5dc6ae00804de7c0a",
    "headless_setup.py": "c723bb38716d8a003db75207929cdc29ec4e8ef3227a568b0ef7a1dcf6f20d4f",
}
LIVE_UPSTREAM = "e54b7d85fd6890f035b4d82c1ee7513e2072d5d8"
LIVE_FILES = {
    **SETUP_FILES,
    "match.py": "391b3225cb639fd54b332649e1e514705db77fedba05a9cbe24983275facd795",
    "headless_setup.py": "6fad6c34289d283ccbb9c34d9cc38c65dee263985f5fd8a7d90ad10c820290c7",
    "headless_live.py": "f504034d767e9913e5084e206fc346aa123abe631cf312a51b07a349cd8b5500",
}
OPPONENT_UPSTREAM = "e12df9955704d8f275900fb979b7a655a6cc41b8"
OPPONENT_FILES = {
    **LIVE_FILES,
    "headless_live.py": "988ac8a75259c19290d25d65eb56fe1717417bd46779f2335f78f1691896e130",
    "headless_opponent.py": "30fc07d295346ec8b43dc0fbe5b1ca66400ffa87208d93d212fecb73e7151bf6",
}
DEBUG_ACTIONS = {"debug_view", "debug_submit", "debug_observe", "debug_audit"}
LIVE_ACTIONS = {"debug_live_view", "debug_live_submit", "debug_advance", "debug_result"}
CONTRACT_ACTIONS = {"match_view", "match_command", "match_receipt"}


@contextmanager
def local_engine(archaeology, revision, files):
    """Use the pinned debug deltas in this child, leaving the release vendor tree intact."""
    import goal2.engine

    base = Path(__file__).resolve().parents[1] / "goal2/engine/original_match"
    if hashlib.sha256((base / "match.py").read_bytes()).hexdigest() != BASE_MATCH:
        raise ValueError("Goal2's match vendor differs from the debug pin's parent")
    if "goal2.engine.original_match" in sys.modules:
        raise RuntimeError("start debug in a fresh worker before importing the engine")
    with TemporaryDirectory(prefix="goal2-debug-") as temporary:
        stage = Path(temporary) / "original_match"
        shutil.copytree(base, stage, ignore=shutil.ignore_patterns("__pycache__", "*.so", "*.pyd"))
        for name, digest in files.items():
            path = f"runtime/original_match/{name}"
            data = subprocess.run(["git", "-C", str(archaeology), "show", f"{revision}:{path}"],
                                  check=True, stdout=subprocess.PIPE).stdout
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"debug engine file differs from its pin: {name}")
            (stage / name).write_bytes(data)
        # Scope the alternate package to the child. Engine tables still come from Goal2.
        goal2.engine.__path__ = [temporary, *goal2.engine.__path__]
        yield


def serve(run_id, revision, controllers, live=False, rules="original", case_image=None, opponent_choices=False,
          match_contract=False):
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season_wire import encode_observation
    from goal2.game.season_worker import SeasonRequestError, SeasonWorker

    mode = {"mode": "debug", "backend": "python-port", "engine_revision": revision}
    if controllers is not None:
        mode["rules"] = rules if live else "original-friendly"
    if opponent_choices:
        mode["opponent_choices"] = True
    worker = SeasonWorker(prematch_factory=partial(PrematchSeam, debug_run_id=run_id, debug_live=live,
                                                  debug_controllers=controllers,
                                                  debug_opponent_choices=opponent_choices))
    contract = None
    if match_contract:
        from goal2.game.headless_match_contract import HeadlessContract
        contract = HeadlessContract(rules)
    opened = False
    for line in sys.stdin:
        request = None
        try:
            header = json.loads(line)
            if not isinstance(header, dict):
                raise SeasonRequestError("expected a JSON request object")
            request = header.get("request")
            action = header.get("action")
            match = worker.session.pending_match if worker.session else None
            debug = match.headless_debug if match is not None else None
            if action == "open_case":
                if opened or case_image is None:
                    raise SeasonRequestError("a synthetic trial requires its own pinned local case image")
                reply = open_case(header, worker, case_image, run_id, controllers, rules, opponent_choices)
                opened = True
            elif contract is not None and isinstance(action, str) and action in CONTRACT_ACTIONS:
                reply = contract_request(header, debug, contract)
            elif contract is not None and action in ("debug_submit", "debug_live_submit"):
                raise SeasonRequestError("this worker admits script commands through its side-bound match contract")
            elif live and isinstance(action, str) and action in LIVE_ACTIONS:
                reply = live_request(header, debug, worker, match, opponent_choices)
                if contract is not None and action == "debug_advance":
                    contract.advanced(debug)
            elif isinstance(action, str) and action in DEBUG_ACTIONS:
                reply = debug_request(header, debug, setup_mode=controllers is not None)
            else:
                if action == "open" and (opened or case_image is not None or "watch" in header or "keys" in header):
                    raise SeasonRequestError("debug worker needs one managed fixture input")
                if case_image is not None and action not in ("next", "answer", "pause", "discard"):
                    raise SeasonRequestError("a synthetic trial does not publish to a season")
                if action == "configure" and match is not None:
                    if match.side is None:
                        raise SeasonRequestError("debug requires a managed Python match")
                    if set(header) - {"op", "request", "action", "frames"}:
                        raise SeasonRequestError("the local debug worker selects the rule profile")
                    if live and match.opts["kind"] not in (1, 200):
                        raise SeasonRequestError("live debug admits ordinary friendly or cup squads")
                    if live and rules == "owner":
                        from goal2.game.substitutions import owner_budget
                        header = dict(header, substitutions=owner_budget(match.opts["kind"]))
                waiting = (match.waiting if match is not None else None) or {}
                if action == "answer" and debug is not None and waiting.get("context") == "pre_match":
                    answer = header.get("answer")
                    if not isinstance(answer, dict) or set(answer) - {"captain"}:
                        raise SeasonRequestError("the debug pre-match answer only plays with an optional captain")
                    if debug.view()["actions"]:
                        raise SeasonRequestError("submit hold or an edit before answering pre-match")
                    if controllers is not None:
                        if answer:
                            raise SeasonRequestError("select a debug captain through the scripted team's setup")
                        if debug.captain is not None:
                            header = dict(header, answer={"captain": debug.captain})
                if (live and action == "answer" and debug is not None
                        and waiting.get("context") != "pre_match"):
                    raise SeasonRequestError("advance live decisions through the side-bound debug interface")
                reply = worker.dispatch(header)
                if contract is not None:
                    if action == "answer":
                        contract.reset_stop()
                    elif action == "next":
                        contract.record(reply, debug)
                    elif action in ("resume", "discard"):
                        contract.finish()
                opened |= action == "open"
                reply.pop("state", None)
                if "observation" in reply:
                    reply["observation"] = encode_observation(reply["observation"])
            emit(dict(mode, ok=True, **reply))
            if action in ("resume", "discard") and reply.get("action") == action:
                return 0
        except (json.JSONDecodeError, SeasonRequestError) as exc:
            emit(dict(mode, ok=False, request=request, status="refused", error=str(exc)))
        except Exception as exc:
            emit(dict(mode, ok=False, request=request, status="failed", error=str(exc)))
            return 1
    return 0


def contract_request(header, debug, contract):
    from goal2.game.season_worker import SeasonRequestError

    action, request = header["action"], header.get("request")
    arguments = {"match_command": {"command"}, "match_receipt": {"session", "action_id"}}
    fields = {"op", "request", "action"} | arguments.get(action, set())
    if header.get("op") != "season" or set(header) != fields or type(request) is not int or request < 1:
        raise SeasonRequestError("invalid match contract request")
    if action == "match_view":
        current = contract.view(debug)
        result = {"view": current[0].to_wire() if current else None}
    elif action == "match_command":
        result = {"receipt": contract.submit(debug, header["command"])}
    else:
        action_id, session = header["action_id"], header["session"]
        if type(action_id) is not str or type(session) is not str:
            raise SeasonRequestError("invalid match receipt address")
        result = {"receipt": contract.receipt(session, action_id)}
    return dict(result, request=request, action=action)


def debug_request(header, debug, *, setup_mode):
    from goal2.game.season_worker import SeasonRequestError

    action, request = header["action"], header.get("request")
    fields = {"op", "action", "request"}
    if action == "debug_submit":
        fields.add("command")
    if (header.get("op") != "season" or set(header) != fields
            or type(request) is not int or request < 1):
        raise SeasonRequestError("invalid local debug request")
    if debug is None:
        raise SeasonRequestError("no configured debug match")
    try:
        if action == "debug_submit":
            command = header["command"]
            if not isinstance(command, dict) or not isinstance(command.get("fixture"), list):
                raise SeasonRequestError("debug command needs a fixture array")
            command = dict(command, fixture=tuple(command["fixture"]))
            expected = {"run_id", "fixture", "phase", "decision", "revision", "slot", "team", "action_id", "action"}
            optional = {"setup"} if setup_mode else {"tactic", "value"}
            if not expected <= command.keys() or command.keys() - expected - optional:
                raise SeasonRequestError("invalid debug command fields")
            result = debug.submit(**command)
        elif action == "debug_view":
            result = debug.view()
        elif action == "debug_observe":
            result = debug.observe()
        else:
            result = debug.native_changes
    except ValueError as exc:
        raise SeasonRequestError(str(exc)) from exc
    return dict(request=request, action=action, debug=result)


def open_case(header, worker, case_image, run_id, controllers, rules, opponent_choices):
    from types import SimpleNamespace
    from goal2.engine.original_match import Fixture, Image, Match
    from goal2.game.season_worker import SeasonRequestError
    from goal2.game.substitutions import owner_budget

    fields = {"op", "request", "action", "source_sha256", "fixture", "managed", "seed", "delay", "frames"}
    fixture = header.get("fixture")
    request = header.get("request")
    seed = header.get("seed")
    if (header.get("op") != "season" or set(header) != fields or type(request) is not int or request < 1
            or type(fixture) is not list or len(fixture) != 4 or any(type(n) is not int for n in fixture)
            or fixture[3] not in (1, 200) or type(header["managed"]) is not int
            or seed is not None and (type(seed) is not int or not 0 <= seed <= 65535)
            or type(header["delay"]) is not int or not 0 <= header["delay"] <= 255
            or type(header["frames"]) is not bool):
        raise SeasonRequestError("invalid pinned synthetic case")
    try:
        raw = case_image.read_bytes()
        if hashlib.sha256(raw).hexdigest() != header["source_sha256"]:
            raise ValueError("synthetic image SHA-256 differs from the declared source")
        first, second, index, kind = fixture
        match = Match.debug_fixture(
            Image.from_savestate(raw), Fixture(first, second, index, kind),
            managed=header["managed"], seed=seed, delay_byte=header["delay"],
            controllers=controllers, run_id=run_id, ticks=header["frames"],
            substitutions=owner_budget(kind) if rules == "owner" else None,
        )
    except (OSError, ValueError) as exc:
        raise SeasonRequestError(str(exc)) from exc
    if opponent_choices:
        match.headless_debug.enable_opponent_choices()
    worker.session = SimpleNamespace(pending_match=match)
    worker.seam = object()
    worker.stream = iter(match.events())
    worker.frames = header["frames"]
    return dict(request=request, action="open_case")


def live_request(header, debug, worker, match, opponent_choices):
    from goal2.game.season_worker import SeasonRequestError

    action, request = header["action"], header.get("request")
    required = {"op", "action", "request"}
    if action == "debug_live_submit":
        required.add("command")
    elif action == "debug_advance":
        required.update(("decision", "live_decision"))
    if (header.get("op") != "season" or set(header) != required
            or type(request) is not int or request < 1 or debug is None):
        raise SeasonRequestError("invalid live debug request")
    try:
        if action == "debug_live_view":
            result = debug.live_view()
        elif action == "debug_advance":
            if type(header["decision"]) is not int or header["decision"] != worker.decision:
                raise ValueError("advance requires the current native decision")
            debug.advance_live(header["live_decision"])
            worker.decision = None
            result = None
        elif action == "debug_result":
            if not (match.over and worker.exhausted and worker.decision is None):
                raise ValueError("read the official result after all events")
            result = dict(result=match.result(), draws=match.st["draws"], native_changes=debug.native_changes,
                          fixed_applications=debug.fixed_applications)
            if opponent_choices:
                result["opponent_choices"] = debug.opponent_choices
        else:
            command = header["command"]
            required = {"run_id", "fixture", "phase", "decision", "revision", "slot", "team", "action_id", "action"}
            if (not isinstance(command, dict) or not isinstance(command.get("fixture"), list)
                    or not required <= command.keys() or command.keys() - required - {"value"}):
                raise ValueError("invalid live debug command")
            result = debug.submit_live(**dict(command, fixture=tuple(command["fixture"])))
    except ValueError as exc:
        raise SeasonRequestError(str(exc)) from exc
    return dict(request=request, action=action, debug=result)


def emit(packet):
    print(json.dumps(packet, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archaeology", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--controllers", nargs=2, choices=("native", "script"),
                        help="opt into two-sided setup in fixture slot order")
    parser.add_argument("--live", action="store_true", help="enable live decisions for the declared controllers")
    parser.add_argument("--rules", choices=("original", "owner"), default="original")
    parser.add_argument("--case-image", type=Path, help="read a pinned local synthetic fixture source")
    parser.add_argument("--opponent-choices", action="store_true",
                        help="expose the scripted opposing side's additional native choice sites")
    parser.add_argument("--match-contract", action="store_true", help="use the side-bound policy view and command interface")
    args = parser.parse_args()
    if (args.live and args.controllers is None) or ((args.rules == "owner" or args.case_image is not None) and not args.live):
        parser.error("--live requires --controllers, and owner rules or a case image require --live")
    if args.opponent_choices and not args.live:
        parser.error("--opponent-choices requires --live")
    if args.match_contract and not args.live:
        parser.error("--match-contract requires --live")
    if not args.run_id.strip():
        parser.error("--run-id must be nonempty")
    if sys.implementation.name != "pypy":
        parser.error("the local debug worker requires PyPy")
    revision, files = (UPSTREAM, ENGINE_FILES) if args.controllers is None else (SETUP_UPSTREAM, SETUP_FILES)
    if args.opponent_choices:
        revision, files = OPPONENT_UPSTREAM, OPPONENT_FILES
    elif args.live:
        revision, files = LIVE_UPSTREAM, LIVE_FILES
    with local_engine(args.archaeology, revision, files):
        return serve(args.run_id, revision, args.controllers, args.live, args.rules, args.case_image,
                     args.opponent_choices, args.match_contract)


if __name__ == "__main__":
    sys.exit(main())
