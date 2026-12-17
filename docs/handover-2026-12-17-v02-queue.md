# Handover, 2026-12-17: the v0.2 queue (#1129), where this session stopped

[derived: one Claude Code cloud session, started in the *angband-rs* environment, not goal2's; it attached goal2 and goal2-archaeology and
ran `tools/cloud_setup.sh` by hand. Continue in a session in the goal2 environment.] Branch `claude/jolly-brown-l3hf8j` (goal2), on
`374817f3` (main) + five commits, **no PR opened** (the owner has not asked for one). Archaeology #752 (T146) was already merged when the
session began (head `e3cdea44`, CI run 49943761412 green).

## Done and checked (each task has `docs/tasks/T<nn>.md` and a fail-before log under `measurements/`)

| Task | What | Checked by |
| --- | --- | --- |
| T351 | G6: `names` through the worker, `PrematchSeam.rename`, `PrematchController.rename_player`, async `HeldModel.rename_player`; the host check compares the **name arrays only** (`goal2/game/held_rename.py`); the t170z F2 case moved from the rebuild's overlay to the original's editor | `test_held_rename_t351` (10, real PyPy pipe), `test_held_prematch_t170z` (24) |
| T352 | G7 game layer: `validate_names` at the four team-menu stops, the driver's checked reply, names read from the stopped match's memory (`native_review`, `native_choice`, `native_opportunity`, `goal_scorer`: the #1133 readers) | `test_native_names_t352` (9; mutation: removing the driver's `check_rename` fails the two tamper cases) |
| T353 | G7 screens: F2's name line on pause, half-time, substitution and extra-time; a slow test plays a real round, renames at half time and finds the name in the published career | `test_native_rename_screens_t353` (5), `GOAL2_SLOW=1 test_native_rename_round_t353` (1, 106 s) |
| T354 | #570 host: `native_fixture_watch` (one mark byte), `fixture_watch_check`, engine server/process, squad job, campaign action `fixture-watch`; `native_round_fixtures.watch` is the real mark | `test_native_fixture_watch_t354` Op/Check/Worker (real PyPy child) |
| T355 | #570 policy: `WatchKeys` answers Y once to a fixture ticked when the press began, N otherwise; **opt-in** (`open` with `watch: true`) | `Policy`, and `GOAL2_SLOW=1` `Real` (5 min): a ticked fixture is played with `side is None` (1002 events) before the managed match; unticked equals the default policy |

Focused regression over the touched areas (72 modules: season, native_*, prematch, held, stopped, engine process/server): 453 tests OK, 40 skipped
by their own guards. **Not run: `tools/check_premerge.py` (the full gate), hosted CI, either slow suite.**

## Found on the way

- **A tick of the original's own.** The recorded T170aw state has a computer fixture at 0xFE (737) that this session's player never ticked. Making
  `WatchKeys` the session default stopped 39 existing tests at a match; so it is opt-in, and the tests' premise (a press plays a round with no stop)
  holds. When the flow below exists, decide what a loaded save's own tick means (the original would ask).
- **`NativeFixture.from_boundary` refuses a boundary whose pending fixture lacks the manager** ("pending native fixture does not contain this manager").
  A ticked press would be rejected by `NativeSeasonOwner._accept_boundary` today: this is the first thing the flow must change.

## Left, in order (each an issue or a task, none started)

1. **#570, the flow of a watched computer match** (the reason S11 still says `LATER_WATCH`): `NativeFixture` (a watched variant),
   `NativeSeasonOwner._accept_boundary`/`prematch` for `side is None` (the worker's `configure` builds a `PrematchSeam` with pre-match edits; a computer
   match needs `configure_route_entry(ticks=frames)` only, no decisions), `NativePitchController` (needs a pre-match view for kits and identity; a computer
   match has none), `NativeRoundResults` (`before['match']` is the managed fixture), then the host sets `watch: true`. Then **S11**: Enter on a computer row
   submits a `NativeSquadJob('fixture_watch', fixture=...)`, publishes `action='fixture-watch'` and reloads the list (the pattern is
   `NativeSquadScreen._submit/_poll_squad`); replace `LATER_WATCH` and the `NOTE`; `FixturesScreen` is shared with the legacy model, so gate on a model method.
2. **#571, cancel / rearrange your own friendly**: T146's `docs/handover/T146.md` in goal2-archaeology has the entry, the key scripts and the proofs. Copy
   `Script`, `far_menu_call`, `cursor_to`, `picker_to`, `rearrange_keys`, `install_menu_ports` from
   `experiments/E044-fixture-list-edits/fixture_list.py` (not vendored) into a host op on the pattern of `native_team_tactic.py`; wire check = one fixture
   record + the two opponents' lists; two actions (`friendly-cancel`, `friendly-rearrange`) and S11's own-friendly rows (`LATER_FRIENDLY`). A cancelled
   managed fixture makes the next press a `0791:BB2F` preparation (no Match); a rearranged one stops at `0791:F1F6` with the new sides, kind 1.
3. **#1059 replay**, optional **#1125**, the `season_worker.py` "one to four distinct player words" vs 22 places decision.
4. **Release**: `pyproject.toml` 0.1.0 -> 0.2.0, ZIP name `goal2-0.2.0-win64`, `docs/releases/v0.2.0.md`, the ZIP README, a hosted Package run on the release
   commit, both slow suites on it, the owner's playtest, the milestone review; the owner pushes the tag (the proxy refuses tags).
5. **Archaeology follow-ups (main session, not started)**: `spec/` rows for the F041 verdicts (C-FRI-02/05/06/12, C-COMP-23), annotation rows and the
   regenerated `named/` view.

## Owner decisions

- Open the PR for this branch? (No PR was opened; CI runs on a PR only, so nothing has run hosted.)
- What a loaded save's own 0xFE tick means once watching exists (above).
- Saves: what happens to v0.1 saves; whether `goal2/desktop` and `goal2/core` leave the package (#1129's two open boxes).
