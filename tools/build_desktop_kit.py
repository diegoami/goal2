"""Build the optional desktop match library from the goal2rust T83 sources."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROVEN_SOURCE = "0b2e8acc9522bcbbfde9c696e7f544e44246f56d"


def build(source, target, out):
    build_inputs = ["Cargo.toml", "Cargo.lock", "crates"]
    # [derived: goal2rust T83] Bind this build to the source used by the web match adapter's parity proof.
    # Ignore unrelated repository files, including changes to the hosted web copy.
    changed = subprocess.run(
        ["git", "-C", str(source), "diff", "--quiet", PROVEN_SOURCE, "--", *build_inputs],
        capture_output=True,
    )
    untracked = subprocess.check_output(
        ["git", "-C", str(source), "ls-files", "--others", "--exclude-standard", "--", *build_inputs],
    )
    if changed.returncode or untracked:
        raise SystemExit(f"Use goal2rust's T83 build sources ({PROVEN_SOURCE}) to build the desktop kit.")
    subprocess.run(
        ["cargo", "build", "--release", "--locked", "-p", "goal2-kit", "--lib", "--target-dir", str(target)],
        cwd=source, check=True,
    )
    filename = {"win32": "goal2_kit.dll", "darwin": "libgoal2_kit.dylib"}.get(sys.platform, "libgoal2_kit.so")
    out.mkdir(parents=True, exist_ok=True)
    library = out / filename
    shutil.copyfile(target / "release" / filename, library)
    proven = json.loads((ROOT / "goal2/webapp/engine/rust.json").read_text(encoding="utf-8"))
    record = {"source": PROVEN_SOURCE, "sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
              "engine": proven["engine"]}
    library.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return library


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("goal2rust", type=Path, help="goal2rust source checkout")
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / ".cache/desktop-kit")
    args = parser.parse_args()
    source = args.goal2rust.resolve()
    target = args.target_dir.resolve() if args.target_dir else source / "target"
    print(build(source, target, args.out.resolve()))


if __name__ == "__main__":
    main()
