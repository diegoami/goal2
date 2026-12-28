# goal2

The faithful rebuild of *goal (version 2)* (New Era Software, 1993) and the bot that plays a
country competently for idle play (the owner, 2026-10-11), built from the evidence of the public
`goal2-archaeology` repository (findings `F0nn`, task records, releases). Python. The plan is
[`docs/plan.md`](docs/plan.md); how work runs is [`docs/process.md`](docs/process.md). Tasks are
`docs/tasks/T<nn>.md`, indexed in `docs/tasks/README.md`.

**Today, in short** [derived: docs/plan.md, 2026-11-27]: v0.1 shipped on the core route (2026-11-13). The work now
is m3: the Python route on the sealed engine under PyPy, without Unicorn, and the redesigned window
`goal2/ui` (#862). [AGENTS.md](AGENTS.md) says where each track stands and how to find the next step.
[docs/plan.md](docs/plan.md) holds the current decisions. The dated owner paragraphs below are the
decision log; where an older one conflicts with a newer one or with the plan, the newer one wins.

[designed: owner, 2026-10-20] The project runs from any checkout, a cloud session included. The
earlier review harness (OpenCode protocol, guards, jail, model switching, worktrees, per-PR review
gates) was removed; it is kept on the branch `local`. A fresh checkout is prepared with `tools/cloud_setup.sh`
([docs/cloud.md](docs/cloud.md)). The first release is lane 3 of the approved queue, the bounded
first supported session (`docs/redesign-253/vision-reconciliation.md`; O03/O04 resolved 2026-10-20). (History: the first
release became v0.1, 2026-11-13, below.)
[designed: owner, 2026-10-22] It runs the original's whole game under Unicorn as goal2's core (stage 3,
#308); the long-term goal stays an independent executable, fed by goal2-archaeology (label `long-term`). (Superseded
by 2026-10-27 and plan.md: the Unicorn core is now only the test oracle, and leaves the build at m3.)

[designed: owner, 2026-10-27] **Standalone engine replacement is now top priority**,
superseding the earlier long-term/planning-only deferral. Stop optimizing the Unicorn
match path. Implement upstream T78–T80 and the required new-session tournament-result
contract, then adopt the accepted engine in goal2. Fresh careers suffice; old-career
migration is not required. The replacement must still pass fidelity, lifecycle and
milestone review/playtest before publication. The remaining requested UI and portable
Windows batch stays required. Build-only Nuitka4.1.1 and declared build dependencies
are approved in an isolated environment/CI (goal2#432comment6440424797).
[designed: owner, 2026-10-29] The accepted plain port runs under **PyPy 3.11** as goal2's engine runtime:
a PyPy match-engine process beside the CPython/PySide6 UI, a PyPy runtime shipped in the portable
build. Same code, same results (E034-03's drive and F40 identical, T79's 700 matches identical on
PyPy: goal2-archaeology #620, #290), about 4 times CPython's speed. A Rust engine is developed in
parallel in diegoami/goal2rust; this repository stays on the Python port until that one is equal.

[designed: owner, 2026-11-13] **v0.1 ships the core route now**, a scoped exception for v0.1 only. The
release is today's `goal2/desktop` window over the core route (the original under Unicorn), fixing only the
playtest blockers #455 (apparent freeze after shots), #454 (in-match tactics) and #428 (match speed; pacing
work on the Unicorn path is allowed for this release). It is published as the portable Windows ZIP, with the
player supplying their own GOAL.EXE and GOAL.DAT: the core boots from the player's GOAL.EXE, not from the
owner's recorded date-call state, which never ships (rule 14). After v0.1, m3 and the standalone engine stay
the direction; nothing else of the 2026-10-27/11-03 decisions changes. Milestone #705. v0.1.0 is published as soon
as its tasks are merged and the package run is green; its milestone review and playtest follow publication (owner,
2026-11-13), for v0.1 only.

[designed: owner, 2026-12-02] **The main session builds the sealed Play action upstream** (goal2-archaeology #705: the nine
pre-Play routines, the branch 000E:772A and `play_action()`, delivered as T140 in #734, merge `cf89f932`) in the delivery clone,
and goal2 adopts it by a re-vendor (T170ch) rather than waiting for another session. Both required seasons (1992/stage 2, 1994/stage 5)
are proved press by press against the original from the opening to the terminal boundary (T170cj, T170f; receipts on #566).

[designed: owner, 2026-12-16] **v0.2 is the first release of the m3 native route** (checklist and plan: #1129). Required for 0.2.0, beside the
owner's playtest: watching another country's match (#570), cancelling or rearranging your own friendly (#571) and F2 (rename a player) at the
held pre-match bench, the half-time bench and during a match (widened the same day, #1129). Each needs upstream work in goal2-archaeology
first, then one re-vendor. 2 to 6 managers (#551) is out of 0.2.
[designed: owner, 2026-12-16] **v0.3 is a web application that runs in the player's browser**, with no server for the game engine (poor
performance accepted at first; [docs/web-app.md](docs/web-app.md), #1130). **GOAL.DAT is not a requirement for the player: the page fetches it
at the start from a URL the deployment configures; the repository and its releases stay clean (rule 14 unchanged), and no session uploads the
file.**

## Resuming authorised work

[designed: owner handover, 2026-10-29] Continue in the owner's selected fresh Claude
session, with the same task, fidelity and merge requirements. First read
[AGENTS.md](AGENTS.md), [docs/process.md](docs/process.md) and the newest comment
for your track on the `checkpoint` issue #471 (the earlier handover is
[#308's](https://github.com/diegoami/goal2/issues/308#issuecomment-6442836606)), then recheck live PR
heads, labels and checks. Status and pending runs belong on
those issues/PRs; never infer completion from an old handover or a percentage estimate.

The independent delivery clone is `/home/diego/projects/goal2-archaeology-engine`;
`/home/diego/projects/goal2-archaeology` belongs to the other analysis session and
must be preserved. Cloud checkouts use their own persistent workspace paths and
[docs/cloud.md](docs/cloud.md); fetch the recorded remote branches/evidence rather
than assuming local caches/private captures are present. Record actual models used.

Never read or alter the owner's untracked `.claude/settings.local.json.clother-20261020-181204.bak`,
`1` or `error1.txt`. Preserve active/unresolved work and unique evidence. No obsolete
#253 automatic sequence, extra-country surname research, old-career migration or
Unicorn performance optimisation is authorised by a resume.

## Working rules
1. The main session plans, triages, talks to the owner and merges. It implements itself or spawns
   a subagent (`.claude/agents/implementer.md`) on its own judgment; the owner names a model only
   when they want a specific one.
2. Work on a branch in the checkout at hand; one task at a time per checkout. [designed: owner,
   2026-11-09] **No worktrees in a cloud session**, which is what the rule was written for
   (6476bd26, "cloud-viable workflow"): a cloud checkout is its own workspace and a worktree does
   not travel into one. Locally a worktree is allowed, and is one task per worktree like any other
   checkout. It still needs its own `.cache` and `.venv` to run anything, so a spare clone is
   usually the cheaper answer.
   Locally a task branch `task/T<nn>-<slug>`; in a cloud session the session's own `claude/…`
   branch, for every task of that session (process.md §3). Never `git stash`, never force-push,
   never rewrite `main`.
3. One task, one PR, merged by the main session once its Done-when lines and
   `python3 tools/check_premerge.py --expected-head <sha>` pass (focused task checks plus
   the fast regression gate; full Linux/Windows suites run on the integrated milestone, process.md §3), and
   required hosted Linux/Windows/native-scaling checks pass at the checked head (docs-only skips or unchanged-code
   receipt reuse must satisfy process.md §3). Locally
   `gh pr merge <pr> --squash --match-head-commit <sha>`; in a cloud session
   `gh pr merge <pr> --merge --match-head-commit <sha>` (never squash), then
   `git pull --ff-only origin main` on the session branch. Behind a REST-only cloud proxy,
   use the equivalent head-pinned REST forms in `docs/cloud.md` instead of the GraphQL CLI commands.
4. [designed: owner, 2026-10-29, as in malpaco] Only milestones mandate a review. A PR merges
   when its Done-when lines and checks pass, with no per-PR review. At each milestone the main
   session opens the milestone issue and gives the owner the review prompt
   ([docs/milestone-review.md](docs/milestone-review.md)); the owner runs it on a model of their
   choice. A per-PR review happens only when the owner asks for one, from a prompt the main
   session writes (`tools/review_pr.sh <pr> <cli> <model> --print`). No session starts a review.
   Relay review findings in full.
5. The Done-when is not negotiable by the implementer: it stops and reports, never weakens an
   assertion, skips a test or edits its task file. The main session amends a Done-when on `main`
   with the reason in the commit message.
6. A question is not a request to edit files. Answer it; propose any fix and wait.
7. Design decisions go to the owner; nothing else waits for the owner.
8. A lesson or decision of the owner goes into this file or `docs/` in a commit, never only into
   a model's memory.
9. Status lives in GitHub labels and issues, not in documents.
10. Until the first playable build, schedule only bugs that break play; the rest are `post-playable`.
11. Undo a scratch edit by writing back the file's saved contents, or commit first; never
    `git checkout`, `git restore` or `git reset` a file with uncommitted work.
11a. Start a long job with `tools/jobs.py start` and checkpoint with `tools/checkpoint.py`
    (process.md §10). Wait on a background job by its PID (`while kill -0 <pid>; do sleep 30; done`) or by the
    final line of its log, never with `pgrep -f`: it matches the waiting shell's own command line,
    so the wait never ends (L48 of the old harness; again in the first cloud session, 2026-10-20).

## UI evidence

[designed: owner, 2026-11-25, #862; 2026-11-27] The UI is redesigned in `goal2/ui` from the
original. The sources, which one wins when they disagree, and the issues that carry the design
are indexed in [docs/design/README.md](docs/design/README.md). The current execution order is
[#862](https://github.com/diegoami/goal2/issues/862). The documented original is the default for
layout, information hierarchy, colour roles, key placement and the order of play. A departure
names its benefit to the player.

Before investigating, describing or changing a game screen, read the relevant chapters of the
[original illustrated manual](docs/original-game/README.md) and the
[rebuild’s illustrated manual](docs/current-game/README.md). The rebuild's manual shows the older
`goal2/desktop` window that v0.1 ships. For `goal2/ui`, use #862's before-and-after captures (see the
index). Use the original
[playthrough](docs/original-game/playthrough.md) and [screen inventory](docs/original-game/screen-inventory.md)
to find the exact capture and its sequence of actions. Check the game version and screen phase when
comparing the captures with a live report. Check the [accepted UI design](docs/design/ui-2026-11/README.md)
for deliberate differences. Cite the relevant capture or playthrough step in the task or PR before
changing a screen. Make a new capture or ask the owner only if the existing evidence leaves a question open.

## Project rules
12. **Evidence tags.** Every behaviour claim in code or docs is tagged `[confirmed]` (cites the
    goal2-archaeology finding(s) and commit it rests on), `[derived]` (follows from confirmed
    claims) or `[designed]` (a choice of this rebuild). A `[designed]` choice that later
    contradicts a finding is a bug.
13. **Engine truth is vendored, never edited.** Files under `goal2/engine/` are copies pinned in
    `PROVENANCE.md`. A defect there goes upstream to goal2-archaeology and arrives here only as a
    deliberate re-vendor that records the new commit.
14. **Everything in the repository, except the original game.** The rebuild's own artifacts are
    committed (a file over ~50 MB goes to a GitHub release). No GOAL2 asset, savestate or
    executable byte enters this public repository or its releases: those live in the owner's
    private Google Drive folder, pulled into the git-ignored `.cache/` with `tools/artifacts.py`
    ([docs/artifacts.md](docs/artifacts.md)).
    [designed: owner, 2026-10-31] One exception: the sealed match engine's constant tables
    (`goal2/engine/tables/ds.hex` and `code_data.hex`, about 43 KB sliced from GOAL.EXE: its
    initialised data and the code segments' data areas, goal2-archaeology T80a) are vendored and
    committed like the engine, so a player needs no GOAL.EXE to play. This supersedes the owner's
    2026-10-29 "built on the player's machine, never committed" for these two files only; GOAL.EXE
    itself, other assets and savestates stay out.
    [designed: owner, 2026-12-28, #1260] The public web app may carry `panels.json`, the original's text screens that
    `tools/build_web.py` unpacks from `ds.hex`. The two tables are in its `goal2.zip` too, because the engine runs in the
    page, as they are in the Windows ZIP. GOAL.DAT stays out of the repository, the releases and the build: the
    deployment serves it (2026-12-16, above).
15. **The fidelity test is the arbiter.** When the rebuild and the vendored model disagree on a
    case the model is seed-exact for, the rebuild is wrong until proven otherwise.
16. **Tests fail before and pass after.** Every new behaviour arrives with the test that visits
    it, and the PR says how the failure was shown. A comment asserting behaviour at an edge comes
    with the test that visits that edge.
