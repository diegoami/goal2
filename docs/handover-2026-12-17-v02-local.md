# Handover for a local session: finishing v0.2.0 (#1129)

[derived: the cloud session that built T351-T357; read `docs/handover-2026-12-17-v02-queue-2.md` for what it did and measured.] `main` holds PR #1136
(merge `69dddde0`: F2 at the in-match benches, #570 watch another match, #571 cancel/rearrange your friendly). The release prep is one commit on the
session branch `claude/jolly-brown-l3hf8j` (`dfb503d8`: version 0.2.0, the ZIP README, draft `docs/releases/v0.2.0.md`), **no PR open**.

## Start here (local rules differ from the cloud's)
1. Read AGENTS.md, CLAUDE.md, docs/plan.md, docs/process.md and the newest comments on #1129 and #471. Recheck live heads, labels and checks.
2. Work on a local task branch `task/T<nn>-<slug>` from `main` (a worktree is allowed locally; it needs its own `.cache` and `.venv`). Bring the release-prep commit
   over by `git fetch origin claude/jolly-brown-l3hf8j` and cherry-pick `dfb503d8` (the branch is main + that commit, so a fast-forward also works).
3. `source .cache/cloud.env`, `export GOAL2_ARCHAEOLOGY=<a FULL clone of goal2-archaeology>` (a shallow clone fails the provenance tests with `git show ... 128`).
4. Merge locally with `gh pr merge <pr> --squash --match-head-commit <sha>`, not the cloud's `--merge`.

## What is left, in order
1. **Open a PR for the release-prep commit** and read it once more: the notes claim a 20 or 22-place squad choice and the legacy-window wording unchecked.
2. **Owner decisions the notes wait on** (marked `proposed` in `docs/releases/v0.2.0.md`): the fate of v0.1 saves (proposed: not opened, files left in place), whether
   `goal2/desktop` and `goal2/core` leave the package (proposed: development builds only, as T347 did), and what a loaded original save's own 0xFE tick means
   (now: the desk asks the watch question, so that match is shown; the alternative is `NativeMatchDay(watch_computer=False)` in `goal2/ui/native_desk.py`).
3. **Hosted Package run on the release commit** (release kind), smoke green, ZIP checked (`check-zip`). Only a hosted Windows run proves the ZIP.
4. **Both full slow suites**, Linux and Windows, on that commit: `python3 tools/check_premerge.py --slow --expected-head <sha> --jobs 2` locally as a tracked job
   (`tools/jobs.py start`), the hosted ones from the workflow. A cancelled or timed-out run is not a pass.
5. **The owner's playtest** of the ZIP, then the milestone review prompt (`docs/milestone-review.md`); #1059 closes by that playtest.
6. **Tag and GitHub release**: the owner pushes the tag.

## Not proved, worth a look while playing
- Play next game after you **cancel** your friendly: the press completes the round with no match (proved at the session, not through the window's match day).
- A rearranged friendly where the manager is the record's **second** side (measured only as the first); a refused country (its oldest list entry marked 0xFE).
- A ticked match on a state whose pitch has no pre-match: watch it to the end and resume; the managed pre-match must follow.
- Slow cases to rerun anywhere with PyPy: `GOAL2_SLOW=1 python -m unittest goal2.tests.test_native_watched_flow_t356 goal2.tests.test_native_fixture_watch_t354
  goal2.tests.test_native_friendly_edit_t357` (passed in 1129 s together with the #1059 replay modules, 68 tests, on the cloud).

## Elsewhere
- Archaeology follow-ups (spec rows for F041 C-FRI-02/05/06/12 and C-COMP-23, annotation rows, regenerated `named/`) are the main session's, in goal2-archaeology.
- #1125, #1102 and 2 to 6 managers (#551, out of 0.2) are untouched. Never read `.claude/settings.local.json*`, `1` or `error1.txt`.
