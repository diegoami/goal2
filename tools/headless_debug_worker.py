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
MODE = {"mode": "debug", "backend": "python-port", "engine_revision": UPSTREAM}
DEBUG_ACTIONS = {"debug_view", "debug_submit", "debug_observe", "debug_audit"}


@contextmanager
def local_engine(archaeology):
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
        for name, digest in ENGINE_FILES.items():
            path = f"runtime/original_match/{name}"
            data = subprocess.run(["git", "-C", str(archaeology), "show", f"{UPSTREAM}:{path}"],
                                  check=True, stdout=subprocess.PIPE).stdout
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"debug engine file differs from its pin: {name}")
            (stage / name).write_bytes(data)
        # Scope the alternate package to the child. Engine tables still come from Goal2.
        goal2.engine.__path__ = [temporary, *goal2.engine.__path__]
        yield


def serve(run_id):
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season_wire import encode_observation
    from goal2.game.season_worker import SeasonRequestError, SeasonWorker

    worker = SeasonWorker(prematch_factory=partial(PrematchSeam, debug_run_id=run_id))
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
            if isinstance(action, str) and action in DEBUG_ACTIONS:
                reply = debug_request(header, debug)
            else:
                if action == "open" and (opened or "watch" in header or "keys" in header):
                    raise SeasonRequestError("debug worker needs one managed fixture input")
                if action == "configure" and match is not None:
                    if match.side is None:
                        raise SeasonRequestError("debug requires a managed Python match")
                    if set(header) - {"op", "request", "action", "frames"}:
                        raise SeasonRequestError("the local tactic proof uses native match configuration")
                waiting = (match.waiting if match is not None else None) or {}
                if action == "answer" and debug is not None and waiting.get("context") == "pre_match":
                    answer = header.get("answer")
                    if not isinstance(answer, dict) or set(answer) - {"captain"}:
                        raise SeasonRequestError("the debug pre-match answer only plays with an optional captain")
                    if debug.view()["actions"]:
                        raise SeasonRequestError("submit hold or an edit before answering pre-match")
                reply = worker.dispatch(header)
                opened |= action == "open"
                reply.pop("state", None)
                if "observation" in reply:
                    reply["observation"] = encode_observation(reply["observation"])
            emit(dict(MODE, ok=True, **reply))
            if action in ("resume", "discard") and reply.get("action") == action:
                return 0
        except (json.JSONDecodeError, SeasonRequestError) as exc:
            emit(dict(MODE, ok=False, request=request, status="refused", error=str(exc)))
        except Exception as exc:
            emit(dict(MODE, ok=False, request=request, status="failed", error=str(exc)))
            return 1
    return 0


def debug_request(header, debug):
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
            if not expected <= command.keys() or command.keys() - expected - {"tactic", "value"}:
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


def emit(packet):
    print(json.dumps(packet, sort_keys=True, separators=(",", ":"), allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archaeology", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    if not args.run_id.strip():
        parser.error("--run-id must be nonempty")
    if sys.implementation.name != "pypy":
        parser.error("the local debug worker requires PyPy")
    with local_engine(args.archaeology):
        return serve(args.run_id)


if __name__ == "__main__":
    sys.exit(main())
