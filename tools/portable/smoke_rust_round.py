"""[designed: #1290] Compare a full career round under the two packaged match backends."""
import argparse
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("save", "library", "harness", "out"):
        parser.add_argument(f"--{argument}", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.harness.resolve()))
    from goal2_seam import Pair, play_match
    from goal2.engine.original_match.assets import REFERENCE, reference_image
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables, rust_match, season_worker

    rust_match.install_desktop(args.library)
    record = json.loads(args.library.with_suffix(".json").read_text(encoding="utf-8"))
    pair = Pair(rust_match, season_worker, rust_match.CtypesBackend(args.library), record["engine"])
    if args.save.name != REFERENCE["asset"] or not args.save.is_file():
        raise ValueError(f"the comparison needs the cached reference save {REFERENCE['asset']}")
    state = Image.from_savestate(reference_image(args.save.parent)).state(engine_tables.load())
    matches = []
    try:
        _, refusal = pair.send("open", state=state, watch=True)
        if refusal:
            raise RuntimeError(f"career save refused: {refusal}")
        for _ in range(20):
            reply, refusal = pair.send("press")
            if refusal:
                raise RuntimeError(f"career round refused: {refusal}")
            while pair.plain.session.pending_match is not None:
                plain, native = pair.matches()
                if isinstance(plain, rust_match.RustMatch) or not isinstance(native, rust_match.RustMatch):
                    raise RuntimeError("expected separate PyPy and Rust matches")
                reply, row = play_match(pair, "plain", plain.side is None)
                matches.append(dict(row, kind=plain.opts["kind"]))
            if matches and reply["observation"]["status"] == "complete":
                _, refusal = pair.send("open", state=reply["state"], watch=True)
                if refusal:
                    raise RuntimeError(f"completed career state refused on reopen: {refusal}")
                break
        else:
            raise RuntimeError("the fixture did not complete a watched career round")
        if not any(row["frames"] for row in matches):
            raise RuntimeError("the comparison produced no sampled match frames")
        result = dict(matches=matches, requests=pair.number, replies_sha256=pair.seen.hexdigest())
        args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    finally:
        pair.plain.close()
        pair.native.close()


if __name__ == "__main__":
    main()
