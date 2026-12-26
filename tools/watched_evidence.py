"""[designed: T62] Pinned, ignored verification inputs; never an application caller."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "ce3a811ae4643c4d543ab40d4895892205e196b4"
# [designed: T405] T152 (goal2-archaeology #763, #764): match.py takes a player's position at an ordinary pause. No port module changes.
# [designed: T394] T150 and T151 (goal2-archaeology #761, #762): shorter paths for the registers, memory and calls in port/{__init__,engine,guest,mem,
# runtime}.py, and two new files, port/_compiled.py and port/_fast.pyx, the optional compiled part. No rule module changes.
# [designed: T391] T149 (goal2-archaeology #759) changes port/engine.py (the time limit counts work) and one docstring of match.py.
# [designed: T383] T148 (goal2-archaeology #757) changes match.py alone: Match.quick(), R in play without a decision.
# [designed: T368] The merged T147 changes match.py and screens.py for ordinary-pause tactics.
# [designed: T234/#819] Accepted T138b full selected-bench facade.
# Only three runtime files change; retain the link-complete README override.
# All port bodies/tables and default consumers remain unchanged.
# [designed: T170i/#705] The pin moves to the merged T140 (route.py's play_action, the new port/preplay.py); the kit's
# other files are byte-identical at that commit, and match.py and the README keep their overrides.
# [designed: T330] The pin moves to the merged T144 (#749): route.py, port/route.py and port/ageing.py (the year
# rollover); the other files are byte-identical there.
# [designed: T350] The pin moves to the merged T145 (#750, 05cbc108): match.py, screens.py and route_team.py (F2, rename a
# player); match.py there carries T132's prove passthrough (#738), which calls the Prover with `sites`, so port/prove.py
# (byte-identical at c6421600 and 05cbc108) comes with it. The overrides of match.py (47bd67c2) and port/prove.py (cf89f932)
# end. Only the README stays at 0f9f87f4: upstream's later READMEs link to files outside goal2 (T234, tools/check_links.py).
SOURCE_OVERRIDES = {'runtime/original_match/README.md': '0f9f87f405282ce2a0461679ac71395d35e76e3a'}
IMAGES = {
    "d68e48c734a742a6-E011-r0001-watchstart.sav": "d68e48c734a742a63e707a8c451b9011ef03b452ebd91f239d86f875464e07a9",
    "e0afff6751747233-e006-1000-r0001.sav": "e0afff6751747233f6ab8b9ba73dab0790b7509f15257ed7ae24f528b935657d",
    "3789d8490d2b42d8-e006-2100-r0005.sav": "3789d8490d2b42d8a589fec2afeb51de0ace4b4c5d1e5e24ff232321874dd106",
}


def archaeology():
    from check_provenance import _archaeology
    return _archaeology()


def source_bytes(path):
    commit = SOURCE_OVERRIDES.get(path,SOURCE)
    return subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=archaeology())


def verify_vendor():
    manifest = json.loads((ROOT / "tools/watched-kit-hashes.json").read_text())
    if manifest["source"] != SOURCE:
        raise ValueError("kit manifest source pin differs")
    if manifest.get("source_overrides",{}) != SOURCE_OVERRIDES:
        raise ValueError("kit manifest source overrides differ")
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "goal2/engine/original_match").rglob("*")
              if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}
    if actual != set(manifest["files"]):
        raise ValueError("kit file set differs from accepted source")
    for rel, digest in manifest["files"].items():
        raw = source_bytes("runtime/original_match/" + Path(rel).relative_to("goal2/engine/original_match").as_posix())
        if hashlib.sha256(raw).hexdigest() != digest or (ROOT / rel).read_bytes() != raw:
            raise ValueError(f"vendored kit differs from accepted source: {rel}")
    return len(actual)


def stage(cache=None):
    """[designed] Export exact upstream verification sources to ignored cache, never alter upstream."""
    verify_vendor()
    for source in {SOURCE,*SOURCE_OVERRIDES.values()}:
        subprocess.run(["git", "merge-base", "--is-ancestor", source, "origin/main"], cwd=archaeology(), check=True)
    cache = Path(cache or ROOT / ".cache")
    override_key = hashlib.sha256(json.dumps(SOURCE_OVERRIDES,sort_keys=True).encode()).hexdigest()[:12]
    folder = cache / ("watched-evidence-" + SOURCE[:12] + "-" + override_key)
    paths = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", SOURCE], cwd=archaeology(), text=True).splitlines()
    exact = {"tests/test_original_match.py", "tests/mutations_original_match.py",
             "experiments/E032-match-engine-inventory/compare.py", "experiments/E032-match-engine-inventory/record_schema.py",
             "experiments/E032-match-engine-inventory/out/timing-delay20-kickoff-20261015.jsonl",
             "experiments/E032-match-engine-inventory/out/timing-delay20-8seeds-20261015.jsonl",
             "experiments/E021-m0-whole-match/out/20261011T201945897620Z-none-E011-r0001.json"}
    for rel in paths:
        wanted = (rel in exact or rel.startswith("runtime/original_match/")
                  or rel.startswith(("runtime/emul/", "runtime/driver/")) and rel.endswith(".py")
                  or rel.startswith(("experiments/E033-original-match-kit/", "experiments/E034-kit-competitive/")) and rel.endswith(".py")
                  or rel.startswith("static/goal-exe/code/seg_000E_") and rel.endswith(".asm"))
        if wanted:
            target = folder / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            raw = source_bytes(rel)
            if not target.exists() or target.read_bytes() != raw:
                target.write_bytes(raw)
    for name, sha in IMAGES.items():
        origin = cache / name
        if not origin.is_file():
            raise FileNotFoundError(f"missing verified image {origin}; supply E006 asset {name} (SHA-256 {sha})")
        if hashlib.sha256(origin.read_bytes()).hexdigest() != sha:
            raise ValueError(f"image hash mismatch: {origin}; expected {sha}")
        target = folder / ".cache/dl" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            shutil.copyfile(origin, target)
    return folder
