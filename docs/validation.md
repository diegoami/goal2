# Validation at PRs and milestones

[designed: owner, 2026-11-07] Full suites protect an integrated milestone. PRs use focused tests
and fast regression checks. This supersedes older automatic per-PR slow/full requirements.

## PR

Run the task's named tests at the exact source, with `GOAL2_SLOW=1` for the relevant actual match
or original-reference cases. Preserve all cases and assertions in those selected tests. Then:

```bash
python3 tools/check_premerge.py --expected-head <full-sha>
```

The default checks every module's fast tests and the cheap layout/reserve slow checks. Hosted
Linux/Windows workflows use the equivalent `--batch-fast`, including native scaling. Slow suites
are not started automatically by PRs, main pushes or a seven-day timer. An investigation may
explicitly select the existing reachable slow scope with `--affected`.

## Integrated milestone

With prepared originals/dependencies and `GOAL2_CASES` unset, dispatch `linux-slow.yml` and
`windows-slow.yml` on the integrated candidate. Each runs:

```bash
python3 tools/check_premerge.py --expected-head <candidate-sha> --slow
```

That is one complete run per platform, with every slow test and case. Retain portable build/smoke
and native acceptance, original comparisons, exact source pins and all outcome/RNG/publication oracles.
After fixes rerun affected checks; repeat the full suites when changed behavior, dependencies,
fixtures or a broad regression invalidates the earlier coverage. Record the reason for another full run.

## Evidence reuse

A new SHA alone does not invalidate tests. Record the tested SHA, candidate SHA, platform/runtime,
commands/scope, fixture and dependency identity, and the exercised code/test identity (Git objects,
hashes or a reviewed diff). Metadata/ancestry-only merges reuse those results after the new head's
clean-checkout, asset and link/JSON checks. CI-plumbing changes run the tooling regressions without
invalidating unrelated game fidelity results. If the identity or scope is uncertain, rerun the affected
checks. Never reuse a pass for changed exercised inputs or relabel failures/skips. A known failure
still requires the owner's explicit scoped exception.

Existing active task contracts now follow this policy; behavioral Done-when assertions, reference
inputs, seeds, limits and cases remain unchanged. Already-running suites may finish and their
results remain useful; the policy prevents scheduling redundant future rounds.

## Original player journeys

[designed: owner,2026-11-07,#611] Passing a scoped task or a packet mock is not evidence that the original player journey is complete. Before a build handoff, compare required actions with the original manual/captures/source and walk them in an isolated real game; record explicit approved differences and concrete gaps. Do not use a pending implementation as installed-build evidence.

Stopped-match controls require the actual client validation, engine worker, returned decision and final result/publication path. A mock can isolate UI behavior, but cannot prove those contracts. Clearing a pending flag can mean submission failed: require a sent command and actual accepted values before claiming confirmation. Retain before/after failures and full memory/event/RNG/publication oracles. This adds no per-PR full-suite rerun; the scheduling policy above remains unchanged.

## Re-vendoring the kit, and hosted checks that tell you nothing

[derived: T170ch/T170ci/T170cj, 2026-12-02] **A re-vendor touches the pins as well as the files.** Copy only the changed kit files at
the upstream commit (`git -C <delivery clone> show <sha>:runtime/original_match/<file>`), never the whole kit: `match.py` and the
README are held at older commits by `source_overrides` in `tools/watched-kit-hashes.json` (T234's facade, the link-complete README),
and dropping an override adopts bytes nobody reviewed. Then update, in one commit: `watched_evidence.SOURCE`, the manifest's
`source` and digests (a new file adds a row), the `PROVENANCE.md` rows, `measurements/646-team-layout/expected-reviewed-runtime-698-v2.json`
(`reviewed_source` and digests), the inventory counts (`verify_vendor()` is asserted in `test_season_vendor_t170a`,
`test_watched_runtime`, `test_watched_competitive_runtime`) and the source pins (`test_watched_competitive_runtime`,
`test_extended_bench_kit_t234`). The gate finds them one at a time; grep `a492059d`-style pins and `verify_vendor` first. Run
`check_provenance.py` and `watched_evidence.verify_vendor()` with `GOAL2_ARCHAEOLOGY` at the **delivery clone**
(`/home/diego/projects/goal2-archaeology-engine`): the analysis clone lacks the pinned commits.

**Adding a port module upstream changes an accepted hash.** The match `result` records the registered ports' names and per-address
call counts, and `test_route_entry_config.accepted_default_fields` hashes it against the accepted c6a profile: a new module has to be
stripped there (its name, and its addresses once asserted zero-call), as DDCB and E2E6 were. It is a slow test that CI's fast groups
do not always reach, so run it when a port module is added.

**An upstream CI group can fail with no message.** The `general` group's step output is not in the downloadable job log, even for a
green run, and `gh run view --log` shows only the setup. Reproduce it in the delivery clone and read the failing test there: `tools/heavy.sh
<name> -- env GOAL2_PORT_PYTHON=<pypy3.11> python3 -B tools/ci_gate.py run-tests --modules=test_e036_compare --group=general`
(about 80 minutes, 2400 tests, verbose). Wait on its PID, not on a match of its output (an early sub-test prints `OK`).

**A hosted PR run can be skipped after `gh pr ready`.** The Linux and Windows `changes` jobs skip when the event's payload still says
draft; closing and reopening did not start new runs. `gh workflow run ci.yml --ref <branch>` and `windows.yml` run the same jobs on
the head (the workflows say a dispatch runs regardless); note the run ids on the PR. A run that fails on a timing assertion of a known
flaky module (`test_core_delay_t223`, #1038) is re-run with `gh run rerun <id> --failed`, and the assertion is added to the issue.

