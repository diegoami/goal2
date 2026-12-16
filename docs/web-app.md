# The web app (v0.3)

[designed: owner, 2026-12-16, #1130] v0.3 is a **web application that runs in the player's browser**, with **no server for the game engine**.
Poor performance is accepted at first. **GOAL.DAT is not a requirement for the player**: the page loads it from the server at the start.

## GOAL.DAT, and rule 14
[designed: owner, 2026-12-16, confirmed in the session] **The repository and its releases stay clean**: no GOAL2 byte is committed or published
as a release asset (CLAUDE.md rule 14 is unchanged). The web build fetches GOAL.DAT from **a URL the deployment configures** (same origin, or a
CORS-enabled host). The owner puts the file on that host; no session uploads it. The file is 44,040 bytes. Open, the owner's: whether to host the file
unchanged or only what the game reads from it (a derived extract, as `ds.hex` and `code_data.hex` are, owner 2026-10-31), whether "bring your own
file" stays as a fallback, and which host serves the app.

## How the engine runs
- **A. Pyodide** (CPython compiled to WebAssembly), the Python game layer and the sealed engine unchanged, the engine in a Web Worker; the worker's
  request/reply messages map to `postMessage`. [measured: 2026-12-16, one watched match of 1079 events (reference savestate, Fixture(7, 19, 21),
  seed 257), in-process, same container] Pyodide 314.0.8 (CPython 3.14) under Node 22: **390.1 s** and a final memory **identical** to PyPy's
  (sha256 `e4f9f700b98282f5...`); PyPy 3.11 91.3 s; CPython 3.13 (worker process) 213.3 s. Not measured: a real browser, other devices, a Web Worker's
  overhead, memory, how much of a round's other matches need the engine.
- **B. Rust compiled to WebAssembly**: needs goal2rust to become a complete engine with no Python at runtime (today a hybrid, 87 of 422 routines
  native, that cannot be built for wasm). Swaps in behind the same worker protocol.
- The UI: PySide6 does not run in a browser; the screens of `goal2/ui` are redone in HTML/JS from the design mockups
  (`docs/design/ui-2026-11/mockups`); saves go to the browser (IndexedDB) with export and import; fresh careers only.

## Open questions (the owner's)
1. GOAL.DAT unchanged, an extract, or both with the bring-your-own fallback? 2. The host. 3. May a first browser release take minutes per watched
match?
