"""[designed: owner, 2026-12-16 and 2026-12-24, #1130; T393] The web app: a folder of files any web host can serve (docs/web-app.md).

    python tools/build_web.py build [--out dist/web] [--goal-dat-url URL] [--downloads DIR]
    python tools/build_web.py serve [--out dist/web] [--port 8000] [--goal-dat FILE]

The folder: goal2/webapp/static as it is; `pyodide/`, the pinned release's runtime; `goal2.zip`, goal2's own modules without the window's, with the
engine's compiled part (goal2/webapp/engine) beside its source;
`kick.wav` and `whistle.wav`, goal2's own match sounds; `theme.css`, `glyphs.json` and `panels.json`, written from goal2/ui's colours, line-art letters and
sheets of the original's screens so that they have one source; `config.json`, with the URL the
page loads GOAL.DAT from (default `GOAL.DAT`, beside the page). GOAL.DAT itself is never in the folder: whoever deploys puts it at that URL (CLAUDE.md
rule 14). `serve` serves the folder on this computer, with GOAL.DAT read from FILE, for a try or a test.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
OUT = ROOT / "dist" / "web"
PYODIDE = {"version": "314.0.8", "url": "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz",
           "sha256": "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb"}
RUNTIME = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")
PACKAGES = ("ai", "core", "data", "desktop", "engine", "game", "webapp")
WINDOW = {"PySide6", "pygame", "unicorn"}       # what a browser does not have: a module that imports one of them stays out
WITHOUT_WINDOW = ("goal2/ui/__init__.py", "goal2/ui/saves.py", "goal2/ui/replays.py", "goal2/ui/kits.py", "goal2/ui/panels.py")   # the saved games', the recorded goals', the kits' and the original's sheets' rules, one for both (T395, T396, T398, T410)
FONT = "PxPlus_IBM_VGA_8x16.ttf"
COMPILED = ROOT / "goal2/webapp/engine"         # the engine's compiled part for the browser, and build.json, its record


def fetch(folder):
    """The pinned Pyodide package, downloaded once into `folder`."""
    path = Path(folder) / PYODIDE["url"].rsplit("/", 1)[1]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(PYODIDE["url"]) as reply:
            path.write_bytes(reply.read())
    found = hashlib.sha256(path.read_bytes()).hexdigest()
    if found != PYODIDE["sha256"]:
        raise SystemExit(f"{path}: SHA-256 {found}, not the pinned {PYODIDE['sha256']}")
    return path


def imports(path):
    """The top-level packages a module imports when it is loaded."""
    names = set()
    for node in ast.parse(path.read_text(encoding="utf8")).body:
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def modules():
    """goal2's files for the browser: every module that loads without the window's libraries, and the data files beside them."""
    from check_premerge import FORBIDDEN
    files = [ROOT / "goal2" / "__init__.py", *(ROOT / name for name in WITHOUT_WINDOW)]
    for package in PACKAGES:
        for path in sorted((ROOT / "goal2" / package).rglob("*")):
            where = path.relative_to(ROOT / "goal2" / package).parts
            if not path.is_file() or "__pycache__" in where or where[0] in ("static", "fonts") or path.suffix in (".md", ".pyx", ".so", ".pyd"):
                continue
            if package == "webapp" and where[0] == "engine":
                continue                        # its module goes beside its source: compiled()
            if path.suffix == ".py" and imports(path) & WINDOW:
                continue
            if path.suffix.lower() in FORBIDDEN:
                raise SystemExit(f"{path}: an original game's file type does not go into the web app (CLAUDE.md rule 14)")
            files.append(path)
    return files


def compiled():
    """[designed: T394] The engine's compiled part and its place in the zip; refused unless it is the one built from the vendored source."""
    record = json.loads((COMPILED / "build.json").read_text(encoding="utf8"))
    module = COMPILED / record["module"]
    for path, wanted in ((module, record["sha256"]), (ROOT / record["source"], record["source_sha256"])):
        if hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
            raise SystemExit(f"{path} is not the one of {COMPILED / 'build.json'}: build the module again (docs/web-app.md)")
    if record["pyodide"] != PYODIDE["version"]:
        raise SystemExit(f"the compiled part is for Pyodide {record['pyodide']}, not {PYODIDE['version']}")
    return module, str(Path(record["source"]).with_name(record["module"]).as_posix())


def rust_engine():
    """[designed: step 6] The Rust match engine's module and its record; refused unless the module is the recorded one. Returns the module
    and the record's place in the zip."""
    record = json.loads((COMPILED / "rust.json").read_text(encoding="utf8"))
    module = COMPILED / record["module"]
    if hashlib.sha256(module.read_bytes()).hexdigest() != record["sha256"]:
        raise SystemExit(f"{module} is not the one of {COMPILED / 'rust.json'}: build the module again (docs/web-app.md)")
    return module, (COMPILED / "rust.json", "goal2/webapp/engine/rust.json")


def theme_css():
    """goal2/ui/theme.py's colours as custom properties."""
    from goal2.ui import theme
    colours = {name: value for name, value in vars(theme).items() if name.isupper() and isinstance(value, str) and re.fullmatch("#[0-9a-f]{6}", value)}
    return ":root {\n" + "".join(f"  --{name.lower().replace('_', '-')}: {value};\n" for name, value in colours.items()) + "}\n"


def glyphs():
    """goal2/ui/stencil.py's letters and measures, read from its source: the module itself needs the window's library."""
    found = {}
    for node in ast.parse((ROOT / "goal2/ui/stencil.py").read_text(encoding="utf8")).body:
        target = node.targets[0] if isinstance(node, ast.Assign) else node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(target, ast.Tuple):
            found |= dict(zip((name.id for name in target.elts), ast.literal_eval(node.value)))
        elif isinstance(target, ast.Name) and target.id in ("CONDENSE", "SPACE", "GLYPHS"):
            found[target.id] = ast.literal_eval(node.value)
        elif isinstance(target, ast.Subscript) and target.value.id == "GLYPHS":
            letter = ast.literal_eval(target.slice)
            found["GLYPHS"][letter] = [found["SPACE"], []] if letter == " " else ast.literal_eval(node.value)
    return {name: found[name] for name in ("CONDENSE", "GAP", "SPACE", "GLYPHS")}


def sheets():
    """[designed: owner, 2026-12-26, #1241; T410] goal2/ui/panels.py's sheets, the ones the window paints."""
    from goal2.ui import panels
    return panels.web()


def cue(name):
    """[designed: T398] A match sound of goal2/ui/match_sound.py, goal2's own, as a WAV file."""
    from goal2.ui.match_sound import SAMPLE_RATE, samples
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        sound.writeframes(samples(name))
    return file.getvalue()


def opponent_engine(archaeology):
    """[designed: Lab #2] Use the same checked #765 files as the local debug child."""
    from headless_debug_worker import BASE_MATCH, ENGINE_FILES, UPSTREAM
    source = ROOT / "goal2/engine/original_match/match.py"
    if hashlib.sha256(source.read_bytes()).hexdigest() != BASE_MATCH:
        raise SystemExit("The browser engine vendor differs from the #765 pin's parent.")
    staged = {}
    for name, digest in ENGINE_FILES.items():
        relative = f"runtime/original_match/{name}"
        data = subprocess.check_output(["git", "-C", str(archaeology), "show", f"{UPSTREAM}:{relative}"])
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"The opposing trial engine file differs from its pin: {name}")
        staged[f"goal2/engine/original_match/{name}"] = data
    return staged


def build(out=OUT, goal_dat_url="GOAL.DAT", downloads=ROOT / ".cache" / "web", *,
          opponent_arm=None, archaeology=None):
    """Write the folder anew; returns it."""
    if (opponent_arm is None) != (archaeology is None) or opponent_arm not in (None, "hold", "full_pitch"):
        raise ValueError("Provide both a supported opponent arm and its archaeology checkout.")
    if opponent_arm and Path(out).resolve() == OUT.resolve():
        raise ValueError("The opponent proof needs a separate --out folder.")
    overlay = opponent_engine(archaeology) if opponent_arm else {}
    out, package = Path(out), fetch(downloads)
    if out.exists():
        if not (out / "config.json").is_file():
            raise SystemExit(f"{out} is not a web app folder: remove it or name another")
        shutil.rmtree(out)
    shutil.copytree(ROOT / "goal2/webapp/static", out)
    (out / "config.json").write_text(json.dumps({"goal_dat_url": goal_dat_url}) + "\n", encoding="utf8")
    shutil.copy(ROOT / "goal2/ui/fonts" / FONT, out)
    shutil.copy(ROOT / "goal2/ui/fonts/LICENSE.TXT", out / "font-license.txt")
    (out / "pyodide").mkdir()
    with tarfile.open(package) as archive:
        for name in RUNTIME:
            (out / "pyodide" / name).write_bytes(archive.extractfile(f"package/{name}").read())
    extra = [compiled()]
    if opponent_arm:
        worker = out / "worker.js"
        script = worker.read_text(encoding="utf8")
        declaration = "const OPPONENT_ARM = null;"
        if script.count(declaration) != 1:
            raise SystemExit("Cannot find the browser proof arm declaration.")
        worker.write_text(script.replace(declaration, f"const OPPONENT_ARM = {json.dumps(opponent_arm)};"), encoding="utf8")
    else:
        kit, kit_record = rust_engine()
        shutil.copy(kit, out)
        extra.append(kit_record)
    with zipfile.ZipFile(out / "goal2.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path, name in [*((path, path.relative_to(ROOT).as_posix()) for path in modules()), *extra]:
            # A fixed date: the same source gives the same file.
            if name not in overlay:
                archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), path.read_bytes(), zipfile.ZIP_DEFLATED)
        for name, data in overlay.items():
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
    for name in ("kick", "whistle"):
        (out / f"{name}.wav").write_bytes(cue(name))
    (out / "theme.css").write_text(theme_css(), encoding="utf8")
    (out / "panels.json").write_text(json.dumps(sheets(), ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    (out / "glyphs.json").write_text(json.dumps(glyphs(), ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    return out


def server(out=OUT, port=0, goal_dat=None):
    """An HTTP server for the folder on this computer only; /GOAL.DAT is `goal_dat`'s file, or missing."""
    class Handler(SimpleHTTPRequestHandler):
        extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}

        def __init__(self, *args):
            super().__init__(*args, directory=str(out))

        def translate_path(self, path):
            return str(goal_dat) if goal_dat and path.split("?")[0] == "/GOAL.DAT" else super().translate_path(path)

        def log_message(self, *args):
            pass
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("--goal-dat-url", default="GOAL.DAT")
    make.add_argument("--downloads", default=ROOT / ".cache" / "web")
    make.add_argument("--opponent-arm", choices=("hold", "full_pitch"))
    make.add_argument("--archaeology", type=Path)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--goal-dat")
    for command in (make, serve):
        command.add_argument("--out", default=OUT)
    args = parser.parse_args(argv)
    if args.command == "build":
        if (args.opponent_arm is None) != (args.archaeology is None):
            parser.error("--opponent-arm and --archaeology must be supplied together")
        print(build(args.out, args.goal_dat_url, args.downloads,
                    opponent_arm=args.opponent_arm, archaeology=args.archaeology))
        return
    with server(args.out, args.port, args.goal_dat) as httpd:
        print(f"http://127.0.0.1:{httpd.server_port}/  (Ctrl+C ends it)", flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
