# Optional 22-player squads

[designed: owner2026-11-18, #777; T231; owner, 2026-11-27, #862/T240]
An ordinary squad remains twenty. The optional 22 capacity begins with the same
twenty and two empty additional places.
[designed: owner, 2026-12-04; T316] A new career in `goal2/ui` starts at 22: the country's
twenty and two empty places; S08's *Size* control gives the twenty back.
[designed: owner, 2026-12-13, #1103] **The 22-place start is required for m3**, on native careers too. T328's native new
careers start at twenty and T333 deleted T316's test, which protected the start on the template route; the native
route's start, size control and match activation are the work that restores it (docs/plan.md item 5).
[designed: T334] **Native careers, slice 1:** `SeasonCampaign` holds the capacity and the extra places beside the engine
state (`goal2/game/native_extended.py`); a new career starts at 22 with both places empty; S08's size control gives the
twenty back; the `.g2game` document carries `squad: {capacity, players}` only when the capacity is not twenty; a
filled place needs the state to be checked against.
[designed: T335] **Slice 2a:** a place may hold a made-pool player outside the twenty (`SeasonCampaign.fill_extra`; checked on
load and save; emptied by `repaired` when a round or an edit takes him out of the pool or into the twenty); the native
match day passes the filled places as `extra_players` through the season's `configure` and the held match lists them on an
eleven-man bench [measured: T335]. The squad and pool moves and S19 are slice 2b (T336).
[designed: T336] **Slice 2b:** on a native squad a vacant place and a pool player (through the original's pool gate) fill it, a
pool player replaces a selected extra, and a squad player exchanged with an extra is the original's own roster move (the
extra joins the twenty, the squad player takes the place). The held match's snapshots take the engine's eleven-man
bench (`goal2/game/selected_bench.py`). The in-match stop screens still list the physical twenty (T337).
[designed: T337] **Slice 2c:** the half-time and substitution screens draw a 22-row strip when the decision has extras (the managed
side's twenty, then the extras); an extra is chosen as the incoming substitute like any bench player and the engine plays
him [measured: T337]. His position and personal tactics are not editable until he is in the twenty (no squad slot). The
original's own refusals stand: a goalkeeper into an eleven that has one is refused ("too many goalkeepers").
[designed: T338] **Slice 3:** on a native 22-place career the assistant's request also asks for the two extra places
(`recommend(extra_places=2)`, the original's strength call over the pool the new twenty leaves, `balanced_extras`); they
are published with the twenty, checked against the new state, kept in the `.g2game`, and replace a choice the player made.
A twenty-place career's request and selection are as they were. A loaded career keeps its saved capacity. All selected players are intended to be
match-day eligible: eleven starters plus eleven substitutes.

[designed: owner, 2026-11-27, #862/T240] Twenty-four places are withdrawn: 22 is
the largest. A career saved with 24 places loads as 22 — empty extra places are
dropped first, then the last filled ones, and those players return to the pool
they were recruited from — so no save is refused. The one exception is a receipt
a 22-place squad cannot host: if that career's last watched match saved a
24-place selected-bench receipt, that receipt is dropped (its summary and F4
for that one match are no longer available) rather than refusing the career;
its records, results and RNG are untouched.
The complete feature requires the native extended-bench input capability and
the screen/worker wiring; the state/save layer alone does not activate it.

The original assistant still chooses its original recommended twenty. Its
additional selection uses actual original-strength scores for remaining
players: exclude current keepers and unavailable players, take the strongest
candidate among the least represented additional defence/midfield/attack
groups, and keep pool order for equal scores. The two places use different
groups when candidates allow. A vacant place remains only if no eligible
outfield player is left.
This is a designed addition, not an original larger-squad rule or a displayed
overall rating.

`GameState.squad_capacity` and nullable `extra_squad` words retain this metadata
separately from the native20/80 country/pool arrays. `extended_squad.resized`
creates a private candidate; `squad_slots` includes vacancies and
`visible_pool` excludes selected extras. Shrinking returns dropped selections
to that visible pool. Validation requires correct capacity/slot count, exact
integer IDs, unique selected membership and current made-pool ownership.

Session-save version5 is used only for the optional larger-squad group:
`extended_squad: {capacity:22, players:[word|null,word|null]}`. It preserves
empty places, selections and any identities, and a document that still says
capacity 24 is read as 22 with the rule above. Versions1..4 remain readable, and an
ordinary twenty-player save keeps its previous version/encoding. Version5
requires its exact group; malformed/unknown fields or invalid membership reject.
The original DOS binary layout is not widened or used to store these extras.

```sh
python -m unittest goal2.tests.test_extended_squad_t231 goal2.tests.test_session_save -v
```

[designed: T233; T240] The desktop model can explicitly resize 20/22, fill a vacant
extra place, project every filled selected member and hide those members from
pool search/filter results. These are copied canonical GameState operations;
no live engine memory is written. A selected extra exchanged with an XI member
preserves full selection and captain repair, even when outside recruitment is
closed. Recruiting an outside player into an extra place retains the existing
availability/window policy. Physical country/pool arrays remain20/80, and
save/reload retains nullable places. Visible size controls and match activation
require the later accepted native/UI consumer delivery.
