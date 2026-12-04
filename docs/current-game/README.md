# Playing the redesigned goal2 window

[designed: T262, #862] This manual follows `goal2/ui` at
[`55e437ef`](https://github.com/diegoami/goal2/tree/55e437ef8360e21affd80dc9e524915dbbaa3828).
The walkthrough starts with an empty data folder, creates Holland's career, plays a watched opening
friendly, makes a half-time change, then saves and reopens the career at the next fixture.

[derived: #862, 2026-12-04] The pin is from 2026-11-29. The slices #862 merged since then changed screens, among
them the key line on every screen (T299, T307, T311, T314), S08's card (T311) and S09's mark line (T309, T312), so a
screen this manual pictures may be later than its picture. Each slice's own captures are indexed in the review
gallery below, which shows the later state. A recapture of this manual is the owner's to schedule.

| Chapter | What it covers |
| --- | --- |
| [First start and management](flow.md) | Import, set up a manager, browse the team and save the career |
| [The watched match](match.md) | Results, match menu, captain, commentary, bench and saved summary |
| [Screen inventory](screen-inventory.md) | S01–S22, controls and capture coverage |
| [Capture method](capture-method.md) | The pinned route, reproducible commands and image hashes |

[derived: T204, T262] The [v0.1 manual](desktop-v0.1/README.md) records the shipped `goal2/desktop`
window. This chapter set documents the redesigned preview started with `python -m goal2.ui`.
The [Windows review gallery](../design/ui-2026-11/review-862/README.md) carries paired screen comparisons
and additional states at several scales.

[confirmed: T262 capture] Every image here is a grab of the rebuild's own window. The capture imports
verified data into a temporary folder and keeps the saved career and match record in that folder.
