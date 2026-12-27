"""S20 Match board: the statistics at half time, before extra time and at full time.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11 S20 and its mockup s20-board.html; T167, #541]
[confirmed: T156-R1 steps 118-119, 191-192, 270, 310; t156-119-halftime-board.png, t156-192-fulltime-board.png,
t156-270-quick-halftime.png, t156-310-quick-fulltime.png]

[designed: T181, #575; confirmed: T156-R1 198–199] At watched full time the board asks whether to save its summary;
Y opens S21 for a name, N continues. F4 later shows that frozen board, including its stored names and kits.

Everything shown is what the bridge's events and outcome give (`board`); nothing is invented:

- the score, the half-time score, each side's scorers and minutes (the `goal` events);
- at full time the original's board as the engine read it at the final whistle (the `full_time` event: its nine
  counters, the two bar rows and the man of the match) [confirmed: the kit's `Match._board`, STAT_NAMES, F014];
- at a stop (half time, before extra time, a pause) on the native route, the counters and bars the stopped match holds
  then (`stop_board`, read from its memory as the engine reads the full-time board: DS:7B7E and the two bar rows, the
  board 0791:0106 draws at half time too) [confirmed: t156-119-halftime-board.png; T379];
- elsewhere at half time bookings and red cards are counted from the events (`booking`, `sending_off`) [derived], and
  the line at the foot says that the other figures come at full time;
- the bar rows are drawn as the original draws them [confirmed: goal2-archaeology static/goal-exe/named/seg_0791_01.c,
  0791:006C draw_summary_statistic_bar, ported in T123; 0791:0106; F026 "possession" and "territory" are the board's
  labels]: 24 cells, the first LOW16(second word × 24) ÷ (the words' wrapped 16-bit sum) in team 1's colour (DS:832F,
  the home side, side B) and the rest in team 0's (DS:832E); no bar when the sum wraps to 0. No number of the match is shown [T381]; the two bars stand under the original's
  scale, with its 50 over the middle [T390];
- after a quick result (R on S17, or N to the watch question) a QUICK RESULT banner stands in place of the
  statistics, the scorers kept, as in the original (t156-270, t156-310).

The home side is named first (`DesktopModel.home`, #562), each name in its side's kit (#583). **Enter** continues (to S15); **Esc**
the bench (S19) in *make substitutions now* mode, at half time and before extra time [confirmed: T156-R1 step 119,
"Esc,◄┘-bench"; designed: T180]: its Esc returns to S15, whose *play* sends the bench's answer. At full time, and on
the board S15's *match stats* opens, there is no bench: Esc continues as Enter does.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.game.match_board import BAR_CELLS, COUNTERS, EVENT_COUNTERS, board, player_line, summary_bar  # noqa: F401
from goal2.ui import panels
from goal2.ui.panel_parts import FootNote, MatchBand, PanelPage, kit_ink
from goal2.ui.pitch import HOME
from goal2.ui.screen import Screen
from goal2.ui.squad_card import full_name

TIMES = {"half": "HALF TIME", "extra": "EXTRA TIME", "full": "FULL TIME",
         # [designed: S15 offers *match stats* at a substitution stop and a pause too; S15's own words]
         "stop": "MATCH STOPPED", "pause": "PAUSED"}
# The minutes left at a stop whose match says nothing of them (a summary saved before T419). [confirmed: t156-119-halftime-board.png, t156-192-fulltime-board.png]
LEFT = {"half": 45, "extra": 30, "full": 0}
NOTE_ROW = 25


# keys that are no key of their own: they gave the original's ReadKey nothing
MODIFIERS = {Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_AltGr, Qt.Key.Key_Meta, Qt.Key.Key_CapsLock,
             Qt.Key.Key_NumLock, Qt.Key.Key_ScrollLock, Qt.Key.Key_unknown}


class BoardScreen(Screen):
    GRID = True   # [designed: owner, #667; T213]
    escape_text = "bench"
    shows_title_bar = False   # [designed: #673, T260]

    def __init__(self, window, model, names, kind, phase, data, onward, kits, bench=None, save_summary=False, any_key=None,
                 onward_text="Continue"):
        """`names`: the countries as [team 0, team 1]; `kind`: FRIENDLY, QUALIFYING…; `phase`: half, extra, full, stop, pause;
        `kits`: the match's kits (goal2/ui/kits.py), each name in its side's shirt, as the original's board
        [confirmed: t156-192-fulltime-board.png, Norway light red and Holland white; #583]; `bench`: what Esc opens
        (S19), None where there is no bench (Esc then continues); `any_key`: what any key but Enter and Esc does."""
        # [T401; confirmed: opengoal2 98663526, `run_match` 0791:F1F6, `if last_key in [#13, #27]`] At full time Enter and Esc open the match menu
        # and every other key goes on without it; at the half time of a computer match too (0791:9A32).
        self.any_key = any_key
        self.escape_text = "bench" if bench is not None else onward_text.lower()
        super().__init__(window)
        self.model, self.data, self.onward, self.phase, self.bench = model, data, onward, phase, bench
        self.countries, self.kind, self.kits = list(names), kind, kits
        self.save_summary = save_summary
        home, away = HOME, 1 - HOME
        self.title = f"match statistics · {names[home]} v {names[away]} · {TIMES[phase].lower()}"
        self.name_label.setText(self.title)
        self.set_enter(onward_text, self.go_on)
        if any_key is not None:
            self.bind((), "continue", None, captions=("any other key",))
        # [designed: owner, 2026-12-26, #1241; T419; confirmed: 0791:0106 `draw_match_summary`, t156-119-halftime-board.png, t156-192-fulltime-board.png,
        # t156-270-quick-halftime.png] The original's page, each value at its cells.
        quick, half, motm = data["quick"], data["half_time"], data["man_of_the_match"]
        motm_name = data["motm_name"] if "motm_name" in data else full_name(model, motm) if motm else ""
        page = self.area = PanelPage(panels.statistics(quick, bool(motm_name), half is not None, any_key is not None and not save_summary), "boardBody")
        self.body_layout.addWidget(page, 1)
        self.band = MatchBand(page, names, kits, kind)
        recent = [tuple(line) for line in data.get("recent", ())]
        if not any(TIMES[phase] in line for line, _ in recent):
            recent.append((f"---- {TIMES[phase]} ----", None))
        self.band.show(data["score"], recent, data.get("left", LEFT.get(phase)))
        if half is not None:
            row, places = panels.HALF_TIME
            for col, team in zip(places, (home, away)):
                page.write(row, col - 1, 2, right=True).setText(half[team])
        row, places = panels.STATISTICS_NAMES
        self.names = []
        for col, team in zip(places, (home, away)):
            text = page.write(row, col, 15, kit_ink(kits, team))
            text.setText(names[team])
            self.names.append(text)
        self.scorer_texts = [self._scorers(page, team, col) for team, col in zip((home, away), panels.STATISTICS_SCORERS[1])]
        self.stat_rows, self.bar_cells, self.motm = [], [], page.write(*panels.STATISTICS_MOTM, 13)
        self.motm.setText(motm_name, self._ink(motm))
        self.note = FootNote(page, NOTE_ROW, 90)
        if not quick:
            first, places = panels.STATISTICS_COUNTS
            for i, (key, text) in enumerate(COUNTERS):
                values = data["counters"][key]
                shown = ("", "") if values is None else (str(values[home]), str(values[away]))
                for last, value in zip(places, shown):
                    page.write(first + i, last - 2, 3, panels.STATISTICS_INKS[i], right=True).setText(value)
                self.stat_rows.append((shown[0], text, shown[1]))
            for (row, col), values in zip(panels.STATISTICS_BARS, data["bars"] or (None, None)):
                cells = summary_bar(*values) if values is not None else None
                self.bar_cells.append(cells)
                if values is None:
                    page.write(row, col, BAR_CELLS).setText(" " * BAR_CELLS)
                if cells is not None:          # [T381] team 1 (side B, the home side) from the left in its kit, team 0 after it in its kit
                    for start, length, team in ((0, cells, 1), (cells, BAR_CELLS - cells, 0)):
                        page.write(row, col + start, length, kit_ink(kits, team)).setText("■" * length)
            if None in data["counters"].values():
                self.note.setText("The other figures come at full time.")
        if save_summary:
            self.note.setText('Do you want to save the match summary? (Y/N)')
            self.bind((Qt.Key.Key_Y,), 'save summary', self.save_board)
            self.bind((Qt.Key.Key_N,), 'continue', self.without_saving)
            self.set_enter('Answer Y or N', self.go_on)

    def _ink(self, word):
        """A player's colour, his position's. [confirmed: 0791:1289 `player_name_colour`]"""
        return panels.LINE_INK.get(player_line(getattr(self.model, "state", None), word), 7)

    def _scorers(self, page, team, col):
        """A side's goals, a row each: the name and the minute. More than the original's eleven are counted on the last row."""
        goals, frozen, first = self.data["scorers"][team], self.data.get("scorer_names"), panels.STATISTICS_SCORERS[0]
        lines = []
        for i, (word, minute) in enumerate(goals):
            name = frozen[team][i] if frozen is not None else full_name(self.model, word) if word else "?"
            lines.append(f"{name} {minute}′")
            if i < panels.SCORER_ROWS - (len(goals) > panels.SCORER_ROWS):
                page.write(first + i, col, 15, self._ink(word)).setText(name)
                page.write(first + i, col + panels.SCORER_MINUTE - 2, 3, 4, right=True).setText(minute)
        if len(goals) > panels.SCORER_ROWS:
            page.write(first + panels.SCORER_ROWS - 1, col, 15).setText(f"and {len(goals) - panels.SCORER_ROWS + 1} more")
        return lines

    def without_saving(self):
        self.save_summary = False
        return self.onward(None)

    def save_board(self):
        if self.save_summary:
            from goal2.ui.replays import name_recording, summary_data
            return name_recording(self.window_, self, 'summary', summary_data(self), self.without_saving)

    def go_on(self):
        if not self.save_summary:
            return self.onward(None)

    def handle_key(self, key):
        if super().handle_key(key):
            return True
        if self.any_key is None or self.save_summary or key in MODIFIERS:
            return False
        self.any_key()
        return True

    def escape(self):
        """Esc: the bench (S19), else continue."""
        if self.save_summary:
            return self.without_saving()
        if self.bench is not None:
            return self.bench()
        return self.onward(None)
