# Proposal: the original's own panels, with goal2's extras in the spare cells

[designed: proposal, 2026-12-26; the owner decides on the issue that links this page] Nothing here is built.

**The idea.** The original's screen is 80 x 25 cells, goal2's page 90 x 28. So each original screen fits at its own coordinates, and ten columns
and three rows are left for what goal2 adds. The titles, frames, dash leaders and background rules need no redrawing: they are packed text
panels in GOAL.EXE's data segment, which goal2 already ships in `goal2/engine/tables/ds.hex` (CLAUDE.md rule 14, the exception of 2026-10-31).
No new asset is needed. [confirmed: `panels.py` here draws them from that file; opengoal2 `src/pascal` names each panel and says where each
value is written]

```bash
python3 docs/design/ui-2026-11/proposal-original-panels/panels.py 649A 26F2 1296 1230 15A4
```

| | |
| --- | --- |
| Desk | ![The desk: original, now, proposal](desk.png) |
| Squad | ![The squad: original, now, proposal](squad.png) |
| Pitch | ![The pitch: original, now, proposal](pitch.png) |

The desk and squad mock-ups are pictures made from the vendored panels; their values are examples. The pitch is a patched copy of the web app.

## What stays as goal2 has it
22 places · unlimited or five substitutions · names that fit the country · left-side codes in lower case · the two or three key rows · the
capacity on the desk · the shirt colours in the country list · commentary beside the pitch · discs on the pitch · mouse · free save names.
