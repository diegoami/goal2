# Handover, 2026-12-17 (second session): the v0.2 queue (#1129) after T356 and T357

[derived: one Claude Code cloud session in goal2's environment, continuing `docs/handover-2026-12-17-v02-queue.md`.] Branch
`claude/jolly-brown-l3hf8j`, **PR #1136 open** (not merged: the owner has not asked), head recorded on the PR. Hosted Linux, Windows,
native-scaling and GitGuardian were green at `89c81520`; the pre-merge gate passed there (392/392 modules, slow tests not run).

## Done in this session
| Task | What | Checked by |
| --- | --- | --- |
| T356 (#570) | A watched computer match end to end: worker `configure` with frames only, `NativeFixture.watched`, owner `watching` hand-off (`watch=True` reaches the worker through the `open` payload), pitch from the route boundary, `NativeMatchDay(watch_computer=True)`, S11 Enter ticks/unticks (`fixture-watch`) | `test_native_watched_flow_t356` (Pure, S11; slow: Worker, Owner, Day), the native desk's real tick in `test_ui_native_desk_t170bb` |
| T357 (#571) | Cancel / rearrange your own friendly: `native_friendly_edit` (the rig's key scripts as a host op), `friendly_edit_check` / `verify_edit` (record + two lists, nothing else), request `friendly_edit` through process, server and squad job, actions `friendly-cancel` / `friendly-rearrange`, S11 rows (the cancelled own row stays listed), `s11_opponent` picker | `test_native_friendly_edit_t357` (Op, Pipe, S11 incl. the real career in the window) |

Gate fixes in the same PR: test doubles (`watched`, `Match.side`, a real goaldat in `test_native_summary_t170cd`, a T352/T353 leftover), the picker's
`shows_title_bar`, the cancelled own row expected by `test_native_desk_fixtures_t170bv`.

## Measured facts worth keeping
- A cancel changes only the fixture's kind byte (no list). A rearrange sets kind 1, mark 0xFE, the other side := the opponent, removes the number from the old
  opponent's list and inserts it in the new one's (ascending, right-aligned in 36 words). Refusal: a country whose list's first word is a fixture marked 0xFE.
- After a rearrange the next press is a kind-1 match, managed side **1**. After a cancel the press is no match.
- A watched match: 1002 events, 4378 frames, no decision on the reference state's fixture 2; the managed match (fixture 5, 7 v 5) follows.
- A full goal2-archaeology clone is needed at `/home/user/goal2-archaeology` (or `GOAL2_ARCHAEOLOGY`) for the provenance tests; `tools/cloud_setup.sh`
  skipped it because `.cache/goal2-archaeology` already existed. Export `GOAL2_ARCHAEOLOGY` before the gate.

## Verified after the PR opened (head `89c81520` code; `f6ccea5a` adds only a comment and this file)
`GOAL2_SLOW=1`: `test_native_watched_flow_t356`, `test_native_fixture_watch_t354`, `test_native_friendly_edit_t357` and the #1059 replay modules (`test_native_own_tactics_t170ar`,
`test_prematch_own_t170v`, `test_prematch_marking_t170w`, `test_native_marking_t170as`, `test_prematch_marks_t312`): 68 tests OK in 1129 s. #1059 stays open for the owner's playtest.

## Not done
1. **Both full slow suites** (Linux and Windows) on the release commit; this session ran only the new slow cases and the #1059 replay (above). The pre-merge gate was not rerun on `f6ccea5a`.
2. **Release prep**: `pyproject.toml` 0.1.0 -> 0.2.0, ZIP name `goal2-0.2.0-win64`, `tools/portable/README.txt`, `docs/releases/v0.2.0.md`, the test fixtures that name
   `goal2-0.1.0-win64`, a hosted Package run on the release commit, the owner's playtest, the milestone review, the tag (the owner pushes it).
3. **Untested path**: the window's match day after a *cancelled* friendly (the press completes with no match; session-level only), and a manager as the *second*
   side of a rearranged record (measured only as the first).
4. **Archaeology follow-ups** (spec rows for F041 C-FRI-02/05/06/12 and C-COMP-23, annotation rows, regenerated `named/`): need push access to goal2-archaeology.
5. T347 (Unicorn out of the ZIP) is merged (#1131); #1129's checklist box may still need ticking. #1125 and #1102 untouched. 2-6 managers (#551) stay out of 0.2.

## Owner decisions open
- A loaded save's own 0xFE tick: the desk now asks the watch question as the original would. Keep, or make it opt-in?
- What the notes say about v0.1 saves; whether `goal2/desktop` and `goal2/core` leave the package.
- Merge PR #1136 (merge commit, `--merge --match-head-commit`, then `git pull --ff-only origin main`).
