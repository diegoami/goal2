# goal2's screens and flow, from the original (November 2026)

This is the design of goal2's interface, made before anything is rebuilt (design phase #524, task T157, issue
#526). It starts from the original: its flow screen by screen, as one uninterrupted sitting shows it
([playthrough](../../original-game/playthrough.md), run `T156-R1`), and the other chapters of
[docs/original-game](../../original-game/README.md). Today's window is used only in [section 4](#4-what-todays-window-keeps-changes-and-drops),
to say what it keeps, changes and drops. [designed: owner, 2026-11-02, #523, #524]

The design follows the original exactly: its **decisions, information, layout and keys**, in the same order.
It departs only where a DOS limit forced the original's way or where the owner hit a problem in the playtest
(#523), and each departure is tagged `[designed]` with its reason ([the rule](#3-rules-for-the-whole-ui)). The
look is the original's: its own palette and a blocky VGA-style font, on a modern, readable layout (superseded on
2026-11-08: the layout too is the original's grammar, §3, #666). It chooses no toolkit
and no technology; that is T158. [designed: owner, 2026-11-03, [owner decisions, 2026-11-03, #526](https://github.com/diegoami/goal2/issues/526#issuecomment-6590816260)]

**What to build, in one line** [designed: owner, 2026-11-08, #666; 2026-11-25, #862; 2026-11-27]: each screen as the
original's capture shows it (layout, information hierarchy, colour roles, key placement and order of play), drawn on
the 16 × 32 cell grid at 4:3, keeping this document's screen list, flow and keys and the owner's tagged departures. **The
mockups in section 2 are not the visual target**: they are the 2026-11-03 look, which #666 replaced. Where a mockup and
the original's capture differ, the capture wins; #862's after-captures in [review-862/](review-862/README.md) show
screens already redrawn.

**Since this design.** The owner's layout-grammar decisions of 2026-11-08 (#666) change how these screens are drawn,
and #862 (2026-11-25) orders the walkthrough-led redesign, which redraws them one slice at a time. The mockups below
predate both. Every source of the design, and which one wins, is indexed in [docs/design/README.md](../README.md).
[designed: owner, 2026-11-08, #666; 2026-11-25, #862]

Contents:
1. [The player's journey](#1-the-players-journey)
2. [Every screen](#2-every-screen), S01 to S22, each with its mockup
3. [Rules for the whole UI](#3-rules-for-the-whole-ui)
4. [What today's window keeps, changes and drops](#4-what-todays-window-keeps-changes-and-drops)
5. [The mapping of every original screen](#5-the-mapping-of-every-original-screen)
6. [Decisions (owner, 2026-11-03)](#6-decisions-owner-2026-11-03)

**The mockups** are static pages at desktop size (1440×900), written by
[mockups/build.py](mockups/build.py) into `mockups/*.html` with [mockups/style.css](mockups/style.css), and
rendered to `images/`. Their colours are read from the captures by [palette.py](palette.py) and their font is
vendored in [mockups/fonts/](mockups/fonts/PROVENANCE.md). They are pictures of the design, not app code. Their names, scores and fixtures are those
of run T156-R1 so that each can be read beside the capture it replaces; skill values and a few figures are
illustrative. Regenerate with `python3 docs/design/ui-2026-11/mockups/build.py --render <chrome binary>`.
[designed: T157]

**The mapping check.** [check_mapping.py](check_mapping.py) reads every classified screen of the
[screen inventory](../../original-game/screen-inventory.md) and every original image embedded in the chapters
(the playthrough's included), and checks that the table in [section 5](#5-the-mapping-of-every-original-screen)
maps each to a new screen or drops it with a reason. It also checks that every new screen has its section here
and an embedded mockup. `python3 docs/design/ui-2026-11/check_mapping.py` exits 0 only when nothing is missing.
[designed: T157]

Evidence notation is the original-game chapters' own: `T156-R1 step N` is a step of the uninterrupted run,
`E031 Cnn` a claim of the observed-claims register, `E015-r… state S` and `M244-… step S` other captures.
[designed] marks a choice of this design. [confirmed: docs/original-game/README.md]

## 1. The player's journey

From the first start to a played season, the player meets these screens in this order. Each step names the
original screen it replaces, from T156-R1 unless said otherwise. [designed: T157]

```mermaid
flowchart TD
  imp[S01 Import your data, first start only] --> start[S02 Start: continue, load or new]
  start -->|N new game| count[S03 How many managers]
  start -->|Enter continue, or Y and a save| desk
  count -->|Enter| country[S04 Country and manager's name]
  country -->|Enter, name, Enter| news[S05 Bulletin]
  news -->|Enter| desk[S06 Manager's desk]
  desk -->|team info| team[S07 Team info]
  desk -->|Space select squad| squad[S08 Squad and pool]
  squad -->|T| ptac[S09 Player tactics]
  desk -->|T| ttac[S10 Team tactics]
  desk -->|fixture list| fix[S11 Fixtures]
  desk -->|tournament| tour[S12 Tournament]
  desk -->|history| hist[S13 History]
  desk -->|F7 / F10 / F3 / F4| save[S21 Save, quit, load goal or summary]
  desk -->|F1| help[S22 Help]
  desk ==>|Enter play next game| round[S14 Round results]
  round ==>|Enter| menu[S15 Match menu]
  menu -->|players| bench[S19 Bench]
  menu ==>|Enter play| captain[S16 Choose captain]
  captain ==>|Enter or C| pitch[S17 Pitch]
  pitch -->|stops: goal, injury, set piece| stop[S18 Match stop]
  stop --> pitch
  stop -->|any key, your player injured| menu
  pitch -->|half time, full time| board[S20 Match board]
  board -->|Enter| menu
  menu ==>|exit after full time| board
  board ==>|Enter| news
  news ==>|Enter| desk
```

The thick arrows are the match day: *play next game* on the desk, then Enter through the round, the match menu
(*play*) and the captain to kick-off. Your own matches are watched; nothing asks whether to watch them unless the
original asks. [confirmed: T156-R1 steps 36–45, 262–266; designed: owner decision 1, #526]

| # | Original screen (capture) | Decision in the original | goal2 screen | Same decision? |
| --- | --- | --- | --- | --- |
| 0 | — | — | S01 Import | **goal2 adds it**: the data files are imported once, on the first start, because no original file ships with goal2 (CLAUDE.md rule 14; T153). |
| 1 | Title, load a saved game? (step 0) | Y load / N new | S02 Start | Same Y and N; **departs** [owner decision 4]: *Continue* (Enter) for the last save, and a list of saves by free names instead of typing a file name. |
| 2 | Load name (step 243) / file not found | which save; retry | S02 Start | Same, as a list; a save that fails says why, with Y try again / N back. |
| 3 | How many players (step 1), HANG ON A TICK (step 2) | 1–6 managers | S03 New game | Same, hot seat. **Departs** [owner decision 9]: one optional field for the starting year, the PC clock's year by default as the original takes it (NG-9). |
| 4 | Country browser (steps 3–5) | which country | S04 Country | Same, with the card and the list together. |
| 5 | Name entry (steps 6–10) | manager's name | S04 Country | Same, on the same screen, as in the original (an overlay of the browser). |
| 6 | Bulletins (steps 11–12) | read the news | S05 Bulletin | Same. |
| 7 | Hub (step 13) | what to do next | S06 Desk | Same six options, cursor on *team info* and same F-keys. **Changed** [designed: #862]: the opponent and fixture type/venue also appear on separate lines above *play next game* so the player can see what they are starting. |
| 8 | Squad and pool (steps 14–29) | who is in the twenty | S08 Squad | Same keys and the same two-Enter exchange. |
| 9 | Player tactics (step 30) | one player's tactics | S09 Player tactics | Same. |
| 10 | Team tactics (steps 33–34) | the team's tactics | S10 Team tactics | Same. |
| 11 | Round results so far (step 41) | — (read) | S14 Round | Same. |
| 12 | Match menu (step 42) | inspect, change, play | S15 Match menu | Same; *play* names what follows ("choose your captain"). |
| 13 | Captain card (steps 43–45) | the captain | S16 Captain | Same keys; **changed**: the screen says that kick-off waits for this choice (#523). |
| 14 | Pitch (steps 45–118) | speed, display, result, bench | S17 Pitch | Same keys; the pitch is in the main window. |
| 15 | Taker cards (steps 46, 56) | taker, or C | S16 (same stop, other title) | Same, including the timeout. |
| 16 | Substitution opportunity (step 67) | go to the bench | S18 Match stop | Same. |
| 17 | Bench (steps 74–81, 124–132) | substitutions | S19 Bench | Same keys; the bench says its mode (request or make now) and the step of the exchange. |
| 18 | Half-time / full-time board (steps 119, 192) | — (read) | S20 Board | Same. |
| 19 | Replay and save-goal questions (steps 175–178) | replay? save? name | S18 Match stop | Same three questions, in one box. |
| 20 | Full-time menu, exit (steps 193–198) | stats; exit | S15 Match menu | Same. |
| 21 | Save the summary? name (steps 198–199) | save? name | S20 Board, S21 name box | Same. |
| 22 | Bulletin (step 200), hub (step 201) | — | S05, S06 | Same. |
| 23 | Fixture list, tournament (steps 224–231) | which matches to watch; standings | S11, S12 | Same. |
| 24 | F7 save, F10 quit (steps 233–241) | name; quit? save? | S21 | Same. |
| 25 | Reload (steps 242–244) | which save | S02 | Same, as in rows 1–2. |
| 26 | F3 saved goal (steps 245–256) | which goal | S21 name box, S15, S17 | Same. |
| 27 | Round two: results, menu, captain C, R quick result (steps 262–313) | quick result | S14, S15, S16, S17, S20 | Same; R on the pitch, as in the original. |
| 28 | Group table, bulletin, hub (steps 316–318) | — | S12, S05, S06 | Same. |

**The key line** [designed: owner, 2026-12-03, #1060; T307]: a departure from the original's single flowing line.
The screen's own actions come first and the keys every screen shares (F1, Esc, the desk's F-keys, the arrows) sit on
the last row with the Enter plate. There is a cell between a key and its word and two between keys, keys grey and
words magenta (T299). Where the keys do not fit that way the line narrows the gaps, then joins each key to its word, and only
then drops the break [designed: T314], so a screen keeps its rows and, where it can, the layout: the break is the layout the
owner chose, the gaps only its dress. [designed: owner, 2026-12-03, #1060; T314] A screen's rarer action may open the last row
and share it with the shared keys. S19 does: its player's keys (F2, R, Shift+R, C, T) sit above, and the Enter action with its wording
([confirmed: t156-124-halftime-bench.png] the original prints `◄┘-take off this player` before `Esc-exit`) comes first on
the last row, with F1, the arrows and Esc after it, whatever the wording.
[designed: owner, 2026-12-03, #1060; T311] A screen with more keys than two rows hold takes a third, and its body gives a row up.
S08 does: the highlighted player's keys (R, Shift+R, C, T), the rarer actions (A, /, P, F2) and the shared keys each have a row, and
the card gives the row: its position frame has one value row, as the original's card has, so the card is 69 × 17
[confirmed: m244-squad.png]. No other screen has a third row. Each of S08's rows spreads its keys evenly across the page and the
Enter plate ends the last row at its right edge, as the original's own line runs to `Esc-exit` and §6 keeps the Enter hint at the
right. [measured: T208's density check, 2026-12-04] The idle screen's emptiest quarter is then 1.38 % (3.9 % before): under this
screen's 1.5 % floor (§2.2 of the [fidelity review](fidelity-review.md#22-half-the-ink-and-dead-regions), T211) and above the 1 %
that floor was set to catch. Recorded on #1060 for the owner.
[designed: owner, 2026-12-05, #1074] The floor applies to S08's unfiltered screens: with the pool search or the position
filter on (a GOAL2 addition, T177), a short list may leave the roster column under it (0.75–0.84 % measured), an honest
list in a passing state.

**Stencil titles.** [confirmed: fixtures-watch.png, m244-tournament-group-f.png, m244-history.png, team-tactics.png]
Several of the original's screens are named in large monoline outline letters, and they are a large part of its
personality at no cost in information: the titles sit where the screens already leave room. goal2 draws them as
line-art with `goal2/ui/stencil.py` — never the body font scaled up, as the corner block is drawn — and adds none
where the original has none [designed: owner, 2026-11-28, #674].

| Screen | The original's title, where it puts it | State |
| --- | --- | --- |
| S11 Fixtures | `Fixtures` at the top left, `and results` in cyan beneath it | T247 |
| S10 Team tactics | `Tactics` over the right-hand column | T250 |
| S12 Tournament | `RESULTS` at the top right; the competition's banner in outline letters beside the corner | T248, T297; the World Cup's banner on one line, T313 |
| S14 Round results | `RESULTS` at the top right; the competition's banner in outline letters beside the corner | T255, T298 |
| S15 Match menu | `bench` below the actions | T256 |
| S16 Penalty order | `Penalty Shoot-out` in light red beside the corner | T283 |
| S07 Read-only players | `Players` beside the corner and under the movement cue | T284 |
| S07 Read-only tactics | `Tactics` over the roster column, as S10 | T289 |
| S09 In-match individual tactics | `Players` beside the corner with a cyan tactics subtitle | T286 |
| S20 Quick result | `QUICK` over `RESULT` in the central panel | T287 |
| S20 Watched board | a small `MATCH` and amber `STATISTICS` below the bars; beside the corner in the rebuild | T288 |
| S19 Bench | `Players` in the top band with a cyan tactics subtitle | T259 |
| S13 History | `History` above the bottom right corner | T249 |
| S06 Desk | the competition's banner in outline letters | `European` over `Championship` beside the corner (T293) |

**The corner block.** [confirmed: title-load-prompt.png, t156-013-hub.png, country-select.png, fixtures-watch.png,
m244-tournament-group-f.png, m244-history.png, team-tactics.png, m244-squad.png] Every original screen carries the
same block at the top left: `(c) NE'93`, the lowercase box letters `goal` as line-art, `v.2`, in a dark-grey frame closed on
its right and at its foot [confirmed: title-load-prompt.png measured; designed: owner, 2026-12-02, #1035, T291]. The rebuild draws it with
`goal2/ui/corner_block.py` and gives it the title bar's row (`Screen.shows_title_bar = False`), so the body gains
that row. It is on **S01–S22** [designed: #673; T244, T245, T247–T249,
T251, T253–T260, T263–T269]. S21's floating prompts inherit the corner when their source has one.

A season goes on like rows 7–28: the desk, the round, the match, the news, the desk. At the year's end the
original shows the remaining results, winners and a new stage on the desk (E031 C54–C56, M244-G1E-06 steps
14–19): goal2 shows them on S14, S12 and S05 in the same order. [confirmed: T156-R1 steps 0–321; E031 C54–C56;
M244-G1E-06 steps 14–19]

**Multi-manager play.** With more than one manager, S04 repeats for each, and the desk gains *next player*,
which hands the desk to the next manager. [confirmed: E031 C16–C16b] The design keeps it: 1 to 6 managers, hot
seat, as the original. [owner decision 5, #526]

**The bot** (idle play, plan G-M5) is left out of this design; where it goes is decided later. [owner decision 6,
#526]

## 2. Every screen

Each screen lists its purpose, what it shows, its actions and keys, and the original screens it replaces (all of
them are in [section 5](#5-the-mapping-of-every-original-screen)). A key in **bold** is the original's own. Enter
does the highlighted choice; the right end of the bottom bar says what that is now, as the original's hint line
does ("◄┘-move player", "Hit ◄┘ to watch match").

### S01 Import your data

- **Purpose**: on the first start only, take the player's data files into goal2's data folder. **goal2 adds
  it** [designed: owner, 2026-11-02, T153].
- **Shows**: the files needed, what each is for, and for each the result of its check (found and verified,
  missing, wrong). What is wrong is said in plain words. The files include the original's GOAL.HLP, the help
  text that F1 shows (S22). [designed: owner, 2026-11-03, #526; the import itself changes in T153's code]
  [designed: owner, 2026-12-05, #1057; T319] GOAL.EXE, for the title music, is copied only when it is the registered
  build; another build, or none, refuses nothing, and its row says *another build: no title music*.
- **Layout**: the corner sits beside the first-start or re-import heading and instructions. The file
  checks, complete refusal and chosen path keep their own rows below, so the player can correct a
  refused folder on the same screen. [designed: #673, T268]
- **Actions**: *Choose folder…* (Enter), *Quit* (Esc).
- **Replaces**: no original screen. The DOS prompt before the game (`dos-shell`) is not a game screen and is
  dropped.

![S01 Import your data](images/s01-import.png)

### S02 Start

- **Purpose**: the title's question, *load a saved game?*, with the obvious answer first.
- **Shows**: *Continue* with the last save's country, manager, next match and time saved; the title's choices;
  the list of saved games with country, year and stage, next match and time.
- [confirmed: title-load-prompt.png, title-player-count.png, t156-243-load-name.png] The original's title page:
  - the corner, and the copyright at the top right in a dark-grey frame, with `(c)` and `1993` in cyan;
  - an empty gap;
  - full-width dark-grey rules banding the cyan tagline, an empty band and three credit bands (magenta labels and
    joins, grey names);
  - a cyan dotted prompt at the foot asking Y/N, which on Y asks for the save's name.

  [designed: owner, 2026-12-02, #1035; T292] goal2 draws that page:
  - *Continue* sits in the gap, with the friendly's F line and its GOAL2 ADDITION tag under it.
  - Y opens the named list over the gap, the tagline and the empty band; the credits stay.
  - A refused load shows its reason in the list's place, and the prompt asks to try again (Y/N), as the original's
    file-not-found prompt does.
- **Actions**: *Continue* (Enter; owner decision 4); **Y** the named list, where ↑↓ choose, **Y** or Enter load
  and Esc returns to the title; **N** new game; **F** standalone friendly; Esc quit. A save that cannot be opened
  says why on this screen, with **Y** try again and **N** back to the list.
- **Music**: [confirmed: goal2-archaeology #735 comment 7418240358] the original's title question plays its tune on
  the PC speaker until a key. [designed: owner, 2026-12-03 and 2026-12-05, #1057; T319] goal2 plays it from the
  player's own GOAL.EXE, as a square wave, the first time S02 shows in a window; any key but F9 stops it, and so does
  leaving S02. **F9** mutes or unmutes it (the original's match key `F9-♫` [confirmed: t156-045-kick-off.png]); muted,
  it keeps time silently, as the original's mute does, and the choice is kept across launches. Without a tune (no
  GOAL.EXE, another build, no audio output) the bar has no F9.
- **Replaces**: `title-load-prompt`, the load name (`m244-load-name`, `t156-243-load-name`) and
  `file-not-found-prompt`. [confirmed: T156-R1 steps 0, 242–244; E031 C11–C12; E015-r0008 state 10]
- **Departs** [designed: owner decisions 4 and 8, #526]: the title asks Y/N and then for a file name, pre-filled
  with the one save (step 243); goal2 offers *Continue* and lists the saves by the free names they were saved
  under. With no save, the screen offers only *New game*.

![S02 Start](images/s02-start.png)

### S03 New game: how many managers

- **Purpose**: the number of local managers, 1 to 6.
- **Shows**: the six numbers, the highlighted one chosen; one optional field, the starting year; then a busy line
  while the game is prepared. Managers play in turn (hot seat).
- **Actions**: **←→** number, **Enter** accept, Tab to the year field, Esc back to S02.
- [confirmed: title-player-count.png] The original asks the number on the title page: *How many players* and the
  six numbers in the tagline's band, with the credits kept. [designed: owner, 2026-12-02, #1035; T294] S03 draws
  the same page as S02 (`goal2/ui/title_page.py`). The question and numbers take the first band. The step's frame
  sits in the gap under the corner, with the step number on its rule, its explanation, the optional year and the
  message.
- [confirmed: title-player-count.png] The magenta browse and select cue sits at the foot.
  [designed: #679, T285] It uses the last body row above the key line. When the year field is
  active, the cue names typing and Tab so the player can see how to finish editing.
- **Departs** [designed: owner decision 9, #526]: the original takes the year from the PC clock without asking
  (NG-9). goal2 does the same by default, and the one optional field lets the player change it. Today's 1990/1992
  list goes.
- **Replaces**: `title-player-count`, `t156-002-hang-on-a-tick`. [confirmed: T156-R1 steps 1–3; E031 C12]

![S03 New game](images/s03-new-game.png)

### S04 Country and manager's name

- **Purpose**: choose the country, then type the manager's name.
- **Shows**: the country card as in the original: status, manager, world and continental ranking now and top,
  formation, skill, the level of difficulty, the team's skills and performance bars, team tactics and player
  defaults, characteristics with their words, average caps and age; the country list in groups of 16; the
  name line (14 characters at most) once a country is chosen. [designed: owner, 2026-11-28, #673/T251; confirmed:
  country-select.png] The corner block at the top left with the prompt and the level beside it, the card under the
  block and the country list down the right-hand side; the screen has no title bar. [designed: #679, T271]
  The magenta browse-and-select cue sits above the card. [designed: #679, T275] A one-line magenta Ins cue above
  the list explains the ranking switch while keeping all sixteen countries and the full name panel visible.
  Both cues clear during name entry.
- [confirmed: country-select.png; designed: owner, 2026-12-02, #862; T296] The card is S07's ruled panel (T295). A
  top rank the route has not decoded reads `?` in the ranking's three-cell columns.
- **Actions**: **↑↓** country, **←→** next group of 16, **PgUp** / **PgDn** a page, **Home** / **End** the ends [T402], **Ins** world or continental ranking, **Space** the
  country's players (the S08 card, read only), **Enter** choose, then **Enter** accept the name,
  **Esc** abort the name / back.
- **Replaces**: `country-select`, `country-select-name-entry`, `t156-005-country-holland`,
  `t156-006-name-entry`, `t156-010-name-typed`. [confirmed: T156-R1 steps 3–11; E031 C13–C15b]

![S04 Country and name](images/s04-country.png)

[designed: owner playtest, 2026-11-16, #754] Choosing a country makes the name field visibly active, changes the prompt
and heading to typing instructions, and shows Enter/Esc/Backspace hints. Clicking an already active name field focuses it;
it never starts the career. Esc restores country selection. This clarifies the original's modal name entry without
changing its 14-character limit or the game rules.

### S05 Bulletin

- **Purpose**: the news: a new manager, the groups, after each round, at the end of a stage.
- **Shows**: the Soccer Bulletin's three panels, page *n of m*.
- **Layout**: the corner is above the ruled spread and the blue paper is taller. Filler takes fewer rows so the
  projected stories remain visible. The rebuild's page count at the top right tells readers how many pages remain.
  The centred plate makes the any-key action visible. The short Enter label also fits in constrained windows.
  [designed: #673, #680, T269]
- **Actions**: **Enter** (any key) next page.
- **Replaces**: `bulletin`, `t156-011-bulletin-welcome`, `t156-012-bulletin-groups`,
  `t156-200-bulletin-after-match`, `t156-317-bulletin-round2`, `m244-elimination-bulletin`.
  [confirmed: T156-R1 steps 11–12, 200, 317; M244-G1E-06 step 18]

![S05 Bulletin](images/s05-bulletin.png)

### S06 Manager's desk

- **Purpose**: the hub. Everything starts and ends here.
- **Shows**: the manager (name, rating); the team and its rankings; the next opponents, their rankings and the
  kind of match (friendly away, qualifying home…); the managers; the six options; the twenty players with
  role codes, the eleven above the bench. Every action is on this page: nothing that the original's hub offers
  is behind another screen. [designed: owner, 2026-11-28, #673/T245; confirmed: t156-013-hub.png] The original's
  corner block is at the page's top left and the competition's banner at the top right above the squad column;
  the desk has no title bar. [confirmed: t156-013-hub.png] The banner is light-red line art, `European` over
  `Championship`, with the year and the yellow phase between the lines. The squad starts at the top, and the magenta
  cues sit low beside the options. [designed: owner, 2026-12-02, #1035; T293] The banner takes the corner's five
  rows above the left column, the only cells the options and additions leave at their accepted spacing. The cues
  sit under the squad, and the space below the managers stays for status messages (T274). The cues clear during
  name entry.
- [designed: owner playtest, T370] The native desk lists occupied extra squad places below the other reserves.
  The navigation cue uses two lines when the roster has more than twenty players.
- **Actions**: **↑↓** option, **Enter** open it; **Space** select squad and **F2** the manager's name, both without moving the cursor
  [confirmed: opengoal2 98663526, `main_menu_loop` 000E:7439; T403]; **T** team tactics; **F1** help,
  **F3** load a saved goal, **F4** load a saved summary, **F7** save, **F10** quit; *next player* with more
  than one manager.
- **Cursor**: starts on *team info*, as the original's (T156-R1 step 13). *play next game* is the last option;
  your own match is watched by default, and the desk has no watch control, because the original has none.
  [confirmed: T156-R1 steps 13, 36–42; owner decision 1, #526: today's *Watch match* button hid how to play]
- **Replaces**: `manager-menu`, `t156-013-hub`, `t156-201-hub-after-round1`, `t156-244-loaded-hub`,
  `t156-318-hub-round2`, `m244-holland-menu`, `m244-finals-stage-hub`. [confirmed: T156-R1 steps 13, 201,
  244, 318; M244-G1A-02 steps 2–11; E031 C17–C26]
- **Dropped**: F5 print screen, which the system's own screenshot replaces.

![S06 Manager's desk](images/s06-hub.png)

### S07 Team info

- **Purpose**: check out all the competitors.
- **Shows**: any country's card (the S04 card) and the country list, the next opponent marked.
  [designed: #862] Dashed rows keep the list easy to scan. Its frame names the active ranking and its last row shows the page range.
  [designed: #673, T253] The corner block and Team info title sit above the card and ranking list. Removing the
  three blank rows between the left-hand panels fits the complete card into 21 rows so a player can read all four
  performance bars alongside the tactics at the usual text size.
- [confirmed: m244-team-info-2030.png; designed: #679, T277] The top band shows magenta browse, Fixtures
  and exit hints, with a compact Ins cue above the country list. All sixteen countries and the card keep their rows.
- [confirmed: m244-team-info-players-2030.png] The read-only Players page has the corner, a Players stencil and
  a magenta movement hint above the card, with the country on the roster frame. [designed: #673, #674, #679,
  T284] The shared page uses this band in country selection and Match Menu as well, so players can recognize
  the same browsing controls. The full card and twenty roster rows fit together.
- [derived: team-tactics.png, m244-team-tactics.png; S10] The read-only Country Tactics page (T) has the corner at
  the top left and `Tactics` over the roster column. [designed: #673, #674, T289] It takes S10's identity, so players
  recognize a tactics page whether or not they can edit it. The eight lines and twenty players keep their rows.
- [confirmed: m244-team-info-2030.png] The card is one ruled panel, with the left half's headings at the left and
  the right half's at the right, leaders between a line's label and its value, and each bar joined to its label.
  [designed: owner, 2026-12-02, #862; T295] It keeps its 60 by 21 cells (halves of 33 and 26 with a rule between)
  and the eleven's role codes under the ranking.
- **Actions**: **arrows** country, **PgUp** / **PgDn** a page, **Home** / **End** the ends [T402], **Ins** ranking, **Space** that country's players (the S08 card, read
  only), **T** its tactics, **Enter** its fixtures, **Esc** desk.
- **Replaces**: `m244-team-info-2030`, `m244-team-info-players-2030`. [confirmed: M244-G4C-05 steps 2–6]

![S07 Team info](images/s07-team-info.png)

[designed: T170r/#745] The held-worker activation contract for S08–S10 and
S15–S16 is the [pre-match action inventory](prematch-actions.md).

### S08 Squad and pool

- **Purpose**: who is in the twenty, in what position.
- **Shows**: the player card (name, age, caps, goals, height, foot, performance, position and club position,
  cards, readiness; twelve skills, his tactics, five characteristics with their words); the twenty or the
  pool on the right. Once a pool player is picked, the Enter hint reads *put here*, as in the original
  (T156-R1 step 17).
  [designed: #862] Line-coloured names and a separate role column sit beside segmented skill bars.
  The pool frame shows its visible range and the card clears if a search has no results.
  [designed: #673, T264] The corner sits beside the tabs, filters and status. The status stays near the controls,
  and the move instructions at the foot leave the full player card and roster visible. [designed: #679, T279]
  The magenta browse cue uses the same lower space when idle, and the A/Ins cue sits beside the filters on Squad.
  [designed: #1060, T311, T315] The key line is three rows, each spread across the page; the row comes from the pick's
  instructions (a headline and one line), so the card keeps its 69 × 18.
- **Actions**: **↑↓** player, **PgUp** / **PgDn** a page, **Home** / **End** the ends [T402], **←→** squad / pool, **Enter** move player (Enter on a pool player,
  ← back, Enter on the player he replaces), **A** (or **Ins**) the assistant's recommended 20 [designed: owner playtest #766], **R** next position
  (Shift+R back), **C** club position, **T** his tactics, **F2** new name, **Esc** desk.
- **Replaces**: `m244-squad`, `m244-squad-next`, `m244-pool`, `m244-pool-next`, `m244-position-next`,
  `m244-position-club`, `t156-014-squad`, `t156-016-pool`, `t156-017-pool-put-here`, `t156-029-pool-pick-done`,
  `t156-202-card-recovered`, `t156-320-card-recovered-round2`. [confirmed: T156-R1 steps 14–29, 202, 320;
  M244-G1A-02 steps 3–9; M244-G1A-04 steps 4–6; E031 C27–C31; Shift+R: designed, owner, #423]

![S08 Squad and pool](images/s08-squad.png)

### S09 Player tactics

- **Purpose**: one player's own tactics: position, possession, passing, tackling, mark.
- **Shows**: the five lines and their values, **P** on a line set for this player; his skills and
  characteristics beside them.
  [designed: #862] Segmented skills at left and the editor above the traits at right follow the original card.
  The roster includes occupied extra squad places and highlights the player being edited.
  [designed: #673, T265] The corner sits beside the Player tactics frame. The selected player's position,
  club position and readiness sit below the name so a manager can check the player while editing tactics.
  [confirmed: squad-substitution-tactic.png] The in-match bench editor retains the Players stencil
  and cyan tactics subtitle. [designed: #674, T286] The selected player's frame sits to their right,
  keeping those details legible with five tactic lines and all twenty-two roster places in view.
  [designed: #679, T280] The magenta arrow and Enter cue sits below the editor so the roster keeps its rows.
  The cue hides while a native edit awaits confirmation.
  [confirmed: mark-named-opponent.png; 1771:3EF8, 49B8; T309] During a match the mark line starts at the match's own
  mark: with man-to-man marking the opponent the engine picked, by name, with his role on the line below; then
  **Protect zone P**, then the opposing outfield players.
  [measured: T312; confirmed: 1771:3EF8] Before a match too: over a held pre-match session the line starts at the
  engine's pick, which `S.MARKING` already holds at the pre-match stop, and Enter keeps the engine's cycle (the pick,
  **Protect zone P**, each opponent as `<name> P`, then the pick again, which the engine restores).
  [designed: owner playtest, T375] The held S08 card also names the selected player's assigned opponent. **M** opens
  S09 on that player's mark line. The held squad lists its selected extras and any vacant places.
  [designed: owner playtest, 2026-12-20] Where a card names the marked opponent (the held S08 card and the S19 bench
  card), it names him with his role code in brackets, as the squad strip prints it: `J Yusuf (S)`, `P Schmeichel (G) P`
  for a chosen one. S09's mark line keeps the name alone, with the role on the line below.
- **Actions**: **arrows** line, **Enter** alter, **Esc** back to the card. Reached by **T** from
  S08 and from the bench S19.
- **Replaces**: `m244-individual-tactics`, `m244-position-tactic-toggle`, `mark-protect-zone`,
  `mark-named-opponent`, `squad-substitution-tactic`, `t156-030-player-tactics`. [confirmed: T156-R1 step 30;
  M244-G1A-04 steps 7–12; E015-r0007 states 150, 165–166; E031 C33–C33d]

![S09 Player tactics](images/s09-player-tactics.png)

### S10 Team tactics

- **Purpose**: the team's eight lines: defence system, protection, offside, then the player defaults.
- **Shows**: each line and its current value, the formation, team skills, characteristics and squad.
  [designed: #862] The skill and performance bars show segments and the roster uses Squad's right-hand role rail.
  [designed: owner, 2026-11-28, #674/T250; confirmed: team-tactics.png, m244-team-tactics.png] `Tactics` in stencil
  line-art over the right-hand column, with the squad under it. The two original captures put the title there when
  the column is free and the players there when it is not; the rebuild always has the players, so the title takes
  the column's top three rows and the strip the rest.
  [designed: #673, T254] The corner block and match facts share the top of the left column. This keeps the
  opponent and substitution status visible during tactic changes and leaves room for every performance bar.
  [designed: #679, T273] The magenta movement cue sits below the editor so the squad keeps all twenty-two places.
  It clears while an edit awaits acknowledgement.
- **Actions**: **↑↓** line, **Enter** change, **Esc** desk.
- **Replaces**: `team-tactics`, `m244-team-tactics`, `t156-033-team-tactics`, `t156-034-team-tactic-changed`.
  [confirmed: T156-R1 steps 33–35; M244-G1A-02 step 11; E031 C07]

![S10 Team tactics](images/s10-team-tactics.png)

### S11 Fixtures

- **Purpose**: the coming round, and which other matches to watch.
- **Shows**: each fixture with its kind, **✓** on the matches to watch, and for the highlighted row what Enter
  will do: *Play next game on the desk* on your own match (this route starts it there), *Watch match: later* on
  another country's, *Cancel or rearrange: later* on your own friendly. [designed: T242] [designed: owner,
  2026-11-28, #673/#674/T247; confirmed: fixtures-watch.png] Under the corner block the screen is named
  **Fixtures** in the original's stencil line-art, with *and results* in cyan beneath it. The list's rule names
  the round. [designed: #679, T272, T276] The magenta scroll cue sits at the top right when the selection can
  move. Below it, the selected action's name and the Enter cue tell the player where to find details. Pressing
  Enter replaces the cue with the full explanation for that fixture.
- [designed: owner, 2026-12-26, #1229; confirmed: opengoal2 98663526, `choose_matches_to_watch` 000E:0000; T406] From the desk it lists every match
  still to come in the stage, as the original's does. A ruled line under your next match ends the coming round. A tick on a match of a later
  round is kept, and the match is shown when its round is played.
- **Actions**: **↑↓** scroll, **PgUp** / **PgDn** a page, **Home** / **End** the ends [T402], **Enter** the named action, **Esc** desk.
- **Replaces**: `fixtures-watch`, `fixtures-auto`, `m244-fixtures`, `m244-fixtures-watch`,
  `t156-224-fixture-list`. [confirmed: T156-R1 step 224; M244-G1A-03 steps 4–5; E031 C17–C18]

![S11 Fixtures](images/s11-fixtures.png)

### S12 Tournament

- **Purpose**: the groups, their tables and matches, the finals and the bracket.
- [confirmed: opengoal2 98663526, `show_updated_group_tables` 0791:E929; t156-316; T401] After a competitive match, yours or another you
  watched, it opens by itself on that match's group with the match counted, without the tabs, and any key goes on.
- **Shows**: the display (Qualifying, Finals, Championship) and the continent, as tabs; the group table
  (P W D L F A T) beside the group's matches; on Finals the top scorers; on Championship the bracket.
  [designed: owner, 2026-11-28, #673/#674/T248; confirmed: m244-tournament-group-f.png] The original's top band:
  the corner block at the top left, the competition's banner beside it, **RESULTS** in stencil line-art at the top
  right and the two frames below. The four teams and the group's twelve matches are one row
  each under their headings, as the original's are, not spread across the frame. [designed: #679, T278] The
  magenta group cue sits below the standings, with display and continent cues above their tabs.
  [confirmed: m244-world-qualifying-a.png, t156-230-tournament-championship.png; designed: owner, 2026-12-05, #1077;
  T321] On every display the tabs sit at the foot, as the original's buttons do: the display tabs on the right, the
  continent tabs on the left, each with its cue on the row above. The continent cue
  clears when native World Cup Finals disables those tabs.
  [confirmed: m244-world-qualifying-a.png, m244-world-finals-bracket.png; designed: T313, #674] A World Cup's banner
  is one line of line art, `World cup`, with the year above and the phase below, where a continental championship
  stacks two lines (T297): yellow on the qualifying display, in the banner's light red on the Championship bracket,
  which only the native route reaches. [designed] The title is three rows tall, all the corner's five rows leave.
  [confirmed: m244-world-finals-bracket.png, t156-230-tournament-championship.png; goal2-archaeology named/seg_1771_04.c,
  1771:5AC4; designed: owner, 2026-12-05, #1077; T320] The **Championship** display is the original's bracket screen:
  - a World Cup's band is six rows: the host (game `+0x36`, printed when the original has drawn one) and a dark-grey
    leader to the year on the first row, `World cup` four rows tall, `FINALS` in light red on the sixth;
  - a framed **TOP SCORERS** box with the bracket's three scorers stands where the other displays print `RESULTS`;
  - the bracket starts under the band (the World round labels on its first row, the sixteen teams under them);
  - the tabs at the foot (T321, as on every display); a World bracket has no continent tabs;
  - the key line is the original's one hint line: the cues above the tabs are hidden;
  - [designed: owner, 2026-12-06; T323] the World bracket has no Space (no continent to choose, as on World Finals), and
    the continental bracket sits at the original's rows, one lower as the World one does (t156-230's first team on row 7,
    the rebuild's on row 8).

  Qualifying and Finals keep the layout above, except the band. [confirmed: goal2-archaeology named/seg_1771_04.c, 1771:5AC4,
  drawn for every display; designed: owner, 2026-12-06, T322] In the native route every World Cup display has the six-row
  band with its host: `QUALIFYING` and Finals' `FINALS` in yellow on its sixth row. A continental competition keeps its
  two-line banner. [measured: T208's density check, 2026-12-06] The bracket has empty
  quarters as the original's has (7 of 16 tiles under 1.5 % on m244-world-finals-bracket.png and on the rebuild's).
- [confirmed: t156-229, t156-230; opengoal2 98663526, 1771:9028, 91CE, 937C; T403] Before the finals, **Finals** is the empty table of each group
  there will be, and **Championship** the bracket with its first places by name (`winner:group A`, `second:group B`).
- **Actions**: **↑↓** group, **Space** continent, **←→** display, **Esc** desk. Read only. [designed: T242]
  [confirmed: T170by, T111/T113 original keys, 1771:969C–96BD] In the native view **Ins** switches the saved
  competition after the first cycle. It keeps the selected display and names the competition it will open.
- **Replaces**: `m244-tournament-group-f`, `m244-tournament-group-g`, `m244-world-finals-bracket`,
  `m244-world-qualifying-a`, `m244-world-qualifying-b`, `m244-final-qualifying-table`,
  `t156-227-tournament-europe`, `t156-228-tournament-americas`, `t156-229-tournament-finals`,
  `t156-230-tournament-championship`, `t156-316-group-table`. [confirmed: T156-R1 steps 227–231, 316;
  M244-G1A-03 steps 8–9; M244-G4C-05 steps 9–11; M244-G1E-06 step 14]

![S12 Tournament](images/s12-tournament.png)

### S13 History

- **Purpose**: how the country has done over the seasons.
- **Shows**: runs of wins and defeats home, away and all, now and top; successes; results by season with
  the best place; top scorers and caps; the biggest wins and defeats. [designed: owner, 2026-11-28,
  #673/#674/T249; confirmed: m244-history.png] The original's page: the corner block at the top left, the stat
  panels beside it, the results across the page under them, the records box at the bottom left and **History** in
  stencil line-art at the bottom right, above the key line. One layout in every state: the page does not move as
  the career grows.
- **Actions**: **Enter** the list of the 128 countries, where **Enter** shows the history of any [confirmed: opengoal2 98663526,
  `country_list_screen(3)`; T404]; **Esc** back. Read only.
- **Replaces**: `m244-history`. [confirmed: M244-G1A-03 step 12]

![S13 History](images/s13-history.png)

### S14 Round results

- **Purpose**: the round's other results, arriving one by one, before and after your match.
- **Shows**: a centered cyan frame with yellow country names, aligned scores and magenta fixture types.
  The managed fixture is marked so it is easy to find. The results keep the full country and competition names.
  [derived: T156-R1 steps 41, 262–263; designed: #862]
  [designed: #673, #674, T255] The corner block and `RESULTS` stencil sit above the frame. The round number and
  playback pace share the top band, giving the player a clear view of the current round and the full results list.
- **Actions**: **Space** pauses or resumes arriving results and **←→** changes their pace. The rolling status
  shows the current pace. Once the results settle, the footer keeps the labelled **Enter** action for the match
  menu or the desk. **Enter** can also advance while the results are arriving. [designed: #862]
- **Replaces**: `round-playing`, `round-results`, `t156-041-round1-results`,
  `t156-262-round2-results-rolling`, `t156-263-round2-results`. [confirmed: T156-R1 steps 41, 262–263;
  E015-r0007 states 27, 52]

![S14 Round results](images/s14-round.png)

### S15 Match menu

- **Purpose**: before kick-off, at half time, at full time and before extra time: compare the sides, change
  yours, then play.
- **Shows**: the score, the kind of match, the location, the time (HALF TIME, FULL TIME, EXTRA TIME); both
  formations and elevens; the actions, with *play* highlighted first as in the original (step 42): each side's
  team tactics and players, tournament, match stats, and
  **play** (before and during) or **exit** (after the final whistle); automatic action replay ON/OFF.
- [derived: T156-R1 step 42; designed: #862] Each team's formation, lineup and actions share a frame. The opponent's
  actions are marked view-only. Shared actions stay between the teams, with the replay state below them.
- [derived: T156-R1 steps 42 and 133] Each formation has its own boxed readout above the lineup and refreshes with a
  confirmed change.
- [confirmed: match-menu.png, match-menu-halftime.png; designed: owner, 2026-12-06, #862; T324] The top band is the
  original's, drawn as S17's: the score frame beside the corner (each name run out with dashes in its kit colour,
  `versus` between them, each side's goals boxed on its row) and the frame of the kind of match touching it, the kind on
  its rule. That frame holds the location and the time, which the original prints under the band. The original's
  last three events and clock are S17's alone.
- [designed: #673, #674, T256] The corner and score share the top band. The outlined `bench` sits below the
  actions in the match and saved-goal menus. While the watch question is open it uses the stencil's two rows,
  giving the player room to read both answers while both elevens remain visible.
- [designed: #679, T281] The magenta navigation cue sits above the shared options and the Ins hint names the
  replay state below the lineups. Both cues clear during the watch question. Saved goals cue Play and Exit.
- **Actions**: **arrows** choose, **Enter** open; **Ins** action replay on/off. *play* names what follows:
  "choose your captain, then kick-off" before the match, "second half" at half time. [designed: #523, the owner
  did not know that kick-off waits for a captain]
- **The watch question.** When the original asks *watch this match? (Y/N)* (some fixtures; it never came for
  Holland's two matches in T156-R1), goal2 asks it over this menu with the same **Y**/**N**.
  [confirmed: E031 C35–C37; E015-r0007 state 28; T156-R1 steps 42, 264]
- **Replaces**: `match-menu`, `match-menu-halftime`, `match-menu-fulltime`, `match-watch-prompt`,
  `t156-042-match-menu`, `t156-048-menu-after-taker`, `t156-193-fulltime-menu`, `t156-264-round2-match-menu`,
  `t156-246-goal-replay-menu`, `m244-knockout-halftime`, `m244-extra-time-menu`, `m244-extra-time-halftime`.
  [confirmed: T156-R1 steps 42, 47–49, 193–198, 246, 264; M244-G4C-07 steps 40–50]

![S15 Match menu](images/s15-match-menu.png)

### S16 Choose a player: captain, taker, penalty order

- **Purpose**: the stops where the original waits for one of your players: the captain before kick-off, the
  corner or goal-kick taker during play, the penalty order before a shoot-out.
- **Shows**: a headline that says what the match waits for ("Choose your captain to kick off"); the
  highlighted player's card with segmented skill bars; the eleven, the highlight starting on the computer's
  pick as in the original (T156-R1 step 43). [derived: T156-R1 steps 43 and 56] The decision is framed
  above the card. The shoot-out shows the required numbered slots under the roster, using the players'
  line colours as slots fill. The roster stays browsable so earlier picks' cards can still be checked.
  [derived: M244-G4C-07 step 56 and M244-G4C-08 step 5; designed: #862]
  [designed: #673, T257] The corner and framed captain or taker prompt share the top band. The prompt keeps the
  match context and tells the player which selection lets play continue. [confirmed: M244-G4C-07 step 56] The
  order uses the red `Penalty Shoot-out` stencil beside the corner. [designed: #674, T283] Its height leaves
  room underneath for the required pick count and native confirmation or refusal, with the full card, roster
  and kick order visible.
- **In-body cues** [confirmed: T156-R1 steps 43 and 46; M244-G4C-07 step 56]: the magenta movement hint sits
  under the eleven for captain and taker. [designed: #679, T282] The order and undo cue sits at the foot of the
  card, just above the key line, so the controls are visible beside all eleven numbered kick slots. The cue
  clears when a choice is sent, including while a native decision is awaiting confirmation.
- **Actions**: **↑↓** player, **Enter** choose ("Captain: kick off"), **C** computer select; no key:
  the computer's pick stands after the original's wait (6–12 s for a taker in T156-R1). For the penalty
  order, **Esc** undoes a pick.
- **Why the headline**: the owner's playtest could not start the match because a captain was needed and
  nothing said so (#523). [designed: T157]
- **Replaces**: `captain-select`, `t156-043-captain`, `t156-044-captain-chosen`, `t156-265-round2-captain`,
  `t156-046-goal-kick-taker`, `t156-056-corner-taker`, `m244-shootout-order`, `m244-shootout-five-chosen`.
  [confirmed: T156-R1 steps 43–47, 56–58, 151–152, 265–266; M244-G4C-07 step 56; M244-G4C-08 step 5;
  E031 C38–C38b; reviewed F030]

![S16 Choose your captain](images/s16-captain.png)

### S17 Pitch

- **Purpose**: watch the match and intervene.
- **Shows**: the original's top band: the score box (the home side over *versus* over the away side, each name run out
  with dashes, each name in its side's kit colour, each side's goals boxed on its row), the frame of the kind
  of match with the last three events, and the big clock at the right, drawn as line-art: the minutes **left**, counting
  down, as the original's clock draws DS:831B (empty boxes before the first minute, 8 at a goal in minute 83, 15 at the
  extra-time half time) [confirmed: 0791:970C, decompiled/seg_0791_06.c; t156-045, t156-175; M244-G4C-07 step 50]; the pitch
  under it down to the key line, with the players marked in their kits (#583) and the ball; the commentary
  beside it, with what the bench or a key said and your side's colour at its foot. The speed's chevrons are in the key
  line, as the original prints them (`↔-speed»»»»»»`). [confirmed: t156-045-kick-off.png, t156-066-injury-and-booking.png;
  derived: t156-045, match-commentary.png and e031-shootout-start.png show the home name light red and the away name white
  whatever the kits; designed: #862] [designed: owner, 2026-12-03, #1054; T304] A departure: the names wear their kit
  colours, as the players and the commentary lines do (T303), so a side's name is recognised at a glance.
- [designed: #673, T258] The score, events and clock fit beside the corner. A player can still read the complete
  events in the commentary, and the field uses the same screen area. The corner stays in view during reading pause.
- [designed: #573, T261] The 2.32:1 field has penalty areas, goal areas and external goals, with a halfway line.
  A dark solid surround makes off-field activity easier to see. Kit-coloured outfield discs, square keepers and
  magenta officials distinguish the markers. Nearby free positions keep players visible when samples coincide.
- **Actions**: **↑↓** display (marks), **←→** speed, **R** result (quick result; it still stops at half time,
  injuries, extra time and the shoot-out), **Space** pauses and enlarges commentary; Space/Enter resumes [designed: owner #597], **F9** sound.
  During live play, **Esc** opens the paused bench and **Enter** requests a substitution for the next legal stoppage
  [designed: owner playtest, T372]. A replay shows *REPLAY* where *R result* is.
- [confirmed: match-commentary.png, `↑↓,Pgup,Pgdn,Home,End-view commentary` and `Esc-play`; designed: owner playtest,
  2026-12-03, #1058; T306] While reading, the commentary holds every line of the match, each in its side's colour
  (T305): **↑↓** a line, **PgUp**/**PgDn** a page, **Home** the first, **End** the newest, **Esc** plays on.
  [designed: owner playtest, T374] The expanded reader spans the right side from the score band to the keys.
  Each entry occupies one consecutive row and stays together when it is long.
- **Replaces**: `match-live`, `match-commentary`, `injury-event`, `t156-045-kick-off`,
  `t156-058-taker-timed-out`, `t156-066-injury-and-booking`, `t156-178-replay-playing`, `t156-247-goal-replay`,
  `t156-254-goal-replay-goal`, `t156-267-quick-hang-on`, `m244-shootout-first-goal`.
  [confirmed: T156-R1 steps 45–192, 247–255, 267; E031 C39–C40, C08; M244-G4C-08 step 19]
- **Departs** [designed: owner decision 2, #526]: the commentary is always beside the pitch rather than only
  after Space (on a DOS 640×400 screen they could not both fit); the pitch is part of the window, not a second
  window.

![S17 Pitch](images/s17-pitch.png)

### S18 Match stop

- **Purpose**: the questions and notices that stop the match: a goal (*action replay?*, *save this goal?*,
  its file name), *SUBSTITUTION OPPORTUNITY* when your player is injured, the other side's substitution, the
  penalty shoot-out.
- **Shows**: the stop on the key line at the foot of the screen, as the original does: a grey label with a magenta
  *press any key* for a notice, a cyan line with its Y/N answer for a question. The pitch and the top band stay
  in view with the pitch's corner block [designed: #673, T258]. The substitution notice blinks in its colours,
  so it is as prominent as the owner's playtest asked (#426).
  [confirmed: T156-R1 steps 67, 175; designed: owner, 2026-11-27, #862]
- **Actions**: **Y** / **N** for a question; any key for a notice (the substitution opportunity's key opens
  the match menu, as in the original); the file name as in S21.
- **Replaces**: `t156-067-substitution-opportunity`, `t156-149-opponent-substitution`,
  `t156-175-replay-prompt`, `t156-176-save-goal-prompt`, `t156-177-goal-file-name`,
  `t156-274-quick-substitution-opportunity`, `e031-shootout-start`, `m244-shootout-prompt`.
  [confirmed: T156-R1 steps 67–68, 149–150, 175–178, 274–275; E031 g1 step 3874; M244-G4C-07 step 55]

![S18 Match stop](images/s18-match-stop.png)

### S19 Bench

- **Purpose**: substitutions at legal stops, with the live squad and its player cards.
- **Shows**: the engine's eleven/bench and remaining budget, live red injury labels, and prominent on/off feedback.
- [derived: T156-R1 step 124] Separate boxes above the player card show the current substitution mode and budget.
  The roster keeps a visible rule between the starting XI and reserves at larger squad sizes.
- [designed: #673, #674, T259] The corner and `Players` stencil sit beside the stacked mode and budget. The cyan
  subtitle is shortened to `tactics & subs` so the request button and match context stay above the card. The
  feedback keeps all three rows for the longest refusal, and 22 places use the last roster row for the marker key.
- [designed: owner, 2026-11-27, #862; T240] At 22 places the two sections are named above their rows: *starting
  eleven* before the XI and *reserves* on the boundary rule, in the rows the dropped legend frees. Twenty places
  keeps the original's unlabelled roster. [confirmed: T156-R1 step 124] The Enter action and its wording sit on the
  key line, as the original's `◄┘-take off this player` does, not in a box of its own above it.
- [derived: T156-R1 step 124; designed: #862] The card shows discrete skill and characteristic blocks. Characteristic
  words sit beside the bar so they stay readable even when few blocks are filled.
- [designed: owner playtest, 2026-12-20] The card's mark row names the marked opponent with his role code in brackets
  (`J Yusuf (S)`), the ` P` of a chosen mark kept after it.
- **Actions**: **↑↓** player; **Enter** marks the first and completes the pair with the second selection. At a legal
  stop that sends one edit, waits for the engine, and shows the confirmed exchange immediately. Esc returns to
  the match menu; Play only continues. **R**, **C**, **T** retain supported tactical edits. [confirmed: opengoal2 98663526,
  `select_team_screen` 0791:E44F; T405] They work at an ordinary pause too, with or without a substitution due.
  [confirmed: t156-124-halftime-bench.png, T156-R1 step 124; designed: owner, 2026-12-05, #1078; T318] **F2** gives the
  player a new name in the card's name line, as S08's does (`rename_player`): the rebuild's own name for him, so it
  changes nothing the engine is sent; Enter gives it, Esc leaves it. Not bound on the refusal.
- [designed: owner playtest2026-11-05, #599] Ordinary in-play pauses cannot queue substitution pairs. This
  supersedes the earlier new-window request/cancel flow. Refusals stay usable at the stopped squad; reopening
  or continuing does not repeat a completed operation. Earlier engine queue behavior remains a reference API.
- [confirmed: original T156-R1 steps124–137] A half-time swap is visible in SELECT TEAM before Play.

![S19 Bench](images/s19-bench.png)

![S19 Bench, a refused pair](images/s19-bench-refused.png)

### S20 Match board

- **Purpose**: the statistics at half time and full time, and a saved match summary.
- **Shows**: the score and half-time score, scorers and minutes, man of the match; corners, free kicks,
  penalties, shots, on target, saves, fouls, bookings, red cards, possession, territory. After a quick result
  a QUICK RESULT banner stands in place of the statistics, as in the original.
- [designed: #673, T260] The corner and score share the top band. The statistics and all scorer names stay in
  view, with one row for the summary question at the foot even on the dense board.
- [confirmed: t156-270-quick-halftime.png and t156-310-quick-fulltime.png] The quick board uses two stacked
  magenta stencil words in a centered panel. [designed: #674, T287] The score and scorer lists stay in their
  board positions so players can scan them in either mode, even when the scorer lists use more rows.
- [confirmed: t156-119-halftime-board.png, t156-192-fulltime-board.png] The watched half-time board names itself
  with a small `MATCH` and `STATISTICS` line art, both in the card labels' brown, below the bars; at full time the
  man of the match takes that place. [designed: #674, T288] The rebuild draws the title beside the corner, in the
  rows where its full-time board shows the man of the match, because the dense scorer lists and the summary
  question leave no rows under the bars. Every counter, both bars and every scorer row stay in view. The extra-time,
  stop and pause boards carry the same title; the quick boards keep QUICK RESULT.
- **Actions**: **Enter** (hit any key) continue, **Esc** bench. After a watched match, *exit* asks
  *save the match summary?* (**Y**/**N**) and a name of the player's choosing (S21's box).
- [confirmed: opengoal2 98663526, `run_match` 0791:F1F6 and `pre_half_sequence` 0791:9A32; T401] The full-time board comes first, after **R**
  too. **Enter** and **Esc** open the match menu with *exit*; any other key goes on without it. A match of two other countries has both boards
  as well. [designed: T401] After R in such a match the half-time board opens no menu: the engine is past half time then, and its elevens would
  be later ones.
- **Replaces**: `t156-119-halftime-board`, `t156-192-fulltime-board`, `t156-270-quick-halftime`,
  `t156-310-quick-fulltime`, `match-summary-save-prompt`, `match-summary`, `t156-198-summary-prompt`,
  `t156-199-summary-file-name`. [confirmed: T156-R1 steps 118–119, 191–199, 270, 310–313; E015-r0007 states
  51, 207; E031 C24–C24b, C51]

![S20 Match board](images/s20-board.png)

### S21 Save, quit, load a goal or a summary

- **Purpose**: the name box and the yes/no questions of saving and quitting.
- **Shows**: over the current screen, the question and the proposed name (the last name used).
  [designed: #667; T216] The cell-aligned prompt sits at the foot of the main content, with a light 5% dim behind it;
  the game context remains readable and the frame grows upward for a long error, without shrinking or clipping text.
  [designed: #673, T266] The prompt follows the source screen's body height, keeping its corner in place.
  The standalone recording lists have a corner beside the list.
- **Actions**: **F7** save: type or accept the name, **Enter** save, **Esc** cancel. **F10** quit: *Are you
  sure you want to quit?* **Y**/**N**, then *Do you want to save this game?* **Y**/**N**. **F3** / **F4**: the
  saved goals or summaries, listed by name. **Enter** opens a goal in the saved-goal match menu or a summary on the match board.
- **Departs** [designed: owner decision 8, #526]: free names, shown in the lists, instead of the original's 8.3
  file names (SAVED.GL, G-1.HIL, S-1.SUM), which were a DOS limit.
- **Replaces**: `save-game-name-entry`, `save-game-prompt`, `quit-confirm`, `t156-233-save-name-prompt`,
  `t156-237-save-name-typed`, `t156-239-quit-confirm`, `t156-240-quit-save-prompt`,
  `t156-245-load-goal-prompt`. [confirmed: T156-R1 steps 233–241, 245–246; E031 C23–C26b; reviewed F030]

![S21 Save](images/s21-save-quit.png)

### S22 Help

- **Purpose**: the original's help, as its F1 opens it.
- **Shows**: the original's own help text, from the GOAL.HLP imported on the first start (S01), in the mockups'
  font. No capture of the original's help viewer exists yet, so the viewer's pages and keys in the mockup are
  illustrative until one is made. [designed: owner, 2026-11-03, #526]
- **Layout**: the corner, active-screen label and Close sit above the full-width viewer, so 80-column
  help lines fit and the player can see where Esc returns. The source screen remains dimmed at the edges.
  [designed: #673, T267]
- **Actions**: **F1** opens it, **Esc** closes it.
- **Replaces**: no captured screen. [confirmed: E031 C04–C04c; evidence gap: help viewer capture]

![S22 Help](images/s22-help.png)

## 3. Rules for the whole UI

**The rule.** Follow the original exactly. Depart only where a DOS limit forced the original's way, or where the
owner hit a problem in the playtest. Every departure is marked `[designed]` with its reason. Everything below, and
every screen in section 2, applies it. [designed: owner, 2026-11-03, [owner decisions, 2026-11-03, #526](https://github.com/diegoami/goal2/issues/526#issuecomment-6590816260)]

**Navigation.** [confirmed: T156-R1 steps 0–321]
- One screen at a time, as in the original. The manager's desk (S06) is the landing page and home: every action
  of the original's hub is on it, *play next game* included, and every management screen returns to it with
  Esc. There is no side bar of destinations, and no action hides behind another screen. [owner decision 1]
- The order of screens is the original's (section 1). goal2 adds only S01, the first-start import, because no
  original file ships with goal2 [designed: owner, 2026-11-02, T153; CLAUDE.md rule 14].
- **No title bar.** [confirmed: title-load-prompt.png, t156-013-hub.png, fixtures-watch.png, country-select.png]
  The original has none: every screen carries the corner block at the top left, names itself in outline letters
  where it has a title, and shows the competition's banner where that belongs (the desk, the tournament, the
  round). [designed: owner, 2026-11-28, #673/#674] So `Screen` hides its title bar and the body takes the row, as
  S02, S06, S04, S10, S11, S12 and S13 already do; the rest keep the bar until their own task, and section 2's
  corner-block list says which wait and why.

**The Enter hint.** The right end of the bottom bar says what Enter does on the highlighted choice now, as the
original's hint line does ("Hit ◄┘ to select option", "◄┘-move player", "Hit ◄┘ to watch match"). The cursor
starts where the original's does: *team info* on the desk, *play* on the match menu, the computer's pick on the
captain card. The hint is drawn as the original's highlight bar, light grey with black text. [confirmed: T156-R1
steps 13, 17, 42, 43, 224]

**Stops.** [designed: #523, the owner did not know that the match waited for a captain]
- Whenever the game waits for the player, the screen says what it waits for and which key answers it. A stop
  with a timeout (taker, captain, summary) says what happens with no key.
- No stop is silent and no stop hides in another window.

**The match.**
- Your own matches are watched by default, as in the original; no watch control is added. [owner decision 1]
- It is watched in the main window (S17), with the commentary always beside the pitch. [designed: owner
  decision 2] The questions and notices sit on the key line at the foot, as the original's, with the pitch in view
  (S18) [designed: owner, 2026-11-27, #862; it replaces "boxes over the pitch"]; half time and full time are the board
  (S20) and then the match menu (S15).
- Watch or quick result is the original's choice: the watch question where the original asks it (S15), and
  **R** on the pitch for a quick result. No other button. [confirmed: E031 C35, C08; T156-R1 step 267; owner
  decision 3]
- Speed, display and commentary keep the original's keys.

**The look.** [designed: owner, 2026-11-08, #666] **The original's layout grammar at 2×**: the original's palette, a
blocky font, one text size, rule-and-label frames, dash leaders, line-art titles and no dead regions, on the cell grid
below. The 2026-11-03 wording that follows ("on a modern layout", "Layout stays modern") is kept as the decision log and
is superseded where it says the layout is modern. [Earlier: owner, 2026-11-03, #526:
"try to mimic the color scheme of goal and try to have more of a retro feeling, maybe a blocky font is enough and
we can keep the rest"]
- ~~**Layout** stays modern~~ (superseded, #666): the screens, flow and keys of section 2 stay; their layout follows the
  original's capture.
- **Colours** are the original's own sixteen-colour palette, read from the captures by
  [palette.py](palette.py). Each colour keeps the meaning it has in the original:

  | Role | Colour | Read from (image, area x0, y0, x1, y1) | What the area shows |
  | --- | --- | --- | --- |
  | ground | `#000000` | t156-013-hub.png (0, 0, 640, 400) | the whole hub screen |
  | text, bright | `#ffffff` | t156-013-hub.png (20, 110, 100, 128) | the manager's name 'K Ees' |
  | text, normal | `#aaaaaa` | t156-224-fixture-list.png (430, 146, 520, 161) | 'qualifying' in the fixture list |
  | frame lines | `#aaaaaa` | t156-013-hub.png (505, 20, 509, 390) | the frame of the hub's squad strip |
  | frame lines, dark grey | `#555555` | t156-013-hub.png (0, 95, 10, 400) | the frames on the hub's left |
  | headings, cyan | `#00aaaa` | t156-224-fixture-list.png (140, 80, 240, 95) | 'and results' under the fixtures title |
  | card headings, red | `#aa0000` | t156-014-squad.png (8, 160, 60, 174) | 'skills' on the squad card |
  | card labels, brown | `#aa5500` | t156-014-squad.png (8, 177, 70, 190) | 'keeping' on the squad card |
  | key hints, magenta | `#aa00aa` | t156-013-hub.png (205, 270, 300, 305) | 'Use ↑↓ to find option' on the hub |
  | highlight bar | `#aaaaaa` | t156-013-hub.png (362, 103, 442, 127) | the highlighted 'team info' option |
  | values, yellow | `#ffff55` | t156-224-fixture-list.png (104, 130, 530, 370) | the team names of the fixture list |
  | title banner, light red | `#ff5555` | t156-013-hub.png (100, 5, 440, 90) | the 'European Championship' banner |
  | goalkeeper | `#00aa00` | t156-013-hub.png (510, 32, 520, 46) | V Breuklen's initial in the squad strip |
  | defence | `#ff5555` | t156-013-hub.png (510, 48, 520, 62) | Koeman's initial |
  | midfield | `#00aaaa` | t156-013-hub.png (510, 96, 520, 110) | Wouters's initial |
  | attack | `#ffff55` | t156-013-hub.png (510, 192, 520, 206) | Van Basten's initial |
  | bar, filled | `#aaaaaa` | t156-014-squad.png (80, 177, 270, 190) | the keeping bar |
  | bar, empty | `#aa00aa` | t156-014-squad.png (120, 241, 270, 254) | the marking bar's empty part |
  | pitch lines | `#aaaaaa` | t156-045-kick-off.png (18, 100, 22, 350) | the left touchline |
  | pitch surround | `#00aa00` | t156-045-kick-off.png (0, 80, 640, 100) | the band above the pitch |

  [confirmed: `python3 docs/design/ui-2026-11/palette.py` on the captures named in the table]
- Role codes and full roster names are coloured by line, as in the original: green goalkeeper, red defence,
  cyan midfield, yellow attack. This applies to squad, pool, bench and match-menu elevens, not only the role
  letter. [confirmed: goal2-archaeology F002 R011; t156-014-squad.png; the name-initial samples above]
  [designed: owner #637] Keep readable selected-row contrast and explicit injury feedback.
- [designed: owner, 2026-11-08, #611] Original screenshots are the visual acceptance baseline: compare rendered
  layout, colours, typography, table alignment, bars and prompts alongside the exercised keyboard flow.
  Readability polish preserves the original visual structure and the one 32 px text size that scales with the page;
  palette constants alone do not establish screen fidelity.
- On the pitch, and in the names of the scoreboard, S15 and S20, each side wears its kit as the original computes
  it at kick-off from the country's three colour bytes, the keepers in the second colour (`goal2/ui/kits.py`).
  [confirmed: 0791:1073; t156-045-kick-off.png, where Norway at home and Holland both have light red first, so
  Holland plays in white; #583: an earlier line here read that capture as "home light red, away white"]
- **Font**: "PxPlus IBM VGA 8x16" by VileR (The Ultimate Oldschool PC Font Pack v2.2, int10h.org), a blocky
  VGA-style font under CC BY-SA 4.0. It is vendored in [mockups/fonts/](mockups/fonts/PROVENANCE.md) with its
  licence and provenance. It is not the original game's font, and no byte of it comes from GOAL.EXE (CLAUDE.md
  rule 14).
- **The cell, the grid, the text and the page**: [designed: owner, 2026-11-08; #666, #667; [fidelity-review.md §3](fidelity-review.md#3-the-decisions-owner-2026-11-08)]
  - **The cell** is **16 × 32** pixels, twice the original's 8 × 16, and the page is a grid of **90 × 28** cells, 1440 × 896
    (`goal2/ui/theme.py`: `CELL_W`, `CELL_H`, `COLS`, `ROWS`, `PAGE`). The vendored font at a pixel size of 32 is exactly one
    cell: advance 16 and line height 32 [confirmed: measured 2026-11-09, `QFont` on the vendored PxPlus IBM VGA 8x16,
    offscreen Qt; 24 px gives 12 and 24, off the grid].
  - **One text size**, `theme.TEXT` = 32 px, on every screen: every glyph is one cell wide. A heading, a masthead, a brand or
    a number is drawn at that size too. Hierarchy is colour (the palette above), frame and position, never size; anything
    that must look large is **line-art** (#673–#675), not type scaled up. There is no heading size, no "big" and no "huge".
  - **4:3**: the page is presented as DOSBox shows the original, with a **1.2 vertical stretch**: vertical lengths scale by
    1.2 × s and horizontal ones by s, where s is the page's width over 1440, and the text is the same font taller and
    narrowed back by `QFont` stretch so that a glyph keeps its 16 px advance. A 90 × 28 page is 1440 × 1075, half a per cent
    short of an exact 4:3 1440 × 1080, so the page's rectangle is the largest 4:3 rectangle in the window, centred on black:
    the window letterboxes the remainder and never re-flows or stretches a cell unevenly. At 1440 × 1080 the scale is 1.
    (`goal2/desktop/fixed_page.py`, which also says why the page stays native widgets scaled by their lengths.)
  - **The frame** [designed: owner, 2026-11-08, #666, #670; T210; fidelity-review.md §3 and §2.4] A panel's frame is **a rule with its
    lowercase label sitting on it, the rule continuing as dashes to the panel's edge**, brown or red: `-rankings-----`,
    `-characteristics-` (the proposal draws it: [proposal/](proposal/README.md), `grid.py` `Screen.rule`). Panels touch and nest;
    there is no padding, no fill and no card, so the bordered box with its uppercase cyan heading (`#box`, `#boxHeading` in
    `theme.stylesheet`) goes screen by screen as the layout tasks reach it. It is `goal2/ui/frame.py`: `Frame` (the rule on top,
    `Frame.body` under it) and `FrameRule`, one row of cells drawn glyph by glyph at the cell (16 px across, one row down, at the
    page's scale and stretch), never a Qt border with the label drawn over it. The label is brown (`theme.CARD_LABEL`) or, for a
    heading panel, red (`theme.CARD_HEADING`); the leading dash and the dashes are the dark frame grey (`theme.FRAME_DARK`), as the
    proposal draws them [designed: T210]. A panel narrower than its label and a dash on each side is reported by
    `fixed_page.problems`, never clipped.
  - **Connected boundaries** [designed: owner playtest, 2026-11-16, #754; supersedes the top-rule-only treatment above]:
    panels now continue their labelled rule into thin vertical sides and a bottom rule, and player facts retain visible
    column dividers. The original country/name and half-time bench captures show these boundaries. They are line-art:
    no extra layout padding, smaller text, fill or cyan card headings. Table rows preserve the panel edge beneath them.
  - **The grid check** [designed: owner, 2026-11-08, #668; T210] Every edge of a panel is a whole number of cells.
    `goal2/ui/grid_check.py` walks a window's visible widgets and reports each rectangle whose x, y, width or height is not a
    multiple of the cell (to a pixel: a row is 38 pixels in a layout and 38.4 in the grid, and the few pixels the 4:3 page has
    over its 28 rows are taken up by the widget that stretches, never by the cell) and each card still drawn. A screen is on the
    grid when `grid_check.violations(window)` is empty. [designed: T215] Every screen now uses
    `goal2/tests/ui_assertions.py`'s unconditional fit/grid/room checks. Both transitional pending modules and their
    exemptions are removed. `test_ui_grid_t210.PendingGrid.test_grid_pending_is_empty` and
    `test_ui_cell_t209.PendingReflow.test_pending_reflow_is_empty` retain the landing gates and require those modules
    to remain absent, on every branch. The full screenshot journey and career walk check every reached screen.

  - **A screen on the grid** [designed: owner, 2026-11-09, #667; T211] The desk (S06) and the squad (S08) are the first screens laid out
    on the cell, and what they use is the way the others follow (T211b, T212–T214); [designed: T211b] the country, team info and fixtures
    screens (S04, S07, S11) are the second group, with `goal2/ui/country_parts.py` for the country card's panels and `CellTableRow` for a list;
    [designed: T212] the selection screens (S16 captain and taker, S17 pitch and its saved variant, S19 bench) are the third: S16 and S19 are the squad's card (`GridCard`) and a strip beside it, S19's
    twenty with rows to spare so that a name followed by a live injury takes two (`WrapStrip`), and S17 is the score, the pitch (64 × 18 cells, its drawing untouched: T179) with the commentary in a frame at its right, the stop box (S18) over it in whole cells. A screen sets `GRID = True` (`goal2/ui/screen.py`)
    and places its panels **by cell** (`goal2/ui/cells.py`): `Cells` puts a child at a column and a row for so many columns and rows,
    `CellLabel` is a line of text one row high whose size is its characters' cells, not the font's line box (a platform's font may
    round the advance or add a pixel to a line: a measured Windows runner did), `CellPara` is a paragraph wrapped at the cells its
    width holds. The page is a fixed 90 × 28 whatever the window, so nothing is measured from the text. A row is the rounded cell (38
    pixels at scale 1), so nested panels add up with no rounding and the 4:3 page's few spare pixels fall under the last row. The
    title is one row; a key of the bottom bar is its caption and its word joined (`F1help`: no key cap box) in rows of cells a cell
    apart, never fewer than two rows, so the page does not move when the Enter hint changes; an option is a box of two rows (the
    original's, its border one pixel at the edge of the box) or a line of one. The panels are `Frame`s, or `FrameRule` and a value
    under it for a fact; the desk's strip and the squad's card are `goal2/ui/cell_parts.py`. A screen that does not set `GRID` keeps its
    old layout until it is reflowed, and the flag goes when the last one is.
  - **This supersedes the owner's #598** (24 px normal text, 32 px headings and names, 48 and 64 px titles) in the direction
    it went: the text is larger again, and the headings are gone. #598's other rules stay: keyboard actions wrap as whole
    items, and rows and card columns reserve room for the lettering. The approved screens, flow and keys (#526) are not
    reopened. A screen that does not fit its page at this size is a layout defect to fix in the layout
    (`fixed_page.problems` finds it), never by shrinking, clipping or dropping text.
- [designed: owner, 2026-11-08; #666] Why the built window does not yet read as GOAL2, with
  measurements taken from it, is [fidelity-review.md](fidelity-review.md). A **drawn proposal** for the whole look — the cell, one
  text size, the rule-and-label frame, dash leaders, bars of cells, line-art titles and the
  4:3 presentation — is in [proposal/](proposal/README.md), six screens beside their captures
  and the window as built. It changes how the screens are drawn, never what they show.
- Names, numbers and role codes are never abbreviated beyond the original's own forms.
- Every colour pairs with text or a symbol, so nothing depends on colour alone.

**The keyboard.**
- Every original key works where the original has it: arrows, Enter, Esc, Space, Ins, Y/N, C, R, T, F1–F4,
  F7, F9, F10, Shift+R (#423).
- goal2 adds only Enter on *Continue* (S02, owner decision 4) and Tab to the optional starting year (S03, owner
  decision 9), and for the extras of decision 18, **F** on S02 (the standalone friendly) and **/** and **P** on S08
  (the pool's search and position filter) [designed: T177]. No added key changes an original key's meaning.
- Every key of a screen is on its bottom bar, as the original's bottom line lists them.
- The mouse does what the keys do: every option, row and button can be clicked. [designed: owner, 2026-11-03,
  #526]

## 4. What today's window keeps, changes and drops

Today's window is the default route a player gets from the portable build: the import dialog, the Launch
window, then the core route's main window (`goal2/desktop/core_window.py`), with the pitch in a separate pygame
window. [confirmed: goal2/desktop/__main__.py:79–134; goal2/desktop/window.py:556–561]

| Today's screen | Keeps | Changes | Drops |
| --- | --- | --- | --- |
| Import dialog (`data_setup.py`) | the check and the copy, the plain-words errors | becomes S01, with each file's check on screen | — |
| Launch: *Return to your country* (`launch.py`) | the saved career summary, Resume, retry | becomes S02: *Continue*, the saves as a list, the title's Y/N | the path field ("Open another save") |
| Launch: *Choose your country* | the 128 countries, the card | becomes S04: groups of 16, Ins, Space players, the name on the same screen | the 1990/1992 start-year list, replaced by S03's optional year field (owner decision 9) |
| Launch: *Review before starting* | the manager name (14 characters) | the name moves into S04 | the review page |
| Launch: bulletins | the three-column bulletin | becomes S05 | — |
| Main window: top bar | country, manager, year and stage, next match | as in section 3 | — |
| Main window: side bar (Country, Team, Pool, Fixtures & match, Save; Ctrl+1–5) and *SHOW MATCH (F8)* | — | the desk's six options take its place | the side bar, Ctrl+1–5, F8 |
| Main window: status line | — | each screen says what it waits for itself | the status line |
| Country (the desk) | the desk's panels and its six options; history | becomes S06, the landing page with all six actions on it (*play next game* included) and the cursor on *team info*; history becomes S13 | — |
| Team: card, own tactics, team tactics | the card, R / Shift+R / C, T, F2 | becomes S08, S09, S10 | — |
| Pool: card, compare, suggest | the pool card; the exchange | joins S08 (←→ squad / pool), the exchange shown before it is made | *Compare* as a separate view; *Suggest* becomes Ins (the assistant's 20) |
| Fixtures & match: fixture list, tournament | the boards | become S11 and S12, reached from the desk | — |
| Round pages (*Next > (Enter)*) | the order of the pages | become S14, S20, S12, S05 | the generic page titles |
| Captain view with *Watch this match* toggle | the eleven, the suggested captain, Enter, C | becomes S16, which says the match waits for it; C bound | the Watch toggle: own matches are watched, the original's watch question and R remain (owner decisions 1, 3) |
| Pre-match team (bench, pre-match) | the swap | joins S15's *players* and S19 | — |
| Pitch window (pygame) | its keys | moves into the main window as S17 | the second window, its fixed caption |
| Substitution notice, action replay, takers, shoot-out order | the questions and their keys | become S18 and S16 | — |
| Half time / bench | substitutions left, *make substitutions now* | becomes S19 and S20 | — |
| Match summary | the board, the save question | becomes S20 with S21's name box; N bound | — |
| Save page (path, Save F7) | F7 | becomes S21's name box, with F10 quit | the path field |

## 5. The mapping of every original screen

Every classified screen of the [screen inventory](../../original-game/screen-inventory.md) and every original
image embedded in the chapters is in one row: the new screen that replaces it, or *dropped* with the reason.
`check_mapping.py` checks this table. [designed: T157]

<!-- mapping:start -->
| New screen | Original screens it replaces | Note |
| --- | --- | --- |
| S01 | — | goal2 adds it: the first-start import (T153) |
| S02 | `title-load-prompt`, `m244-load-name`, `t156-243-load-name`, `file-not-found-prompt` | title, load, error |
| S03 | `title-player-count`, `t156-002-hang-on-a-tick` | managers, busy |
| S04 | `country-select`, `country-select-name-entry`, `t156-005-country-holland`, `t156-006-name-entry`, `t156-010-name-typed` | country, name |
| S05 | `bulletin`, `t156-011-bulletin-welcome`, `t156-012-bulletin-groups`, `t156-200-bulletin-after-match`, `t156-317-bulletin-round2`, `m244-elimination-bulletin` | news |
| S06 | `manager-menu`, `t156-013-hub`, `t156-201-hub-after-round1`, `t156-244-loaded-hub`, `t156-318-hub-round2`, `m244-holland-menu`, `m244-finals-stage-hub` | hub |
| S07 | `m244-team-info-2030`, `m244-team-info-players-2030` | competitors |
| S08 | `m244-squad`, `m244-squad-next`, `m244-pool`, `m244-pool-next`, `m244-position-next`, `m244-position-club`, `t156-014-squad`, `t156-016-pool`, `t156-017-pool-put-here`, `t156-029-pool-pick-done`, `t156-202-card-recovered`, `t156-320-card-recovered-round2` | squad, pool |
| S09 | `m244-individual-tactics`, `m244-position-tactic-toggle`, `mark-protect-zone`, `mark-named-opponent`, `squad-substitution-tactic`, `t156-030-player-tactics` | player tactics |
| S10 | `team-tactics`, `m244-team-tactics`, `t156-033-team-tactics`, `t156-034-team-tactic-changed` | team tactics |
| S11 | `fixtures-watch`, `fixtures-auto`, `m244-fixtures`, `m244-fixtures-watch`, `t156-224-fixture-list` | fixtures |
| S12 | `m244-tournament-group-f`, `m244-tournament-group-g`, `m244-world-finals-bracket`, `m244-world-qualifying-a`, `m244-world-qualifying-b`, `m244-final-qualifying-table`, `t156-227-tournament-europe`, `t156-228-tournament-americas`, `t156-229-tournament-finals`, `t156-230-tournament-championship`, `t156-316-group-table` | tournament |
| S13 | `m244-history` | history |
| S14 | `round-playing`, `round-results`, `t156-041-round1-results`, `t156-262-round2-results-rolling`, `t156-263-round2-results` | round |
| S15 | `match-menu`, `match-menu-halftime`, `match-menu-fulltime`, `match-watch-prompt`, `t156-042-match-menu`, `t156-048-menu-after-taker`, `t156-193-fulltime-menu`, `t156-264-round2-match-menu`, `t156-246-goal-replay-menu`, `m244-knockout-halftime`, `m244-extra-time-menu`, `m244-extra-time-halftime` | match menu |
| S16 | `captain-select`, `t156-043-captain`, `t156-044-captain-chosen`, `t156-265-round2-captain`, `t156-046-goal-kick-taker`, `t156-056-corner-taker`, `m244-shootout-order`, `m244-shootout-five-chosen` | captain, takers, order |
| S17 | `match-live`, `match-commentary`, `injury-event`, `t156-045-kick-off`, `t156-058-taker-timed-out`, `t156-066-injury-and-booking`, `t156-178-replay-playing`, `t156-247-goal-replay`, `t156-254-goal-replay-goal`, `t156-267-quick-hang-on`, `m244-shootout-first-goal` | pitch |
| S18 | `t156-067-substitution-opportunity`, `t156-149-opponent-substitution`, `t156-175-replay-prompt`, `t156-176-save-goal-prompt`, `t156-177-goal-file-name`, `t156-274-quick-substitution-opportunity`, `e031-shootout-start`, `m244-shootout-prompt` | stops |
| S19 | `squad-substitution-take-off`, `squad-substitution-put-on`, `squad-substitution-illegal`, `t156-074-bench-requested`, `t156-080-bench-request-cancelled`, `t156-124-halftime-bench`, `t156-132-substitution-made`, `t156-279-quick-bench`, `t156-301-quick-substitution-made` | bench |
| S20 | `t156-119-halftime-board`, `t156-192-fulltime-board`, `t156-270-quick-halftime`, `t156-310-quick-fulltime`, `match-summary-save-prompt`, `match-summary`, `t156-198-summary-prompt`, `t156-199-summary-file-name` | boards, summary |
| S21 | `save-game-name-entry`, `save-game-prompt`, `quit-confirm`, `t156-233-save-name-prompt`, `t156-237-save-name-typed`, `t156-239-quit-confirm`, `t156-240-quit-save-prompt`, `t156-245-load-goal-prompt` | save, quit, load goal |
| S22 | — | goal2 adds it in place of the original's help viewer, of which no capture exists |
| dropped | `dos-shell` | The emulator's DOS prompt before GOAL2 starts: not a game screen; goal2 starts on S01 or S02 |
<!-- mapping:end -->

## 6. Decisions (owner, 2026-11-03)

The owner answered the design's nine questions on #526 ([owner decisions, 2026-11-03, #526](https://github.com/diegoami/goal2/issues/526#issuecomment-6590816260)); this design applies them.

1. **The desk** is the original's landing page with every action visible, *play next game* included; own matches
   are watched by default; no watch control the original lacks; the cursor starts where the original's does.
2. **The pitch** is in the main window, with the commentary always beside it.
3. **Watch or quick result** as the original: its question where it asks one, R on the pitch, no extra button.
4. **Load:** *Continue* plus a list of saves, in place of typing a file name.
5. **Managers:** 1 to 6, hot seat, as the original.
6. **Autopilot:** decided later; left out of this design.
7. **The look:** modern and readable, with the original's layout, colour meanings and role codes. Revised the
   same day (below), and again on 2026-11-08 (#666: the original's layout grammar at 2×, §3).
8. **Save names:** free names, shown in the save list, not the 8.3 names.
9. **The start year:** the PC clock's year by default, as the original (NG-9), changeable in one optional field.

**Approval, 2026-11-03** (the owner, on #526: "let us keep the design"), with three changes this design applies:

10. **Mouse support** stays, as the owner's decision.
11. **GOAL.HLP** joins the first-start import (S01), and F1 shows the original's help from it (S22). The change to
    the import is made in T153's code, in a separate PR.
12. **The look:** the original's colour scheme and a retro feel. The mockups use the original's palette, read from
    the captures, and a blocky VGA-style font (PxPlus IBM VGA 8x16, CC BY-SA 4.0). The layout and everything else
    stay ([the look](#3-rules-for-the-whole-ui)). The layout part was superseded on 2026-11-08 (#666): the layout too
    follows the original.

**Owner decisions, 2026-11-03** (on T162's questions, #536: "do as proposed"):

13. **S22's text box** fills most of the screen, not the mockup's nine lines: the original's help is a long text.
    Made in T163.
14. **Adding GOAL.HLP later**: the desk (S06) gets a *re-import data* entry, which opens S01 over the imported
    folder. Made in T164. Until then, F1's message names the re-import command.

**Owner decisions, 2026-11-03** (on gaps that T163 and T165 found):

15. **S05 waits for the original's news.** Until Track B ports it (U2, #509), a new career goes from S04 to the
    home screen. goal2 writes no bulletin of its own. [confirmed: T170au, T170aw] The explicit native match-day
    route can show verified post-round pages. The opening route still goes straight to the desk.
16. **Ins (the assistant's 20)** was initially deferred until the original assistant (`0791:DC7E`) was ported.
    [designed: owner, 2026-11-05, #509/#594] This is required within m3: upstream T125 ports the assistant
    and its refusal closure. [designed: owner fast-track, 2026-11-17] T183a/b/c restore the explicit
    asynchronous action for supported current opening careers before full T170 activation, using
    proven current metadata, never the stale halftime flags. Full T183 still requires T170's later
    native contexts and all original refusal/UI acceptance. There is no Unicorn fallback or stand-in rule.

**Owner decisions, 2026-11-03** (on the main session's gap audit, #509):

17. **The ZIP keeps today's window as its default until the Python route plays a whole season (T170).** T169
    adds the new window beside it, for the playtest. No build plays less than the one before it.
18. **Four of today's extras stay**, though the original lacks them. Each is marked `[designed]` where it departs:
    - **Pool search and filter on S08:** by name, accent-insensitive, and by position.
    - **A standalone friendly** between any two countries, outside a career, from S02.
    - **Renaming the manager** after the career started, from the desk.
    - **A new career from inside a game**, from the desk, with the unsaved-progress question first.

**Owner decision, 2026-11-03** (on T166's pitch, #573): "it should look like the original but one thing that can
change is using overlapping characters in a small resolution pitch. I am ok on having circles with a letter inside
which do no overlap, a championship manager look, but otherwise try to mimic the original as much as possible,
with some modification for the sake of the UX."

19. **S17's players are discs with the role letter inside**, in the side's colour, sized so that neighbouring
    players never overlap (a Championship Manager look). Everything else on the pitch mimics the original:
    proportions, goal and penalty areas, surround, the officials, the keepers, the header. A departure is made
    only for the UX, and is marked `[designed]` with its reason.
    **Scheduled after the first playable version** (owner, 2026-11-03: "the look of the players is fine, an
    improvment with disk is post playable"). T179 (#573) is `post-playable`.

[designed: owner playtest #598, 2026-11-05; the 24 px baseline is superseded by the 32 px text of §3, T209] At the 24px baseline the fixture window showed fourteen
rows; on the 16 × 32 grid (T211b) it shows sixteen, as the original's list does (`fixtures-watch.png`); arrows still reach the complete list. Recent commentary keeps whole wrapped entries within its
panel, with more room in the reading view. No engine event is removed from the transcript or recording.

The owner-requested [manual-to-build fidelity audit](manual-fidelity.md) maps each manual section and S01–S22 action to source, exercised evidence, explicit differences and outstanding acceptance.

[designed: owner playtest, 2026-11-16, #754] S19's twenty names stay on uniform one-row baselines. The name, two status
cells and right-aligned original position code are separate columns. `I` means injured, `*` the first marked player,
`^` put on and `v` taken off; the legend and selected player's complete injury description retain those meanings.
The XI/bench separator remains a line and every row keeps its original click index, regardless of injury count.
