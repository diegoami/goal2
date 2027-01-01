# The web app (v0.3)

[designed: owner, 2026-12-16, #1130] v0.3 is a **web application that runs in the player's browser**, with **no server for the game engine**.
Poor performance is accepted at first. **GOAL.DAT is not a requirement for the player**: the page loads it from the server at the start.

## GOAL.DAT, and rule 14
[designed: owner, 2026-12-16, confirmed in the session] **The repository and its releases stay clean**: no GOAL2 byte is committed or published
as a release asset (CLAUDE.md rule 14 is unchanged). The web build fetches GOAL.DAT from **a URL the deployment configures** (same origin, or a
CORS-enabled host). The owner puts the file on that host; no session uploads it. The file is 44,040 bytes. The choices left
open then were made on 2026-12-24, below.

## How the engine runs
- **A. Pyodide** (CPython compiled to WebAssembly), the Python game layer and the sealed engine unchanged, the engine in a Web Worker; the worker's
  request/reply messages map to `postMessage`. [measured: 2026-12-16, one watched match of 1079 events (reference savestate, Fixture(7, 19, 21),
  seed 257), in-process, same container] Pyodide 314.0.8 (CPython 3.14) under Node 22: **390.1 s** and a final memory **identical** to PyPy's
  (sha256 `e4f9f700b98282f5...`); PyPy 3.11 91.3 s; CPython 3.13 (worker process) 213.3 s. A real browser was measured on 2026-12-24, below.
- **B. Rust compiled to WebAssembly**: needs goal2rust to become a complete engine with no Python at runtime (today a hybrid, 87 of 422 routines
  native, that cannot be built for wasm). Swaps in behind the same worker protocol.
- The UI: PySide6 does not run in a browser; the screens of `goal2/ui` are redone in HTML/JS. [designed: T393, correcting this page's
  earlier word] The target is the one of [docs/design/README.md](design/README.md), the original's text grid as `goal2/ui` draws it, not the
  2026-11 mockups. Saves go to the browser (IndexedDB) with export and import; fresh careers only.

## The owner's decisions of 2026-12-24 (#1130)
[designed: owner, 2026-12-24]
1. **GOAL.DAT**: the page loads the whole, unchanged file from the host; when that fails, the player picks their own copy.
2. **Host**: Cloudflare, the app and GOAL.DAT from the owner's account. The owner uploads GOAL.DAT; it stays out of GitHub.
3. **Speed**: a watched match may be slow in the first version. The Python engine runs unchanged under Pyodide (route A).
4. **Scope**: a playable core first: new career, main menu, squad, tactics, fixtures, the match with half time and bench, results, save and
   load. History, replays, renaming a player and the other extras come in later versions.

## Measured in a browser
[measured: T392, 2026-12-24, `measurements/T392-web-probe/`] A new career from GOAL.DAT and its first two rounds, through `SeasonWorker` in a
Web Worker of headless Chromium 158, beside PyPy 3.11 on the same machine. **Every result is identical**: the new career, the events and frames
of both matches, the state after each round.

| Step | PyPy | Chromium |
| --- | --- | --- |
| Page start: runtime and files, from the same machine | - | 2.5 s |
| New career | 4.3 s | 11.1 s |
| Play, to the first match | 1.2 s | 2.9 s |
| **Own match with the pitch** (4,493 frames) | 147 s | **741 s** (12 min 21 s) |
| Rest of the round | 0.3 s | 2.0 s |
| Own match with R at the start | 3.0 s | 17.5 s |

- [measured: T394, goal2-archaeology `notes/T151/chromium-career.json`, 2026-12-25, other jobs beside it] **With the faster engine (T394) the same
  career takes, in Chromium: new career 3.3 s, own match with the pitch 135 s (2 min 15 s), own match with R 3.2 s**, every hash unchanged.
- [derived] In the table, only the watched match is slow: about 6 frames a second, under the slowest speed setting (10; normal is 60). Everything else is a short
  wait. The 390 s above were another match, without frames, under Node.
- Memory: 108 MB. Goal2's own files are 0.9 MB zipped; Pyodide is about 13 MB before the transfer's compression.
- Not measured: Firefox, Safari, a phone, a slow connection.

## The faster engine
[designed: owner, 2026-12-25; T394; goal2-archaeology T150, T151] The vendored engine reads and writes its registers and memory on shorter paths, for the
desktop too. In the browser those parts run as C: `goal2/webapp/engine` holds the module built from the vendored
`goal2/engine/original_match/port/_fast.pyx`, and `build.json` its hashes and versions. The build puts it beside its source in `goal2.zip`, and
refuses it when the source, the module or Pyodide's version has changed. To build it again: Emscripten and Pyodide's cross-build headers at the
versions in `build.json`, then goal2-archaeology's `tools/build_fast_engine.py --wasm`; the same source gives the same bytes. PyPy, the desktop's
engine, never loads it.

## The page, and how to try it
[designed: owner, 2026-12-28, T438] While the page loads, a line under the original's "loading the game" names the step (Python and the game, unpacking, starting)
and counts the seconds: a first visit downloads about 10 MB, and a still screen looked broken.

[designed: T393] `goal2/webapp`: `static/` is the page (`grid.js` the 90 x 28 grid's parts, `shell.js` the requests, the keys and the store, `app.js` the screens up to the
desk, `career.js` those of an open career, `match.js` those of a match day with `pitch.js`'s field, `team.js` the squad's and the tactics' for both, `goals.js` the replays and the saved goals, `sound.js` the match's sounds, `parts.js` what they share, `worker.js` the Web
Worker that holds Python) and `host.py`, with `match.py` for the match day, answers the page's requests in the worker, from the readers the desktop's screens use. No career rule is
in the page. The colours, the line-art letters and the sheets of the original's screens (T410) are written from `goal2/ui` by the build, so they have one source.

```bash
python3 tools/build_web.py build
```

```bash
python3 tools/build_web.py serve --goal-dat /path/to/GOAL.DAT
```

The first writes `dist/web`, about 14 MB, the folder to upload; `--goal-dat-url` names where the page finds GOAL.DAT (default: beside the page). The
second serves it at `http://127.0.0.1:8000/`. The page checks GOAL.DAT by its SHA-256; when the URL fails, the player picks their own copy, which stays in
that browser. So far: S01's import, S02, S03 (one manager), S04, S05, S06, and from the desk the squad with a player's tactics (S08, S09), the team's
tactics (S10), the fixture list (S11), saving (S21) and *play next game* (below); *team info*, *tournament* and *history* say that they are still to come.

## The way to the desktop app
[designed: owner, 2026-12-26; T411] The title page, the import page and the desk link to the repository's newest release. The link opens in a page of its own; the
page asks GitHub nothing by itself.

## The match engine in Rust
[designed: owner, 2026-12-28; T430] The season's matches run in Rust, the engine of diegoami/goal2rust compiled to WebAssembly
(`goal2/webapp/engine/goal2_kit.wasm`, 6 MB, 1.3 MB compressed). The season code, the screens and every result are unchanged: the season builds
its match as before, `goal2/game/rust_match.py` plays it in Rust, and the memory, the registers and the result go back into the Python match
before the season resumes. [confirmed: goal2rust T83] Through `SeasonWorker` over both of its saved seasons, every reply, sample, preview and
season state equals the Python engine's. One field differs on purpose: a result's record of the engine's parts (`ports`) names `goal2rust`.

It plays only while every file of `goal2/engine/original_match` is one of those listed in `goal2/webapp/engine/rust.json`; after a re-vendor,
or when the module does not load, matches run in Python as before. To turn it on again, goal2rust proves the new files and its
`tools/build_goal2_kit.py` writes the module and the record into a goal2 checkout (the same source and toolchain give the same bytes).

[measured: T430, `measurements/T430/`] One round of a new career in headless Chromium, the own match from kick-off to its end with every sample:
**20.6 s in Rust, 138.3 s in Python**, every reply equal. A watched match is no longer held back by the engine: the page's speed setting is what
paces it.

## The match day
[designed: T396] *Play next game* plays the round with the desktop's own parts: `NativeSeasonOwner`, `PrematchController`, `NativeMatchDriver` and
`SeasonPublication` run unchanged in the worker, and `match.py`'s `LocalEngine` answers them in the place of the desktop's PyPy process. [measured:
`goal2/tests/test_webapp_t396.py`] Two rounds give the same answers, samples and careers as over that process, and a round gives the career that the
desktop's window leaves.
- **The original's screens** [designed: owner, 2026-12-28, #1260; CLAUDE.md rule 14]: the build may carry `panels.json`, unpacked from the vendored `ds.hex`.
- **The way**: the round's results so far (S14), the match menu (S15), the captain (S16), the pitch (S17), the board and the menu at half time (S20, S15),
  the board at the end, the round's results and the news, the desk. A round is published at its end; a page closed before that loses the round.
- **The pitch**: the page asks for four samples at a time, keeps 0.4 s of them in stock and draws the marks between two samples, so the picture moves
  60 times a second. [measured: 2026-12-28, headless Chromium in a cloud container] With the Rust engine it draws 60.0 samples a second at the *normal* speed,
  which is all it asks for. The Python engine gave 29 on 2026-12-25; where it plays, a speed above the engine's own changes nothing.
- **Keys**: ←→ speed, ↑↓ display, R the quick result, Space the commentary, Enter a request for a substitution, Esc the bench. A set-piece taker, the
  order of a shoot-out and a substitution offer are asked as on the desktop.
- **The team** [designed: T397]: at the menu before the match the squad (S08, S09) and the team's tactics (S10) are the desk's screens over the match that waits, so swaps, the
  pool, positions, a player's tactics and the man he marks can still change; the assistant and the empty extra places are the desk's. [confirmed: goal2-archaeology #754, #763;
  opengoal2 98663526, 0791:E44F] At half time and at an offered stop the bench has substitutions, positions, a player's tactics and marks; at a pause all of these but the
  substitutions, and the request for one; the team's tactics are in the menu at every stop. Each change goes to the engine at once, and its refusal is said. The career has them when the round is published.
- **Goals** [designed: T398; confirmed: T156-R1 steps 175-178, 0791:0C65]: after a goal the match waits for *action replay?* and, after Y, *save this goal?*. The replay is the
  last 600 samples shown at most, drawn again by the page; the engine plays nothing twice. **Ins** at a match menu turns the questions off and on. A saved goal is the desktop's
  `.g2goal` file, written and checked by `goal2/ui/replays.py` and kept in IndexedDB; **F3** on the desk lists, plays, exports and removes them.
- **Sound** [designed: #431, T398]: goal2's own kick and whistle, written by the build from `goal2/ui/match_sound.py`; **F9** mutes them. The kick's rule is the desktop's too
  since T434 (#1215). No title tune: the desktop reads it from the player's GOAL.EXE, which the web app does not have. Ins and F9 are kept in localStorage.
- **Not yet**: a new name for a player, the saved boards, the other side's players and tactics.

## Putting it on Cloudflare
[designed: owner, 2026-12-24 and 2026-12-25; T399] The app is the Worker `goal2` on the owner's Cloudflare account since 2026-12-25: its files are the Worker's
static files, and `tools/cloudflare/site.js` answers for `/GOAL.DAT` from a private storage (R2) bucket, also `goal2`. The address is not written here: it carries the
name of the account. An update builds the app from the checkout and puts it live in one command:

```bash
CLOUDFLARE_API_TOKEN=your-token python3 tools/deploy_web.py
```

- **The token** is made once in the Cloudflare dashboard (My Profile, API Tokens, Create Custom Token) with *Account: Workers Scripts: Edit* and *Account: Workers R2
  Storage: Edit*. It stays out of the repository, and the command never shows it. `CLOUDFLARE_ACCOUNT_ID` is needed only for a token that reaches several accounts.
- **GOAL.DAT** goes into the bucket once, by the owner, in the dashboard (R2, `goal2`, Upload), under exactly that name. No command and no session sends it, and an update
  leaves it alone. Without it the page asks each player for their own copy.
- The command sends only the files that changed, and refuses a folder that holds an original file or anything the app does not have (rule 14).
- The first deployment made the same calls through a session's Cloudflare connector. [measured: 2026-12-25] All 26 files at the address equal the build, and a round played there
  in Chromium.

## Saved games in the browser
[designed: T395] A save is the desktop's own `.native.g2game` file (docs/ui.md, "Saved games"), written and checked by the same code, `goal2/ui/saves.py`. The
page keeps it in the browser's IndexedDB under its name. The start page continues the newest one; Y lists them, with **E** export (the file, for a
backup or the desktop), **I** import (an export, or a native career's file from the desktop) and **Del** remove. A browser that keeps nothing
says so, and the career stays unsaved. Leaving with changes that are not saved asks first; so does closing the page.

## Order of work
[designed: main session, 2026-12-24] One task each, numbered when it starts:
1. **The shell** (T393): a build script that makes the folder to upload, the worker with `SeasonWorker`'s messages over `postMessage`, the start page,
   GOAL.DAT from the configured URL or the player's file (checked by its hash), a new career up to the main menu. Tested with Playwright.
2. **The career screens** (T395): main menu, squad, tactics, fixtures; saves in the browser (IndexedDB) with export and import.
3. **The match** (T396): pitch, commentary, half time, bench with substitutions, quick result, round results.
4. **The team during the match** (T397): tactics, positions and marks at the stops, and the squad at the menu before the match.
5. **Goals and sound** (T398): replays, saved goals, the kick and the whistle.
6. **Release** (T399): on Cloudflare since 2026-12-25; the owner's GOAL.DAT and playtest are left.

## Local opponent proof

[designed: Goal2 Lab #2] Build separate loopback-only browser arms with
`tools/build_web.py build --opponent-arm hold --archaeology /path/to/goal2-archaeology`
and `--opponent-arm full_pitch`. Give each arm a different `--out` folder and
serve each folder with `tools/build_web.py serve` on its own loopback port.
The build stages the checked #765 engine files for Python in Pyodide and
omits the Rust kit. The normal build uses its existing backend selection.

In the recorded Holland–Eire fixture, the proof's worker reports the
opposing slot and held identity. The build authorizes one hold or one
Eire defence change. The browser displays the engine's readback at setup,
after kickoff, and at a later stop. The human uses the ordinary tactics,
captain and pause screens. [Browser fixture and acceptance](https://github.com/diegoami/Goal2-lab/issues/2) · [Native engine proof](https://github.com/diegoami/goal2-archaeology/issues/765) · [T156-R1 steps 41–48](original-game/playthrough.md#round-one-the-results-so-far-and-the-match-menu)

## Side-specific watched match contract

[designed: Goal2 Lab #3] The worker's `match_view`, `match_command` and
`match_receipt` requests use the human's fixture slot. Views are available
at verified stops. The command carries the view identity, an action ID and
a desired value. The worker checks the native stop again before dispatch.
The ordinary match screens continue to use their existing controls.

The local #2 build also offers `opponent_policy_view` and
`opponent_policy_command` for its one armed Eire choice. Both return the
policy projection without the diagnostic readback. The pinned local debug
worker uses the same contract with `--match-contract`. Its evaluator drives
engine events and hands each policy only the view for its current slot.
[Schema, visible fields and native stop matrix](https://github.com/diegoami/Goal2-lab/issues/3)
