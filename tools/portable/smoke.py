"""[designed: owner, 2026-11-02, T147] The packaged smoke, on Windows, of a build unpacked from its ZIP (docs/packaging.md).

    python smoke.py --zip ZIP --at DIR --cache DIR --source DIR --reference-python PY --reference-engine PYPY --out FILE

The ZIP is unpacked into --at (the workflow names a folder with spaces and a non-ASCII letter) and its one top folder
is the build's root. Every child of the packaged runtime runs with a bare environment: PATH holds only System32 and
its Wbem (no Python, no Git; checked), no PYTHONPATH, and its working directory is outside the source tree. The checks:
1. `goal2.cmd --help` (through cmd.exe) exits 0.
2. The bundled `pypy\\pypy.exe` answers as PyPy 3.11; with the launcher's environment, started (as a worker is) in the
   CPython's site-packages, it imports goal2 from its own site-packages and cannot import PySide6.
3. One watched match (smoke_match.py) played by the bundled CPython with the launcher's environment, its worker under
   the bundled PyPy, equals the same match played from the source tree (--source on PYTHONPATH, --reference-python with
   --reference-engine as its worker); it uses the original files in --cache, outside the build.
4. [designed: T169, 2026-12-13] The player's path, the new window (smoke_window.py), offscreen under the bundled CPython
   with the launcher's environment, on a fresh per-user folder: S01 first, a stand-in data folder (GOAL.DAT alone,
   copied from --cache into the work folder, outside the build) imported through S01, then S02 Start; then a native
   new career (Holland, 1992) plays its first round, the match watched to full time through the pitch's stops, its
   worker the bundled PyPy, and the round is published back on the desk.
Only when the build is a development one (it has goal2-desktop.cmd, the superseded desktop's launcher, T225):
5. `goal2-desktop.cmd --help` (through cmd.exe) exits 0.
6. The superseded desktop's player path (smoke_core.py, [designed: owner, 2026-11-13, #705; T225]), offscreen under the
   bundled CPython with the launcher's environment: the first start's import answered with GOAL.EXE and GOAL.DAT copied
   from --cache, a new career booted from GOAL.EXE, and one watched match in the pitch window (the bundled pygame-ce,
   SDL's dummy driver) to full time and back to the manager menu.
Also, from the bundled CPython's pythonw.exe (as the window starts its workers): [designed: T340, #1104] the worker's own
interpreter `pypy\\pypyw.exe` answers through stdin, stdout and stderr pipes, as every worker is started (`pypyw_pipes`,
checked), and `pypy.exe` is asked the same for comparison; and the bundled CPython imports `PySide6.QtMultimedia`, which
the title tune plays through and only the Addons wheel ships (`qt_multimedia`, checked). Recorded, not checked: whether a
worker started from pythonw.exe gets a console window, under pypy.exe and under pypyw.exe (the reason the workers run
under pypyw.exe). The result (every check and timing) goes to --out; the exit status is 1 when a check fails.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import goal2_launch  # noqa: E402

PROBE = "import platform,sys;print(platform.python_implementation(),*sys.version_info[:2])"
KEPT = ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
        "HOMEDRIVE", "HOMEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS", "SYSTEMDRIVE",
        "PROGRAMDATA", "PUBLIC", "USERNAME", "COMPUTERNAME")
CONSOLE_PROBE = r"""
import json, subprocess, sys, pathlib
out = pathlib.Path(sys.argv[1])
child = "import ctypes,sys;open(sys.argv[1],'w').write(str(ctypes.windll.kernel32.GetConsoleWindow()))"
# [designed: T340] the worker protocol's shape: binary pipes on all three streams (goal2/game/engine_process.py), a line
# in on stdin, an answer out on stdout and a note on stderr
echo = "import sys;line=sys.stdin.buffer.readline();sys.stdout.buffer.write(b'got '+line);sys.stdout.buffer.flush();sys.stderr.write('note');sys.stderr.flush()"
for exe in sys.argv[2:]:
    name = pathlib.Path(exe).name
    with open(out / (name + '.err'), 'wb') as err:
        subprocess.run([exe, '-c', child, str(out / (name + '.hwnd'))], stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=err, timeout=120)
    try:
        r = subprocess.run([exe, '-c', echo], input=b'ping\n', capture_output=True, timeout=120)
        seen = {'exit': r.returncode, 'stdout': r.stdout.decode('utf-8', 'replace'), 'stderr': r.stderr.decode('utf-8', 'replace')[-500:]}
    except Exception as exc:
        seen = {'error': repr(exc)}
    (out / (name + '.pipes')).write_text(json.dumps(seen))
"""


def bare_environment() -> dict:
    system = os.environ.get("SYSTEMROOT", r"C:\Windows")
    env = {k: os.environ[k] for k in os.environ if k.upper() in KEPT}
    # Not the Windows folder itself: the Python launcher (py.exe) installs there (run 41363382627 found it).
    env["PATH"] = os.pathsep.join([str(Path(system) / "System32"), str(Path(system) / "System32" / "Wbem")])
    env["PYTHONUTF8"] = "1"
    return env


def run(argv, **kw):
    started = time.monotonic()
    r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    return r, round(time.monotonic() - started, 1)


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    for name in ("--zip", "--at", "--cache", "--source", "--reference-python", "--reference-engine", "--out"):
        p.add_argument(name, type=Path, required=True)
    p.add_argument("--rust-harness", type=Path, help="directory with the pinned goal2rust career parity harness")
    args = p.parse_args(argv)
    at = args.at.resolve()
    with zipfile.ZipFile(args.zip) as zf:
        tops = {n.split("/", 1)[0] for n in zf.namelist()}
        if len(tops) != 1:
            raise SystemExit(f"{args.zip}: expected one top folder, found {sorted(tops)}")
        zf.extractall(at)
    root = at / tops.pop()
    env = bare_environment()
    launched = goal2_launch.environment(root, env)
    work = Path(tempfile.mkdtemp(prefix="work ", dir=at))
    result = {"root": str(root), "work": str(work), "checks": {}}
    checks = result["checks"]
    found = {tool: shutil.which(tool, path=env["PATH"]) for tool in ("python", "python3", "py", "pyw", "pypy", "git")}
    result["path"] = env["PATH"]
    checks["no_python_or_git_on_path"] = {"pass": not any(found.values()), "found": found}

    # 1. the launcher's --help, through cmd.exe as a player's double-click or console would start it
    comspec = env.get("COMSPEC", r"C:\Windows\System32\cmd.exe")
    r, s = run(f'"{comspec}" /d /s /c ""{root / "goal2.cmd"}" --help"', cwd=work, env=env)
    checks["launcher_help"] = {"pass": r.returncode == 0, "exit": r.returncode, "s": s,
                               "help_text_seen": "new window" in r.stdout, "stderr": r.stderr[-2000:]}

    # 2. the bundled PyPy
    pypy = root / "pypy" / "pypy.exe"
    r, _ = run([str(pypy), "-c", PROBE], cwd=work, env=env)
    site = root / "python" / "Lib" / "site-packages"
    g, _ = run([str(pypy), "-c", "import goal2;print(goal2.__file__)"], cwd=site, env=launched)
    q, _ = run([str(pypy), "-c", "import PySide6"], cwd=site, env=launched)
    goal2_at = Path(g.stdout.strip()).resolve() if g.returncode == 0 else None
    checks["pypy"] = {"pass": r.stdout.strip() == "PyPy 3 11" and goal2_at is not None
                      and root / "pypy" / "Lib" / "site-packages" in goal2_at.parents and q.returncode != 0,
                      "answers": r.stdout.strip(), "goal2": str(goal2_at), "pyside6_import_exit": q.returncode,
                      "stderr": (r.stderr + g.stderr)[-2000:]}

    if args.rust_harness is not None:
        library = root / "rust" / "goal2_kit.dll"
        script = work / "smoke_rust_round.py"
        shutil.copy2(HERE / script.name, script)
        career = args.cache.resolve() / "e0afff6751747233-e006-1000-r0001.sav"
        receipt = work / "rust-round.json"
        compare, seconds = run([str(pypy), str(script), "--library", str(library),
                                "--harness", str(args.rust_harness.resolve()), "--save", str(career),
                                "--out", str(receipt)], cwd=work, env=dict(launched, PYTHONHASHSEED="0"), timeout=1800)
        passed = compare.returncode == 0 and receipt.is_file()
        checks["rust_career_round"] = {"pass": passed, "s": seconds, "stderr": compare.stderr[-3000:],
                                       "comparison": json.loads(receipt.read_text()) if passed else None}

    # 2b. [designed: T340, #1104] the title tune's audio output imports from the package: PySide6.QtMultimedia is only in the
    # Addons wheel, which the trim keeps for it; a trim that lost it would silence the tune and no other check would see
    m, _ = run([str(root / "python" / "python.exe"), "-c",
                "from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices;print('QtMultimedia ok')"],
               cwd=work, env=dict(launched, QT_QPA_PLATFORM="offscreen"))
    checks["qt_multimedia"] = {"pass": m.returncode == 0 and "QtMultimedia ok" in m.stdout, "exit": m.returncode,
                               "stderr": m.stderr[-2000:]}

    # 3. one watched match, packaged and from the source tree
    match = work / "smoke_match.py"          # a copy: nothing of the source tree beside the packaged run's script
    shutil.copy2(HERE / "smoke_match.py", match)
    packaged, reference = work / "packaged.json", work / "reference.json"
    r, s = run([str(root / "python" / "python.exe"), str(match), "--cache", str(args.cache.resolve()),
                "--out", str(packaged), "--expect-root", str(root)], cwd=work, env=launched)
    ref_env = dict(os.environ, PYTHONPATH=str(args.source.resolve()), GOAL2_ENGINE_PYTHON=str(args.reference_engine))
    f, fs = run([str(args.reference_python), str(match), "--cache", str(args.cache.resolve()), "--out", str(reference)],
                cwd=args.source, env=ref_env)
    a = json.loads(packaged.read_text()) if r.returncode == 0 and packaged.is_file() else None
    b = json.loads(reference.read_text()) if f.returncode == 0 and reference.is_file() else None
    keys = ("outcome_sha256", "events_sha256", "result_sha256", "score", "seeds", "engine_year", "events")
    checks["match"] = {"pass": bool(a and b) and all(a[k] == b[k] for k in keys), "packaged": a, "reference": b,
                       "packaged_s": s, "reference_s": fs,
                       "stderr": (r.stderr[-2000:] if a is None else "") + (f.stderr[-2000:] if b is None else "")}

    # 4. the player's path (T169): the new window, S01's import of GOAL.DAT, a native new career, its first round
    window = work / "smoke_window.py"        # a copy, as smoke_match.py's
    shutil.copy2(HERE / "smoke_window.py", window)
    windows = {"new_window": dict(launched, QT_QPA_PLATFORM="offscreen")}
    if args.rust_harness is not None:
        checks["default_rust"] = {"pass": launched.get("GOAL2_RUST_LIBRARY") == str(library)}
        windows["new_window_rust"] = windows["new_window"]
        windows["new_window"] = dict(windows["new_window"], GOAL2_RUST_LIBRARY="")
    for name, window_env in windows.items():
        shown = work / f"{name}.json"
        try:
            r, s = run([str(root / "python" / "python.exe"), str(window), "--cache", str(args.cache.resolve()),
                        "--at", str(work / name), "--out", str(shown), "--expect-root", str(root)],
                       cwd=work, env=window_env, timeout=2400)
            exit_, stderr = r.returncode, r.stderr[-3000:]
        except subprocess.TimeoutExpired as exc:
            exit_, s, stderr = "timeout", exc.timeout, str(exc.stderr or "")[-3000:]
        w = json.loads(shown.read_text()) if shown.is_file() else None
        checks[name] = {"pass": exit_ == 0 and bool(w and w.get("pass")), "exit": exit_, "s": s,
                        "seen": w, "stderr": stderr}

    result["development"] = (root / "goal2-desktop.cmd").is_file()
    if result["development"]:
        # 5. the superseded desktop's launcher, with goal2.cmd's environment
        r, s = run(f'"{comspec}" /d /s /c ""{root / "goal2-desktop.cmd"}" --help"', cwd=work, env=env)
        checks["desktop_help"] = {"pass": r.returncode == 0, "exit": r.returncode, "s": s,
                                  "help_text_seen": "goal2 desktop" in r.stdout, "stderr": r.stderr[-2000:]}

        # 6. the superseded desktop's player path (T225): import from GOAL.EXE and GOAL.DAT, a new career, a match
        core = work / "smoke_core.py"        # a copy, as smoke_match.py's
        shutil.copy2(HERE / "smoke_core.py", core)
        played = work / "core.json"
        try:
            r, s = run([str(root / "python" / "python.exe"), str(core), "--cache", str(args.cache.resolve()),
                        "--at", str(work / "core"), "--out", str(played), "--expect-root", str(root)],
                       cwd=work, env=dict(launched, QT_QPA_PLATFORM="offscreen", SDL_VIDEODRIVER="dummy",
                                          SDL_AUDIODRIVER="dummy"), timeout=3000)
            exit_, stderr = r.returncode, r.stderr[-3000:]
        except subprocess.TimeoutExpired as exc:
            exit_, s, stderr = "timeout", exc.timeout, str(exc.stderr or "")[-3000:]
        c = json.loads(played.read_text()) if played.is_file() else None
        checks["core_route"] = {"pass": exit_ == 0 and bool(c and c.get("pass")), "exit": exit_, "s": s,
                                "seen": c, "stderr": stderr}

    # recorded only: does a worker started from pythonw.exe get a console window?
    probe = work / "console"
    probe.mkdir()
    script = work / "console_probe.py"
    script.write_text(CONSOLE_PROBE)
    run([str(root / "python" / "pythonw.exe"), str(script), str(probe), str(pypy), str(root / "pypy" / "pypyw.exe")],
        cwd=work, env=launched, timeout=300)
    console = {}
    for exe in ("pypy.exe", "pypyw.exe"):
        hwnd = probe / (exe + ".hwnd")
        console[exe] = (int(hwnd.read_text()) != 0) if hwnd.is_file() else f"no answer: {(probe / (exe + '.err')).read_text(errors='replace')[-500:] if (probe / (exe + '.err')).is_file() else ''}"
    result["worker_console_window"] = console
    # [designed: T340] the worker's interpreter, started from pythonw.exe with pipes on all three streams, answers
    pipes = {}
    for exe in ("pypy.exe", "pypyw.exe"):
        f = probe / (exe + ".pipes")
        pipes[exe] = json.loads(f.read_text()) if f.is_file() else "no answer"
    result["worker_pipes_from_pythonw"] = pipes
    checks["pypyw_pipes"] = {"pass": isinstance(pipes["pypyw.exe"], dict) and pipes["pypyw.exe"].get("exit") == 0
                             and pipes["pypyw.exe"].get("stdout") == "got ping\n", "seen": pipes}

    result["pass"] = all(c["pass"] for c in checks.values())
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    for name, c in checks.items():
        print(f"{'PASS' if c['pass'] else 'FAIL'} {name}: {json.dumps({k: v for k, v in c.items() if k != 'pass'})[:1500]}")
    print(f"worker console window from pythonw.exe: {console}")
    print(f"worker pipes from pythonw.exe: {pipes}")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
