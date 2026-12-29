# Tasks

One file per task, `T<nn>.md`, from [`TEMPLATE.md`](TEMPLATE.md). The issue's `status:*` label is the
status; this index carries none.

- [T231](T231.md): optional22/24-player squad metadata, saves and balanced-extra policy; owner feature#777 (#781).
- [T232](T232.md): original-strength balanced extras through the existing cancellable assistant pipe (#785, owner feature#777).

| Task | Title | Issue | Merge after |
| --- | --- | --- | --- |
| T01 | The walking skeleton: the package, the quick-engine seam, one fixture end to end | — | — |
| T10 | The screen framework: the character grid (80×25) and a plain-text renderer | #24 | T09 |
| T11 | The country select screen: 128 countries, cursor + keys, write the choice to the state adapter | #26 | T10 |
| T12 | The squad select screen: 20 players, pick captain, write the eleven + captain to the state adapter | #28 | T11 |
| T13 | The tactics screen: 8 team tactics bits, toggleable, write to state | #30 | T12 |
| T14 | The result screen: run the vendored engine, display score + goals, label as stand-in | #32 | T13 |
| T15 | The computer's eleven + tactics: A-CPU-1 + A-CPU-2 stand-ins | #34 | T14 |
| T16 | The main loop driver | #36 | T15 |
| T17 | State adapter writes starting_eleven / captain / country_tactics | #38 | T16 |
| T18 | Main loop saves user state before run_result | #40 | T17 |
| T19 | Diagnose the LCG draw-order divergence against E006 byte-exact | #11 | T18 |
| T20 | Reconcile the LCG draw order and base-table indexing against E006 byte-exact | #11 | T19 |
| T21 | Move new_game/skills/state out of goal2/engine/ | #43 | T20 |
| T22 | Pin the vendored engine's change-tactics-when-behind behaviour (A-CPU-2 change side) | #51 | T21 |
| T23 | Display interactive grids before reading input | #53 | T22 |
| T24 | Support Codex alongside the existing Claude workflow | #56 | T23 |
| T25 | Make terminal keys immediate and restore input settings | #59 | T24 |
| T26 | Run a complete friendly through both halves | #62 | T25 |
| T27 | Make navigation visible in plain terminal output | #67 | T26, fix #65 |
| T28 | Choose the starting eleven | #70 | T27 |
| T29 | Match preview before kickoff | #72 | T28 |
| T30 | Understand the match result | #76 | T29 |
| T31 | Clear terminal presentation | #78 | T30 |
| T32 | Repeat friendlies with retained state | #80 | T31 |
| T33 | Save and resume a friendly session | #83 | T32 |
| T34 | Browser dashboard and squad prototype | #86 | T33 |
| T35 | Browser country selection and real squad data | #88 | T34 |
| T36 | Browser lineup, captain, tactics and preview | #89 | T35 |
| T37 | Play and repeat friendlies in the browser | #90 | T36 |
| T38 | Browser save and resume | #91 | T37 |
| [T39](T39.md) | Reconcile the campaign evidence register (medium) | [#73](https://github.com/diegoami/goal2/issues/73) | — |
| [T40](T40.md) | Campaign state, calendar and fresh start (hard) | [#100](https://github.com/diegoami/goal2/issues/100) | T39 |
| [T41a](T41a.md) | Build opening campaign fixture metadata (hard) | [#125](https://github.com/diegoami/goal2/issues/125) | T40 |
| [T41](T41.md) | Play scheduled friendlies in the browser (medium) | [#101](https://github.com/diegoami/goal2/issues/101) | T41a |
| [T42](T42.md) | Apply match energy and between-fixture recovery (medium) | [#102](https://github.com/diegoami/goal2/issues/102) | T41 |
| [T43](T43.md) | Update confidence and display team morale (medium) | [#103](https://github.com/diegoami/goal2/issues/103) | T42 |
| [T44](T44.md) | Enforce injuries and suspensions at selection (medium) | [#104](https://github.com/diegoami/goal2/issues/104) | T43 |
| [T45](T45.md) | Portable national pool and twenty-player squad (medium) | [#105](https://github.com/diegoami/goal2/issues/105) | T44 |
| [T46](T46.md) | Prepare computer teams for campaign fixtures (medium) | [#106](https://github.com/diegoami/goal2/issues/106) | T45 |
| [T47](T47.md) | Allow halftime substitutions in campaign matches (hard) | [#107](https://github.com/diegoami/goal2/issues/107) | T46, T71 |
| [T48](T48.md) | Resolve other countries’ scheduled fixtures (medium) | [#108](https://github.com/diegoami/goal2/issues/108) | T47 |
| [T49](T49.md) | Build competition tables and code-based tie-breaks (medium) | [#109](https://github.com/diegoami/goal2/issues/109) | T48 |
| [T51a](T51a.md) | Accept the competitive original-match kit (hard) | [#170](https://github.com/diegoami/goal2/issues/170) | T49 |
| [T51](T51.md) | Resolve competitive matches, extra time and penalties (hard) | [#111](https://github.com/diegoami/goal2/issues/111) | T49, T51a |
| [T50](T50.md) | Play continental qualifying campaigns (hard) | [#110](https://github.com/diegoami/goal2/issues/110) | T51, T80 |
| [T52](T52.md) | Play continental finals through a champion (hard) | [#112](https://github.com/diegoami/goal2/issues/112) | T50 |
| [T53](T53.md) | Play World Cup qualifying and regional playoffs (hard) | [#113](https://github.com/diegoami/goal2/issues/113) | T52 |
| [T54](T54.md) | Play World Cup finals through a champion (hard) | [#114](https://github.com/diegoami/goal2/issues/114) | T53 |
| [T55](T55.md) | Apply competition points and world rankings (medium) | [#115](https://github.com/diegoami/goal2/issues/115) | T54 |
| [T56](T56.md) | Age players at campaign stage boundaries (medium) | [#116](https://github.com/diegoami/goal2/issues/116) | T55 |
| [T57](T57.md) | Retire and replace players without breaking squads (hard) | [#117](https://github.com/diegoami/goal2/issues/117) | T56 |
| [T58](T58.md) | Finish a cycle and begin the next one (medium) | [#118](https://github.com/diegoami/goal2/issues/118) | T57 |
| [T59](T59.md) | Validate a complete playable four-year cycle (medium) | [#119](https://github.com/diegoami/goal2/issues/119) | T58 |

## Original watched-engine stage 1

See the [sequenced backlog](../watched-engine-backlog.md) for review gates, difficulty and scope.

| Task | Title | Issue | Merge after |
| --- | --- | --- | --- |
| [T60](T60.md) | Accept original watched-match entry evidence (Medium) | [#248](https://github.com/diegoami/goal2-archaeology/issues/248) | Decision/estimate gate; accepted PR #251 evidence with T62 |
| [T61](T61.md) | Accept reusable original watched-match packaging (Medium) | [#249](https://github.com/diegoami/goal2-archaeology/issues/249) | T60 evidence; PR #251 approved/merged; acceptance with T62 |
| [T62](T62.md) | Vendor optional watched kit and verify handoff (Easy–Medium) | [#132](https://github.com/diegoami/goal2/issues/132) | PR #251 approved/merged; T60/T61 coverage |
| [T63](T63.md) | Adapt game state into an original watched fixture (Medium) | [#133](https://github.com/diegoami/goal2/issues/133) | T62 |
| [T64](T64.md) | Commit watched results atomically and preserve saves (Medium) | [#134](https://github.com/diegoami/goal2/issues/134) | T63 |
| [T65](T65.md) | Run watched matches in a worker with progress (Medium) | [#135](https://github.com/diegoami/goal2/issues/135) | T64 |
| [T66](T66.md) | Watch an original friendly in a Pygame match view (Medium) | [#136](https://github.com/diegoami/goal2/issues/136) | T65, T70 |

## Planning maintenance

| Task | Title | Issue | Merge after |
| --- | --- | --- | --- |
| [T67](T67.md) | Reconcile stage-1 backlog with the interactive kit | [#140](https://github.com/diegoami/goal2/issues/140) | Existing stage-1 backlog and kit handover |
| [T68](T68.md) | Reconcile desktop pivot and campaign UI contracts (Medium) | [#148](https://github.com/diegoami/goal2/issues/148) | T44; owner desktop decision |

## Desktop interface

[designed: owner #148; T68] See the [desktop roadmap](../desktop-ui-roadmap.md).
Historical browser contracts T34–T38 are preserved; these are separate implementation slices.

| Task | Title | Issue | Difficulty | Merge after |
| --- | --- | --- | --- | --- |
| [T69](T69.md) | Desktop country and management shell | [#149](https://github.com/diegoami/goal2/issues/149) | Medium | T44 |
| [T70](T70.md) | Desktop quick friendly and campaign loop | [#150](https://github.com/diegoami/goal2/issues/150) | Medium | T69 |
| [T71](T71.md) | Desktop national pool controls | [#151](https://github.com/diegoami/goal2/issues/151) | Medium | T45, T70 |

## OpenCode 2 migration

[designed: owner #168,2026-10-17] Protocol acceptance precedes the runtime cutover.

| Task | Title | Issue | Difficulty | Merge after |
| --- | --- | --- | --- | --- |
| [T72a](T72a.md) | Pin OpenCode 2 protocol fixtures and adapter contract | [#173](https://github.com/diegoami/goal2/issues/173) | Hard | Existing reviewed harness |
| [T72](T72.md) | Migrate review launch, monitoring and recovery to OpenCode 2 | [#168](https://github.com/diegoami/goal2/issues/168) | Hard | T72a |

## Additional review transport

| Task | Title | Issue | Difficulty | Merge after |
| --- | --- | --- | --- | --- |
| [T73](T73.md) | Add direct Claude CLI and run one Sonnet review trial | [#174](https://github.com/diegoami/goal2/issues/174) | Hard | T72 |

## Modern football GUI proposal

[designed: owner #182, 2026-10-18] See the [visual study and bounded backlog](../design/football-gui/README.md).
These contracts come from planning PR188; per-slice preflight and main-session
retriage govern dispatch. Child issue identities are linked below; GitHub labels own status.

| Task | Title | Issue | Difficulty | Merge after |
| --- | --- | --- | --- | --- |
| [T74](T74.md) | Qt football shell and shared visual tokens | [#193](https://github.com/diegoami/goal2/issues/193) | Medium | #182 plan, T70, T71, T66, T80, T83 |
| [T75](T75.md) | Country identity, selection and overview | [#194](https://github.com/diegoami/goal2/issues/194) | Medium | T74, #181/PR183 |
| [T76](T76.md) | Squad/tactics draft workspace | [#195](https://github.com/diegoami/goal2/issues/195) | Hard | T75, T47, #164 |
| [T77](T77.md) | National pool exchange workspace | [#196](https://github.com/diegoami/goal2/issues/196) | Medium | T76, T71 |
| [T78](T78.md) | Fixture/result scoreboard and standings | [#197](https://github.com/diegoami/goal2/issues/197) | Medium | T75, T49, T51 |
| [T79](T79.md) | Qt/Pygame match presentation | [#198](https://github.com/diegoami/goal2/issues/198) | Hard | T74, T76, T78, T66, T83 |

## Continental qualifying desktop prerequisite

| Task | Title | Issue | Merge after |
| --- | --- | --- | --- |
| [T80](T80.md) | Play pending original competitive fixtures in the desktop (Hard) | [#189](https://github.com/diegoami/goal2/issues/189) | T51 |

## Original-engine animated pitch

[designed: owner,2026-10-18] The [pitch sequence](../design/animated-pitch/README.md)
precedes the management GUI redesign. Each slice gets independent review and
main-session preflight before implementation; status stays in issue labels.

| Task | Title | Issue | Difficulty | Merge after |
| --- | --- | --- | --- | --- |
| [T81](T81.md) | Validate original pitch coordinates and observation fidelity | [#211](https://github.com/diegoami/goal2/issues/211) | Hard | T66, T80 |
| [T82](T82.md) | Stream bounded original pitch frames independently of match events | [#212](https://github.com/diegoami/goal2/issues/212) | Hard | T81, T80 |
| [T83](T83.md) | Watch a numbered animated pitch in Pygame | [#213](https://github.com/diegoami/goal2/issues/213) | Hard | T82, #209 |

## Playtest usability and player information

[designed: owner,2026-10-19] Preserve the original information and improve access;
status remains in GitHub labels. The browsing bug is [#241](https://github.com/diegoami/goal2/issues/241).
The priority column records the manual audit's **proposed order**, not an owner-approved dispatch;
the main session still triages scope, dependencies and review for each follow-up. Issues
[#248](https://github.com/diegoami/goal2/issues/248)–[#251](https://github.com/diegoami/goal2/issues/251)
are in **goal2**, distinct from the archaeology #248/#249 rows above. [designed: issue #244 audit]

| Task | Title | Issue | Difficulty | Priority | Merge after / gate |
| --- | --- | --- | --- | --- | --- |
| [T84](T84.md) | Inspect complete original-style player attributes | [#242](https://github.com/diegoami/goal2/issues/242) | Hard | Existing backlog | T79, #241 |
| — | Illustrated original-game manual and UI/flow reference | [#244](https://github.com/diegoami/goal2/issues/244) | Documentation | High (owner) | Independent reference for #241–#243 and later UI slices |
| [T85](T85.md) | Find Play/Watch easily and choose match playback speed | [#243](https://github.com/diegoami/goal2/issues/243) | Medium | Existing backlog | T79 |
| — | Edit player roles, personal tactics and marking in desktop | [#248](https://github.com/diegoami/goal2/issues/248) | Scope/data audit first | High proposed | #241/#242 and supported-state audit; main-session triage |
| — | Browse campaign fixtures, standings, opponents and history | [#249](https://github.com/diegoami/goal2/issues/249) | Scope/data audit first | High proposed | Available campaign data audit; main-session triage |
| — | Scope and expose supported watched-match interventions | [#250](https://github.com/diegoami/goal2/issues/250) | Support matrix first | Medium proposed | Watched-kit/worker capability audit; main-session triage |
| — | Browse retained match summaries and assess saved-goal replay | [#251](https://github.com/diegoami/goal2/issues/251) | Retention audit first | Medium proposed | History-data audit; main-session triage |


## Whole-game plan #253

[designed: owner-approved queue, 2026-10-20] The [reconciled whole-game plan](../redesign-253/README.md)
holds the parity inventory, capability boundaries and open owner choices for the
accepted original-first desktop vision ([#266](https://github.com/diegoami/goal2/issues/266),
[docs/vision-266](../vision-266/README.md)). The visual direction is decided and is not
asked again; the earlier "Country desk" candidate is superseded history. The
[queue below](../redesign-253/backlog.md#approved-queue-and-first-supported-session)
is the owner-approved order, not a dispatch queue: each task keeps its own bounded preflight and
the repository's implementer and reviewer choice, and **plan acceptance is not implementation
approval**. Existing independently authorized work keeps its own contracts; this order does
not stop, cancel or redirect T79/T84/T85 or other active scopes. GitHub labels own
operational status.

| Lane | Planning scope | Issue / dependency gate |
| --- | --- | --- |
| 1 | Reconcile this plan; prepare bounded cloud slices | [#253](https://github.com/diegoami/goal2/issues/253); [#270](https://github.com/diegoami/goal2/issues/270) P0 cloud issue (referenced, not pre-split here); [#208](https://github.com/diegoami/goal2/issues/208)/[#268](https://github.com/diegoami/goal2/issues/268) keep their own tooling scope |
| 2 | Native validation, complete cards/bars, Play/Watch and speed; consuming proofs | [#198](https://github.com/diegoami/goal2/issues/198) (PR #240), [#242](https://github.com/diegoami/goal2/issues/242) and [#243](https://github.com/diegoami/goal2/issues/243); [B01/#259](https://github.com/diegoami/goal2/issues/259) split proofs |
| 3a | Launch, Resume and safe new career | [B02/#260](https://github.com/diegoami/goal2/issues/260); relevant #259 proof; G05 complete profile and #265 identity are separate |
| 3b | Original-style shell, Team and pool | [B03/#261](https://github.com/diegoami/goal2/issues/261) (split shell and Team/pool); #260 context, #198/#242/#243, #249 available information |
| 3c | Preparation, maximum-pitch play, result and Continue | [B04/#262](https://github.com/diegoami/goal2/issues/262); #261 shell, #198/#243, renderer/focus proof; #250 only supported decisions |
| 3d | First-slice acceptance oracles, started alongside 3a-3c | [B05/#263](https://github.com/diegoami/goal2/issues/263); first-slice acceptance is distinct from the 237-allocation full-parity gate |
| 3e | Available fixtures, tables and opponents; retained-history browsing | [#249](https://github.com/diegoami/goal2/issues/249) available-information slice; [#251](https://github.com/diegoami/goal2/issues/251) retained-history browsing |
| 4 | Independent career stream | [#110](https://github.com/diegoami/goal2/issues/110), [#112](https://github.com/diegoami/goal2/issues/112), [#113](https://github.com/diegoami/goal2/issues/113), [#114](https://github.com/diegoami/goal2/issues/114), [#115](https://github.com/diegoami/goal2/issues/115), [#116](https://github.com/diegoami/goal2/issues/116), [#117](https://github.com/diegoami/goal2/issues/117), [#118](https://github.com/diegoami/goal2/issues/118), [#119](https://github.com/diegoami/goal2/issues/119); [#155](https://github.com/diegoami/goal2/issues/155) |
| 5a | Supported decisions, retained records and replay | [#248](https://github.com/diegoami/goal2/issues/248), [#250](https://github.com/diegoami/goal2/issues/250), [#251](https://github.com/diegoami/goal2/issues/251) within their written bounds |
| 5b | Assistant/identity and local-manager contracts | [B06/#265](https://github.com/diegoami/goal2/issues/265), [B07/#264](https://github.com/diegoami/goal2/issues/264): contracts only; actual delivery unowned |
| 5c | Scope gaps with no delivery owner | [G01-G05, O13, O14](../redesign-253/decisions.md#unowned-capability-decisions): unowned; each full-parity claim needs a bounded contract; no task dispatch |
| 6 | Full-parity acceptance | B05/#263 full-parity gate; actual supported capabilities for B06/B07 and G01-G05, or explicit owner-named exceptions |

### Approved dependencies

[designed: owner-approved queue, 2026-10-20] Dependency order is stated **only** in the two tables below (and mirrored in `docs/redesign-253/package.json`); the lane rows above list issues without order. `validate.py --check vision` parses these rows and requires them to equal its independent list of the approved pairs: a reversed, missing or extra row fails, and so does a reverse arrow between issues or an order word that contradicts them elsewhere in this file. “#262” is the base match journey. The tables do not order #249, #263, lane 1 or lane 5, because the approved queue states no order for them. UI cosmetics are not part of the career stream’s order.

| Before | After | Source |
| --- | --- | --- |
| #198 | #242 | lane 2 |
| #198 | #243 | lane 2 |
| #260 | #261 | lane 3 |
| #261 | #262 | lane 3 |
| #262 | #251 | lane 3 |
| #110 | #112 | lane 4 |
| #112 | #113 | lane 4 |
| #113 | #114 | lane 4 |
| #114 | #115 | lane 4 |
| #115 | #116 | lane 4 |
| #116 | #117 | lane 4 |
| #117 | #118 | lane 4 |
| #118 | #119 | lane 4 |
| #155 | #117 | lane 4 |

| Not a prerequisite | Of | Source |
| --- | --- | --- |
| #259 | #198 | lane 2 |
| #259 | #242 | lane 2 |
| #259 | #243 | lane 2 |

### Lane 3 task files

[designed: autonomous run, 2026-10-21] #260 is split into two independently mergeable slices.

| Task | Title | Issue | Difficulty |
| --- | --- | --- | --- |
| [T86](T86.md) | Launch with Resume, Open another save and a reviewed new career | [#260](https://github.com/diegoami/goal2/issues/260) | Medium |
| [T87](T87.md) | Game save menu, Save as, and explicit replacement and quit decisions | [#260](https://github.com/diegoami/goal2/issues/260) | Medium |
| [T88](T88.md) | Complete original-style player cards, browsed from New career | [#288](https://github.com/diegoami/goal2/issues/288) | Hard |
| [T89](T89.md) | The original country card when choosing a country | [#288](https://github.com/diegoami/goal2/issues/288) | Medium |
| [T90](T90.md) | The management shell in the accepted original style | [#261](https://github.com/diegoami/goal2/issues/261) | Medium |
| [T91](T91.md) | The Country desk, Team and Pool pages in the accepted original style | [#261](https://github.com/diegoami/goal2/issues/261) | Medium |
| [T92](T92.md) | Rename a player and the manager | [#293](https://github.com/diegoami/goal2/issues/293) | Medium |
| [T93](T93.md) | Localized names for the national pool | [#295](https://github.com/diegoami/goal2/issues/295) | Medium |
| [T94](T94.md) | The watched pitch in the accepted original style | [#262](https://github.com/diegoami/goal2/issues/262) | Medium |
| [T95](T95.md) | Match preparation: both elevens, Quick or Watch, and the speed | [#262](https://github.com/diegoami/goal2/issues/262) | Medium |
| [T96](T96.md) | The original's pitch marks, officials and six speeds | [#262](https://github.com/diegoami/goal2/issues/262) | Medium |
| [T97](T97.md) | The result of a finished match, and Continue | [#262](https://github.com/diegoami/goal2/issues/262) | Medium |
| [T98](T98.md) | A Windows GitHub Actions workflow on every PR | [#278](https://github.com/diegoami/goal2/issues/278) | Medium |
| [T99](T99.md) | Team tactics and the attribute table in the GOAL style | [#304](https://github.com/diegoami/goal2/issues/304) | Medium |
| [T100](T100.md) | G8: the core runner | [#310](https://github.com/diegoami/goal2/issues/310) | Medium |
| [T101](T101.md) | Screens fit without scrolling: one fixed page, scaled | [#312](https://github.com/diegoami/goal2/issues/312) | Medium |
| [T102](T102.md) | The bench in a watched match: half time, and Enter mid-play | [#305](https://github.com/diegoami/goal2/issues/305) | High |
| [T103](T103.md) | G9: the screen catalogue of the core | [#315](https://github.com/diegoami/goal2/issues/315) | Medium |
| [T104](T104.md) | T102 review follow-ups, and the core tests as slow tests | [#316](https://github.com/diegoami/goal2/issues/316) | Small |
| [T105](T105.md) | G11: the desktop over the core — driver, desk, fixtures, tournament, history | [#321](https://github.com/diegoami/goal2/issues/321) | Large |
| [T106](T106.md) | G10: a new game over the core — start year, title, country choice, name | [#325](https://github.com/diegoami/goal2/issues/325) | Large |
| [T107](T107.md) | G12: the Team and Pool pages over the core | [#328](https://github.com/diegoami/goal2/issues/328) | Large |
| [T108](T108.md) | G14a: play the next game over the core — a round, captain, bench, results | [#331](https://github.com/diegoami/goal2/issues/331) | Large |
| [T109](T109.md) | G14b: watched match over the core — pitch, commentary and bench | [#333](https://github.com/diegoami/goal2/issues/333) | Large |
| [T110](T110.md) | G13a: complete three-column bulletins over the core | [#337](https://github.com/diegoami/goal2/issues/337) | Medium |
| [T111](T111.md) | G13b: continental finals and yearly continuation | [#339](https://github.com/diegoami/goal2/issues/339) | Medium |
| [T112](T112.md) | Convert original .GL and core .g2core saved games | [#341](https://github.com/diegoami/goal2/issues/341) | T100, T106 |
| [T113](T113.md) | G13c: World Cup finals and yearly continuation | [#342](https://github.com/diegoami/goal2/issues/342) | T111 |
| [T114](T114.md) | G13d: recover lineup refusals and repair positions | [#345](https://github.com/diegoami/goal2/issues/345) | T113 |
| [T115](T115.md) | G13e: resume the original round pause | [#349](https://github.com/diegoami/goal2/issues/349) | T114 |
| [T116](T116.md) | Watch by default and remove redundant live-frame work | [#350](https://github.com/diegoami/goal2/issues/350) | T114 |
| [T117](T117.md) | Restore original live-match commentary and speed composition | [#354](https://github.com/diegoami/goal2/issues/354) | T116 |
| T118 | G13f: original shootout announcement, managed order and continuation | [#357](https://github.com/diegoami/goal2/issues/357) | T115, archaeology T85 |

| T119 | G13g: recover both original extra-time intervals | [#365](https://github.com/diegoami/goal2/issues/365) | T118, fix #363 |
| [T120](T120.md) | G13h: recover original corner and goal-kick decisions | [#374](https://github.com/diegoami/goal2/issues/374) | T119, fix #371, docs #373 |

| [T121](T121.md) | G13i: bridge original save-name waits to core saves | [#380](https://github.com/diegoami/goal2/issues/380) | T120 |
| [T122](T122.md) | G15: declare the owner substitution-budget patch | [#386](https://github.com/diegoami/goal2/issues/386) | T121 |
| [T123](T123.md) | G16: prove an unattended four-year core cycle | [#390](https://github.com/diegoami/goal2/issues/390) | T122, fix #395 |
| [T124](T124.md) | Accept and vendor the sealed match-engine delivery | [#397](https://github.com/diegoami/goal2/issues/397) | upstream T78/T79/T80 accepted delivery |
| [T125](T125.md) | Adapt live Core inputs to sealed engine records | [#398](https://github.com/diegoami/goal2/issues/398) | T124 and accepted archaeology #427 input boundary |
| [T126](T126.md) | Validate port results into a private Core candidate | [#399](https://github.com/diegoami/goal2/issues/399) | T125 and accepted archaeology #427 output/write-set contract |
| [T127](T127.md) | Prove the natural Core match entry and return boundary | [#400](https://github.com/diegoami/goal2/issues/400) | T126 and accepted archaeology #427 continuation ABI |
| [T128](T128.md) | Run sealed Core matches in an isolated worker | [#401](https://github.com/diegoami/goal2/issues/401) | T124 and T125 |
| [T129](T129.md) | Save and resume backend-bound active Core matches | [#402](https://github.com/diegoami/goal2/issues/402) | T127 and T128 |
| [T130](T130.md) | Commit experimental port matches to the original Core once | [#403](https://github.com/diegoami/goal2/issues/403) | T126, T127, T128 and T129 |
| [T131](T131.md) | Present experimental Core port matches through public views | [#404](https://github.com/diegoami/goal2/issues/404) | T130 |
| [T132](T132.md) | Prove application equivalence across original and port Core sessions | [#405](https://github.com/diegoami/goal2/issues/405) | T131 |
| [T133](T133.md) | Prove native lifecycle and measure the Core port rollout candidate | [#406](https://github.com/diegoami/goal2/issues/406) | T132 |

| [T134](T134.md) | Core pool/team comparison | [#434](https://github.com/diegoami/goal2/issues/434) | fix #424 |
| [T135](T135.md) | Original-assistant pool suggestions | [#435](https://github.com/diegoami/goal2/issues/435) | T134 |
| [T136](T136.md) | Country-appropriate Core pool identities | [#433](https://github.com/diegoami/goal2/issues/433) | fix #424 |
| [T137](T137.md) | Core TEAM labels and manager screen text | [#438](https://github.com/diegoami/goal2/issues/438) | #443, #445 |
| [T138](T138.md) | Show the owned match window | [#430](https://github.com/diegoami/goal2/issues/430) | T109/T116 |
| [T139](T139.md) | Prominent Core half-time prompt and bench attention | [#456](https://github.com/diegoami/goal2/issues/456) | T108/T119 |
| [T140](T140.md) | Original goal replay controls and visible playback | [#429](https://github.com/diegoami/goal2/issues/429) | T139 |

- [T141](T141.md): contextual Team Info Back/Esc (#452).

- [T142](T142.md): original computed pitch kits, including blue Italy (#462).

- [T143](T143.md): preselect the original best captain and preserve manual choice (#453).

- [T144](T144.md): consume decoded TEAM skills, performance and characteristics (#458).

- [T145](T145.md): layout and page-reserve checks first in the pre-merge gate (#466).

- [T146](T146.md): provisioned Linux PR gate (#467).

- [T147](T147.md): portable Windows ZIP, bundled CPython and PyPy, playable from the folder (#468).

- [T148](T148.md): native UI scaling jobs on Linux and Windows CI (#469).

- [T149](T149.md): checkpoints and resumable work (#470).

- [T150](T150.md): re-vendor the sealed engine and its tables (#480).

- [T151](T151.md): play goal2's matches on the sealed port engine (#481).

- [T152](T152.md): the match worker under PyPy 3.11 (#482).

- [T153](T153.md): first-run import of the player's data folder (#508).

- [T154](T154.md): evaluate one clean UI/engine boundary (#516; absorbed by T158).

- [T155](T155.md): playing the next match is obvious, the playtest fixes (#523).

- [T156](T156.md): capture an uninterrupted playthrough of the original, design phase stage 1 (#525).

- [T157](T157.md): screen and flow design from the original's captures, design phase stage 2 (#526).

- [T158](T158.md): technology choice for the rebuilt UI, design phase stage 3 (#527).

- [T159](T159.md): the engine process and its pipe protocol, m3 Track A (#533).

- [T160](T160.md): watched and competitive matches on the engine pipe, m3 Track A (#534).

- [T162](T162.md): the new window's foundation: look, screen stack, import and help, m3 Track A (#536).

- [T163](T163.md): new window, start and new game, S02–S05, m3 Track A (#537).
- [T164](T164.md): new window, the desk and team info, S06–S07, m3 Track A (#538).
- [T176](T176.md): watch your own qualifiers on the Python route, m3 Track A (#556).
- [T178](T178.md): new window, fixtures, tournament and history, S11–S13, m3 Track A (#560).
- [T166](T166.md): new window, the pitch in the main window, S17, m3 Track A (#540).
- [T167](T167.md): new window, the match day, S14–S16 and S20, m3 Track A (#541).
- [T161](T161.md): delete the file-journal match channel, m3 Track A (#535).
- [T168](T168.md): new window, save, quit and load, S21, m3 Track A (#542).
- [T177](T177.md): new window, the four extras kept from today's window, m3 Track A (#557).
- [T169](T169.md): the portable ZIP gets the new window beside today's, m3 Track A (#543); revised 2026-12-13: `goal2.cmd` starts the new window (GOAL.DAT alone), the desktop's launcher is a development build's.
- [T180](T180.md): new window, the match stops and the bench, S18, S19, S09's mark line, m3 Track A (#574).
- [T181](T181.md): new window, action replay, saved goals and summaries, F3 and F4, m3 Track A (#575).
- [T182](T182.md): split the slowest test modules so the gate's jobs balance (#585).
- [T187](T187.md): continue after the selected captain is substituted (#593).
- [T184](T184.md): logical match-menu rows and country arrows (#596).
- [T185](T185.md): pause/resume while reading commentary (#597).
- [T186](T186.md): readable new-window text and prominent live bench feedback (#598).
- [T165](T165.md): new window, squad, pool and tactics, S08–S10, m3 Track A (#539).
- [T170](T170.md): the native tournament continuation and world turn, the Python route plays a whole season, m3 Track B (#566).
- [T183](T183.md): restore original assistant best-twenty selection on S08; required m3 parity (#594), after T170 and reviewed upstream T125.
- [T183a](T183a.md): fast-track native assistant/preparation proof before T170; retain the parent's UI and current-context acceptance.
- [T183b](T183b.md): project current opening-career metadata for the assistant and prepare a private, consistent candidate; no UI activation or native-season bootstrap.
- [T183c](T183c.md): explicit async Ins/mouse action over the shared PyPy pipe for supported current careers; retain the parent's full native-season/finals gates.
- [T183e](T183e.md): native manager-boundary assistant within SeasonSession; preserve held matches and round/key/delta identity, ahead of separate worker/UI delivery (#773).
- [T183f](T183f.md): private native assistant proposals with explicit one-use commit/abort; preserve cancellation ownership before worker/UI delivery (#775).
- [T183g](T183g.md): child-side worker protocol for staged native assistant proposals (#1000).
- [T183h](T183h.md): EngineProcess lease and reply validation for staged native assistant proposals (#1003).
- [T183i](T183i.md): publish a verified native assistant selection through the campaign ledger (#1007).
- [T183j](T183j.md): enable A and Insert for the native Squad assistant (#1009).
- [T183k](T183k.md): verify native Squad pointer and later-career assistant acceptance (#1012).
- [T183l](T183l.md): preserve squad order for consecutive assistant actions on the same native page (#1013).
- [T188a](T188a.md): authoritative edits while the original remains stopped (#599).
- [T188b](T188b.md): apply stopped substitutions immediately in the squad (#599).
- [T189](T189.md): focused PR checks and full validation at integrated milestones (#606).
- [T190](T190.md): explicit stopped-match return paths and consumed request status (#612).
- [T191](T191.md): manual-to-build screen/action fidelity matrix (#611).
- [T192](T192.md): original player-performance stars, preserving raw data (#611).
- [T193](T193.md): aligned player facts and semantic label/value colours (#611).
- [T194](T194.md): classify long actual-match scenarios under the approved slow-suite policy (#606).
- [T195](T195.md): original energy-zero injury fitness word/bar (#619).
- [T196](T196.md): accepted live-record API and bounded worker wire (#619).
- [T197](T197.md): original team panels in the career card data route (#611).
- [T198](T198.md): render delivered original TEAM panels with explicit browser context (#611).
- [T199](T199.md): confirm the completion transaction before publication (#627).
- [T200](T200.md): original country-header top ranks and strip attributes as data (#611).
- [T201](T201.md): render stored country-header top ranks and strip glyphs (#611).
- [T202](T202.md): original pre-match characteristic cells on the tactics screen (#633).
- [T170a](T170a.md): adopt the reviewed sealed-season dependency closure without activation (#650).
- [T170b](T170b.md): retain the actual headless season continuation, keys and detached observations after T170a.
- [T170c1](T170c1.md): consume events on an already-owned Match while preserving the legacy driver (#655).
- [T203](T203.md): distinguish the ordinary bench/request toggle from natural substitution opportunities and immediate swaps (#662).

- [T204](T204.md): a manual of the build as it ships, with its own screenshots (#664).
- [T205](T205.md): show the original's layout grammar as a drawn proposal (#666).

- [T206](T206.md): `artifacts.py pull NAME` writes the file under its own name (#683).

- [T208](T208.md): a density check: fail a screen that has a dead region (#672).
- [T170c2](T170c2.md): publish a completed sealed round atomically into the campaign (#566).
- [T170d](T170d.md): the Core oracle for one sealed round, and its terminal step (#566).
- [T209](T209.md): the foundation, part 1: a 16 × 32 cell, one text size, 4:3 (#667).
- [T210](T210.md): the foundation, part 2: the frame as a rule with its label, and a grid check (#667).
- [T211](T211.md): reflow the management screens, part 1: desk and squad (#667).
- [T211b](T211b.md): reflow the management screens, part 2: country, team info, fixtures (#667).
- [T212](T212.md): reflow the selection screens: bench, captain, taker, pitch (#667).
- [T212b](T212b.md): reflow the tactics screens: team, country and player tactics, team players (#667).
- [T213](T213.md): reflow the match-day flow (#667).
- [T214](T214.md): reflow the start flow: import, start, friendly, new game, players (#667).
- [T216](T216.md): reflow the small screens: home, bulletin, question, recordings, help, save (#667).
- [T215](T215.md): land the 32 px foundation: both lists empty, the branch reaches main (#667).

- [T170e](T170e.md): the 1992 season, stage 2 to its terminal boundary, compared to Core (#566).
- [T170fa](T170fa.md): original stage-5 start and sealed opening-round proof (#1027).

- [T170g](T170g.md): settle the pre-kick-off held-Match seam: the accepted S08/S10 edits after the S14 prefix, preserved on the same held Match (#718; upstream request goal2-archaeology #709).

- [T170h](T170h.md): vendor the held-Match configuration (T127), DEA6 pool selection (T128) and play_action (T130) at 7fbfd2e9, without activation (#718).

- [T170i](T170i.md): the window's pre-kick-off edits over the held-Match seam — the consumer mapping of #718 onto archaeology #711's pre-match decision and answers (#718).

- [T170j](T170j.md): vendor T132 part 1, the pre-match team input, at 39a84174 without activation (#718).

- [T170k](T170k.md): the window's pre-kick-off sequence over the held-Match seam — T170i's mapping driven and proven equal to direct answers, pool-disabled (#726).

- [T170l](T170l.md): vendor T132's pool arm at e02711cb without activation (#726).

- [T170m](T170m.md): vendor #714's pre-match continuation fix at ca3bf5d7 (#726).

- [T170n](T170n.md): the seam's pool exchange becomes the real pool answer — the chained sequence proven (#726).

- [T170o](T170o.md): retain the season and held Match in the existing PyPy worker (#735); window wiring follows.

- [T170p](T170p.md): adopt and carry the late captain Play answer after held pre-match edits (#739).

- [T170q](T170q.md): adopt full pre-match roster pair domains and repairable pair refusals (#742).

- [T170r](T170r.md): account for every pre-match control and define concrete activation prerequisites (#745).

- [T170s](T170s.md): expose detached current pre-match data from the held season worker (#746).

- [T170t](T170t.md): preserve raw news snapshots and provenance across the retained season pipe (#751).

- [T170u](T170u.md): adopt accepted native pre-match R/C position inputs and repairable refusals (#753; upstream T135/#721).

- [T170v](T170v.md): adopt accepted native pre-match personal tactic overrides with exact false/on/inherit semantics (#756; upstream T136/#723).

- [T220](T220.md): catalogue the penalty and free-kick taker screens (#695).

- [T222](T222.md): boot the core from the player's own GOAL.EXE, v0.1 (#705).
- [T223](T223.md): the original's delay at the time it asks for, #428 and #455, v0.1 (#705).
- [T224](T224.md): tactics during a match by the original's own route, #454, v0.1 (#705).
- [T225](T225.md): the v0.1 portable ZIP for a player with their own GOAL.EXE and GOAL.DAT (#705).
- [T226](T226.md): the window offers the penalty and free-kick taker decisions (#705).
- [T227](T227.md): the window reads no wait from a step that is still running (#705).
- [T228](T228.md): the sound's note shows on a host slower than the original's pacing (#705, #455).
- [T229](T229.md): publish a release from a green Package run's own ZIP (#705).
- [T230](T230.md): T100's budget test keeps its delay loop under T223 (#705).

- [T170w](T170w.md): adopt accepted native pre-match marking with distinct inherit/protected-zone/opponent goals in the held worker (#763; upstream T137/#726).

- [T170x](T170x.md): immutable decision-bound current pre-match window data, including native squad/pool/opponent cards and marking (#768).

- [T170y](T170y.md): confirmed single-flight held-Match edit/captain coordinator using the accepted current view (#770).

- [T170z](T170z.md): actual pre-match screen bindings over an explicitly owned held session, preserving native edits/current views/captain handoff (#776).

- [T170aa](T170aa.md): native shared-session ownership, pre-match entry/handoff and disposal (#783).

- [T170ab](T170ab.md): opt-in completed-tick native pitch feed for the retained-Match driver (#808).

- [T170ac](T170ac.md): paced retained native match driver, explicit pause and same-call resume adoption (#810).
- [T170ad](T170ad.md): existing pitch screen over the retained native driver, with explicit owner stop/completion callbacks (#814).
- [T170ae](T170ae.md): pure decision-bound current stopped-Match snapshot and immutable verifier (#818; prerequisite of #817).
- [T170af](T170af.md): driver-owned verified current stopped views and native card decoder data (#822).
- [T170ag](T170ag.md): current completed-Match data and original final board before explicit round resume (#828).
- [T233](T233.md): optional22/24 squad management and nullable roster projection; hidden until native/UI delivery (#787).

- [T234](T234.md): deliberate accepted full selected-bench kit adoption before larger-squad worker/UI integration (#819).

- [T235](T235.md): pure current-pool preparation for larger watched squads, without consumer activation (#824).

- [T236](T236.md): strict selected-bench decision/result validation before extended worker/publication activation (#826).

- [T237](T237.md): explicit extended-result saves, retaining old versions and validation profiles (#830).
- [T238](T238.md): selected bench in watched and competitive matches, with career publication (#835).

- [T170ah](T170ah.md): adopt the opt-in SDK review decision for the retained native season (#829).
- [T239](T239.md): show squad size, vacancies, and the full match-day bench (#837).
- [T240](T240.md): withdraw the 24-player squad; a longer saved squad loads as 22 (owner, 2026-11-27, #777).
- [T241](T241.md): S19's section headers and Enter on the key line (#862).
- [T242](T242.md): S11–S13 fixtures, tournament and history; the honest Enter caption and the Ins line (#862).
- [T243](T243.md): S20–S22 board, save box and help at the page's right edge, and the help's title (#862).
- [T244](T244.md): S02's corner block and title bands, the pilot of #673 (#862).

- [T170ai](T170ai.md): read-only native post-match review and explicit Exit (#840).

- [T170aj](T170aj.md): retained half-time substitution, team tactics and explicit Play (#842).

- [T170ak](T170ak.md): retained native taker and penalty-order choice binding (#844).
- [T170al](T170al.md): retained ordinary pause and substitution request (#846).
- [T170am](T170am.md): retained timed substitution opportunity (#848).
- [T170an](T170an.md): retained legal immediate substitution (#852).
- [T170ao](T170ao.md): retained extra-time start and midpoint (#855).
- [T170ap](T170ap.md): team tactics at an ordinary retained pause (#858).
- [T170aq](T170aq.md): live player positions at a retained bench (#860).
- [T170ar](T170ar.md): live own tactics at a retained bench (#863).
- [T170as](T170as.md): live marking at a retained bench (#867).
- [T170at](T170at.md): one explicit retained native match day (#869).
- [T170au](T170au.md): verified native round bulletins (#874).
- [T170av](T170av.md): verified native round results in S14 (#876).
- [T170aw](T170aw.md): verified native results without a managed fixture (#880).
- [T170ax](T170ax.md): publish acknowledged native worker rounds atomically (#882).
- [T170ay](T170ay.md): save and restore committed native campaigns (#886).
- [T170az](T170az.md): native named saves in Save and Continue (#889).
- [T170ba](T170ba.md): committed native manager’s Desk view (#894).
- [T170bb](T170bb.md): open the existing Desk for an explicitly loaded native campaign (#898).
- [T170bc](T170bc.md): play the next native round from the loaded Desk (#901).
- [T170bd](T170bd.md): browse the committed native squad and pool from the Desk (#904).
- [T170be](T170be.md): publish and retain a standalone native squad edit (#908).
- [T170bf](T170bf.md): produce native standalone R/C position edits (#910).
- [T170bg](T170bg.md): carry standalone R/C candidates over the PyPy engine pipe (#913).
- [T170bh](T170bh.md): enable native position edits from Select Squad (#915).
- [T170bi](T170bi.md): produce standalone squad moves and pool exchanges (#918).
- [T170bj](T170bj.md): carry standalone roster moves over the cancellable PyPy pipe (#921).
- [T170bk](T170bk.md): enable Enter moves in native Select Squad (#924).
- [T170bl](T170bl.md): produce standalone personal tactic edits (#927).
- [T170bm](T170bm.md): carry standalone personal tactics through the PyPy worker (#930).
- [T170bn](T170bn.md): enable native personal tactics from Select Squad (#934).
- [T170bo](T170bo.md): produce standalone native team-tactic toggles (#937).
- [T170bp](T170bp.md): carry standalone Team tactics through the PyPy worker (#939).
- [T170bq](T170bq.md): enable Team tactics from the native Desk (#942).
- [T170br](T170br.md): read the native Team info rankings and country card (#945).
- [T170bs](T170bs.md): open native Team info and its tactics from the Desk (#948).
- [T170bt](T170bt.md): open native Team info player cards with Space (#950).
- [T170bu](T170bu.md): open native Team info country fixtures with Enter (#947).
- [T170bv](T170bv.md): open the coming fixture list from the native Desk (#962).
- [T170bw](T170bw.md): open native Tournament qualifying from the Desk (#967).
- [T170bx](T170bx.md): show native Tournament Finals groups and top scorers (#970).
- [T170by](T170by.md): show native Championship brackets and switch competition results (#966).
- [T170bz](T170bz.md): open committed native History from the Desk (#975).
- [T170ca](T170ca.md): produce verified native manager-name records (#979).
- [T170cb](T170cb.md): enable the native Desk manager-name editor (#981).
- [T170cc](T170cc.md): open saved goals and summaries from the native Desk (#985).
- [T170cd](T170cd.md): save native watched match summaries at full time (#987).
- [T170ce](T170ce.md): replay and save native watched goals (#995).
- [T170cg](T170cg.md): diagnose original Play actions that return before a round (#1020).
- [T170ch](T170ch.md): vendor upstream T140's sealed `play_action()` and the pre-Play ports (route.py, port/preplay.py) at `cf89f932` (#566).
- [T170ci](T170ci.md): `SeasonSession.press()`, one press of the Play action on the vendored `play_action` (#566).
- [T170cj](T170cj.md): the season proofs press by press: the oracle records non-round presses, the finals-news press from the retained original menu, the continuous 1992 run (#566, #1020).
- [T170f](T170f.md): the 1994/stage-5 season, press by press, against the original (milestone proof, #566).
- [T326](T326.md): commit the receipts of the two T170 season proofs (#566).
- [T327](T327.md): vendor upstream T143's native new game (`route.new_game`, the start-up and new-game ports) at `8255673f`; no activation (#509).
- [T328](T328.md): a native new career from S04: the vendored `route.new_game` in an engine worker, no E010 template (#509).
- [T329](T329.md): the native window by default: `python -m goal2.ui` opens `start_native`, its S01 asks for GOAL.DAT alone, the template is optional for the standalone friendly (#509).
- [T330](T330.md): vendor upstream T144's year rollover at `c6421600`: the season goes on through the crossing, old boundary saves are refused, the proofs end after the crossing (#509).
- [T331](T331.md): S15's *tournament* before a native managed match reads the round's live memory, and *match stats* before kick-off says there are none (#509, gap 4).
- [T332](T332.md): the standalone friendly on a native new game, no template: S02's F needs GOAL.DAT alone (#509, gap 3; owner 2026-12-11).
- [T333](T333.md): the template career leaves the new window: one native mode, S01/S02/S04/`__main__` read no template; the shared-screen template tests and the terminal loop stay, each with a follow-up (#509).
- [T334](T334.md): native careers carry the 22-place squad: the overlay beside the engine state, a new career starts at 22, S08's size control, the `.g2game` member (#1103, owner 2026-12-13; slice 1, filled places and the match are slice 2).
- [T335](T335.md): native 22-place squads, slice 2a: a filled extra place (checked against the made pool, repaired after a round, in the `.g2game`) reaches the held match as `extra_players` (#1103).
- [T336](T336.md): native 22-place squads, slice 2b: fill, replace and exchange the extra places on the native squad screen; the held match's snapshots take the engine's eleven-man bench; the match day passes the places (#1103).
- [T337](T337.md): native 22-place squads, slice 2c: the half-time and substitution screens list the selected extras after the twenty and an extra can be chosen as the incoming substitute (#1103, #1109).
- [T338](T338.md): native 22-place squads, slice 3: the assistant's request on a 22-place career also fills the two extra places (the original's strength scores, balanced across the lines), published with the twenty (#1103).
- [T339](T339.md): the T312 engine-side marking proof had never run (its PyPy child skipped on the test module's PySide6 requirement); the function moves to a Qt-free module and a static guard covers every PyPy-child target (#1059).
- [T340](T340.md): the portable ZIP's trim: no pygame-ce, QtWebEngine or QtPdf in the release ZIP (pygame-ce stays in a development build), the workers under `pypyw.exe`, checked by the package smoke (#1104).
- [T341](T341.md): native player rename (F2), slice 1: the original's own 1771:4859 run as the oracle on a private state, served by the worker, checked by the host and the campaign (`player-name`: only that name and the flag may differ) (#1103).
- [T342](T342.md): native player rename (F2), slice 2: F2 on the native squad screen opens the card's name line; Enter runs T341's original-F2 job and publishes `player-name`; a squad or pool player (#1103).
- [T343](T343.md): an extra squad place (filled, emptied, the assistant's) is a change to save: `NativeSaveOwner.unsaved` and the saves record the extras beside the revision and the capacity (milestone review #1117, MUST-FIX #1118).
- [T344](T344.md): the milestone review's four SHOULD findings: the `editor_text` evidence tag, the T339 guard reading every call site, `best_twenty.recommend` at 0 or 2 places, the `PROVENANCE.md` row for `port/preplay.py` (#1119-#1122).
- [T345](T345.md): four stale slow-suite expectations (`session.press()` since T303, the decisions' `marks` since T309, no PAUSED notice since T306) so both slow suites can run green (#1126).
- [T346](T346.md): the match-day wait in `test_native_match_day_t170at` gets a match's budget (600 s), not a screen's, so the slow suites' parallel load does not fail it (#1126).
- [T347](T347.md): the release ZIP drops Unicorn (`requirements-win64-development.txt`, `check_zip` refuses it); the new window and the season route run without it (#509).
- [T348](T348.md): docs: the v0.2 must-haves (#570, #571, F2 at the held bench) and the v0.3 web-app decision, GOAL.DAT fetched from the deployment, the repository clean (#1129, #1130).
- [T349](T349.md): the held pre-match screens name players from the held view's memory, so a rename of the squad or pool screen shows there (`HeldModel.goaldat`, #1133).
- [T350](T350.md): re-vendor the kit at upstream T145 (`Match.answer(names=)`, F2 rename at the held team menus); `match.py` and `port/prove.py` leave their overrides, only the README stays (#1129).
- [T351](T351.md): F2 at the held pre-match bench: `names` through the worker, the seam, the controller and the held model, the reply checked by the name arrays only (#1129, #1133).
- [T352](T352.md): F2 at the in-match team menus, the game layer: guards at the four stops, the driver's checked reply, names read from the stopped match's memory (#1129, #1133).
- [T353](T353.md): F2 at the in-match team menus, the screens: the name line on the pause, half-time, substitution and extra-time stops (#1129).
- [T354](T354.md): watching another country's match, host side: the fixture list's tick as a host-checked one-byte edit (`fixture-watch`), the real mark in `native_round_fixtures` (#570).
- [T355](T355.md): the route's watch question answered from the player's ticks (`WatchKeys`, opt-in by `open` with `watch`); the flow of a watched computer match and S11's toggle are the next task (#570).
- [T356](T356.md): the flow of a watched computer match (worker, owner, pitch, match day) and S11's tick for the native career
- [T357](T357.md): cancel or rearrange your own friendly on the fixture list (host op, check, campaign actions, S11 and the opponent picker)
- [T376](T376.md): a watched computer match plays through its substitutions (no notice without a managed side, as 0791:C5DC) and offers no bench (#1171).
- [T377](T377.md): the goal questions and the automatic action replay flag as the original (0791:0C65): asked only with the flag on, N skips all, save before the replay; the flag starts on and its line names the next press (#1173).
- [T378](T378.md): R gives the engine the original quick result (a pause answered with `quick`) and the native boards are quick-result boards with no man of the match (#1175).
- [T379](T379.md): native half time as the original: the board first, with the counters and bars the stopped match holds, then S15 and its players (#1178).
- [T380](T380.md): the player card status as 1771:42BC prints it: selected or on the bench in a match, nothing for a pool player (#1180).
- [T381](T381.md): match-day wording: the home side first on S16 and the review, stops in words, the bars drawn as 0791:006C, a kept Esc, names in the picker, S04 in lower case (#1182).
- [T382](T382.md): S11 and S12 colour roles as the original: the managed country white, its continent yellow, another continent cyan; a friendly magenta (#1183).
- [T383](T383.md): R on a watched match of two other countries reaches the engine as the original quick result (`Match.quick`, re-vendored from goal2-archaeology T148) (#1177).
- [T384](T384.md): the packaged smoke presses a key on the half-time board, so the hosted Package run passes again (#1186).
- [T385](T385.md): the review of T376 to T383: R reaches the engine without a pause in every match, Esc is retried only after a stop, Ins is stored at half time (#1189).
- [T386](T386.md): the v0.2 milestone review's first findings: a watched match asks its goal questions, half time under help, the friendly edit's check; the slow tests T377, T379 and T380 left behind (#1191 to #1194).
- [T387](T387.md): the 0.2.0 release notes, from the milestone's result: what a player gets, the known limits and the checks at `ef9c5904` (#1129).
- [T388](T388.md): the 0.2.0 playtest's defects: R passes the substitution offers, the fixture list says that your group's matches start ticked, the captain and taker pages name the man a player marks (#1201, #1202, #1203).
- [T389](T389.md): the 0.2.0 release notes made final at `eb4daf44`, and the runner list with the handheld (#1129).
- [T390](T390.md): what 0.2 left over: match waits that end on a hang and not on a slow machine, the 1 ms check of the old core, the bench order; the board's bars under the original's scale; the friendly edit's check of the pointers (#1199, #1205, #1038, #1189, #1197).
- [T391](T391.md): a computer that sleeps or is busy does not end a match: the engine's time limit counts work (goal2-archaeology T149, #565).
- [T392](T392.md): the web app's decisions (GOAL.DAT, host, speed, scope) and the engine measured in a real browser: identical results, a watched match in 12 minutes (#1130).
- [T393](T393.md): the web app's shell: the build of the folder to upload, GOAL.DAT from the host or the player, a new career up to the desk (#1130).
- [T394](T394.md): the faster engine, on the desktop and, with its compiled part, in the web app (goal2-archaeology T150, T151; #1130).
- [T395](T395.md): the web app's career screens: squad, tactics, fixtures, and saves kept in the browser in the desktop's file format (#1130).
- [T396](T396.md): the web app's match day: the pitch, the stops, the bench and the round's results, played by the desktop's own parts (#1130).
- [T397](T397.md): the web app's team during the match: the squad at the menu before it, tactics, positions and marks at its stops (#1130).
- [T398](T398.md): the web app's goal replays, saved goals and match sounds (#1130).
- [T399](T399.md): the web app's deployment to Cloudflare in one command (#1130).
- [T400](T400.md): the web app's bars keep every block apart at any window size (#1130).
- [T401](T401.md): after the match as the original: the board, the menu with exit, the summary question, the group's table; the boards of a computer match (#1220, #1221, #1222).
- [T402](T402.md): the banner and the round on the native results; PgUp, PgDn, Home and End on the long lists (#1225, #1228).
- [T403](T403.md): the level of difficulty, the bench's key line, whole letters, F2 and Space on the desk, the finals before they come (#1224, #1226, #1227, #1231, #1232).
- [T404](T404.md): the history of every country, from your own as in the original (#1230).
- [T405](T405.md): R, Shift+R and C at an ordinary pause, with the re-vendor of upstream T152 (#1223).
- [T406](T406.md): the fixture list shows the whole stage, with a line under your next match (#1229).
- [T410](T410.md): the original's own screens as sheets of cells for the window and the web app, and the desk on its sheet (#1241).
- [T411](T411.md): the web app leads to the desktop app: a link to the newest release (#1130, #1238).
- [T412](T412.md): the squad, a player's card and his tactics on the original's screen, in the window and the web app (#1241).
- [T413](T413.md): the bench, the captain, a taker and the order of a shoot-out on the original's screens (#1241).
- [T414](T414.md): team tactics, team info and a country's players on the original's screens, with the fitted names (#1241, #1235).
- [T415](T415.md): country selection on the original's screen, the name typed on the card (#1241).
- [T416](T416.md): the fixtures and the round's results on the original's screens (#1241, #1240).
- [T417](T417.md): the history of a country on the original's screen (#1241).
- [T418](T418.md): the tournament's tables and brackets on the original's screens (#1241).
- [T419](T419.md): the statistics of a match on the original's page, in both apps (#1241).
- [T420](T420.md): the match menu on the original's page, in both apps (#1241).
- [T421](T421.md): the original's band over the pitch, in both apps (#1241).
- [T422](T422.md): the news in the original's three papers, in both apps (#1241).
- [T423](T423.md): Shift+R steps a position back in both apps, the GOAL line before the replay question (#1237, #1239).
- [T424](T424.md): a new friendly opponent picked on the original's country page, in both apps (#1241, #1240).
- [T425](T425.md): the 0.3.0 release prepared: version, the ZIP's README and the draft notes (#1130).
- [T426](T426.md): the desktop's commentary has the career's names again (#1236).
- [T427](T427.md): four slow test modules read the redrawn screens (found by the full suite at the 0.3.0 candidate).
- [T428](T428.md): the table after a watched computer match is that match's own; the release workflow makes prereleases.
- [T429](T429.md): the milestone review's four findings (#1266 to #1269).
- [T430](T430.md): the web app plays the season's matches in Rust (goal2rust step 6).
- [T431](T431.md): the web app may carry the original's screens (owner), and a browser test that took an offer for a line to play on from.
- [T432](T432.md): the 0.3.0 notes cover the Rust engine and the review.
- [T433](T433.md): the results and news from before a watched computer match are shown (#1213).
- [T434](T434.md): the desktop's kick is heard, by the web app's rule (#1215).
- [T435](T435.md): the big clock at a stop is the original's, after R and in extra time (#1273).
- [T436](T436.md): the page before a round has the corner and the original's words (#673).
- [T437](T437.md): the window opens inside the screen, so a match's questions are seen (#1274).
- [T438](T438.md): the web app's loading screen shows its progress.
- [T439](T439.md): the clock at the end of a half: 45 without R too, and 15 at extra time's half time (#1283, #1286).
- [T440](T440.md): the test of the substitution notice's colours does not depend on the computer's speed.
