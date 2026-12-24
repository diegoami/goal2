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
  the other counters say that the route has them at full time only;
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

from goal2.ui import theme
from goal2.ui.pitch import HOME
from goal2.ui.screen import Screen
from goal2.ui.squad_card import colour, full_name

# The design's nine counters, in the original board's order. [confirmed: the kit's STAT_NAMES; s20-board.html]
COUNTERS = (("corners", "corners"), ("free_kicks", "free kicks"), ("penalties", "penalties"), ("shots", "shots"),
            ("on_target", "on target"), ("saves", "saves"), ("fouls", "fouls"), ("bookings", "bookings"),
            ("red_cards", "red cards"))
EVENT_COUNTERS = {"bookings": "booking", "red_cards": "sending_off"}   # counted from the events at half time
TIMES = {"half": "HALF TIME", "extra": "EXTRA TIME", "full": "FULL TIME",
         # [designed: S15 offers *match stats* at a substitution stop and a pause too; S15's own words]
         "stop": "MATCH STOPPED", "pause": "PAUSED"}
BAR_CELLS = 24   # [confirmed: 0791:006C] the bar's cells
# [confirmed: t156-119-halftime-board.png] the scale over the bars: a corner over the colon each side of them, a tick every four
# cells and 50 over the middle, in the labels' magenta
BAR_SCALE = "┌───┬───┬───50───┬───┬───┐"


def summary_bar(first, second):
    """[confirmed: 0791:006C, T123's port] The cells of team 1's colour among the bar's 24 (the rest are team 0's), from the
    statistic's two words: LOW16(second * 24) // the wrapped 16-bit sum (XOR DX,DX discards the product's high word);
    None when the sum wraps to 0, where the original writes nothing."""
    total = (first + second) & 0xFFFF
    if total == 0:
        return None
    return ((second * BAR_CELLS) & 0xFFFF) // total


NOT_YET = "at full time"   # what a counter the route has only at the final whistle says before it [designed: T167]


def board(events, phase, quick, *, final_board=None, stop_board=None):
    """The board's data from the events shown (dicts with kind, minute, score, data): {'score' [team 0, team 1],
    'half_time' (or None), 'scorers' [[(name, minute)] per team], 'counters' {name: [t0, t1] or None},
    'bars' [[t0, t1], [t0, t1]] or None, 'man_of_the_match' (word or None), 'quick'}.
    A verified retained full-time board takes precedence over the displayed events' totals."""
    score = list(events[-1]["score"]) if events else [0, 0]
    half = next((list(e["score"]) for e in events if e["kind"] == "half_time"), None)
    scorers = [[], []]
    for e in events:
        # [confirmed: the kit's Match._flush] a goal taken back is a `goal` event with no scorer row (player 0)
        if e["kind"] == "goal" and e["data"].get("player"):
            scorers[e["data"]["team"]].append((e["data"].get("player"), e["minute"]))
    full = None
    if phase == "full":
        full = final_board if final_board is not None else next(
            (e["data"] for e in events if e["kind"] == "full_time"), None
        )
    elif stop_board is not None:
        # [T379] a stop's board: the counters and bars as the stopped match holds them; no man of the match yet
        full = {"statistics": stop_board["statistics"], "bars": stop_board["bars"], "man_of_the_match": None}
    counters = {}
    for key, _ in COUNTERS:
        if full is not None:
            counters[key] = list(full["statistics"][key])
        elif key in EVENT_COUNTERS:
            counters[key] = [sum(1 for e in events if e["kind"] == EVENT_COUNTERS[key] and e["data"].get("team") == t)
                             for t in (0, 1)]
        else:
            counters[key] = None
    if full is not None:
        score = list(full["final_score"]) if phase == "full" else score
    return {"score": score, "half_time": half, "scorers": scorers, "counters": counters,
            "bars": [list(b) for b in full["bars"]] if full is not None else None,
            # [confirmed: t156-310-quick-fulltime.png; finding F014 (A-MATCH-6): a quick result names no man of the match]
            "man_of_the_match": full["man_of_the_match"] if full is not None and not quick else None, "quick": quick}


class BoardScreen(Screen):
    GRID = True   # [designed: owner, #667; T213]
    escape_text = "bench"
    shows_title_bar = False   # [designed: #673, T260]

    def __init__(self, window, model, names, kind, phase, data, onward, kits, bench=None, save_summary=False):
        """`names`: the countries as [team 0, team 1]; `kind`: FRIENDLY, QUALIFYING…; `phase`: half, extra, full, stop, pause;
        `kits`: the match's kits (goal2/ui/kits.py), each name in its side's shirt, as the original's board
        [confirmed: t156-192-fulltime-board.png, Norway light red and Holland white; #583]; `bench`: what Esc opens
        (S19), None where there is no bench (Esc then continues)."""
        self.escape_text = "bench" if bench is not None else "continue"
        super().__init__(window)
        self.model, self.data, self.onward, self.phase, self.bench = model, data, onward, phase, bench
        self.countries, self.kind, self.kits = list(names), kind, kits
        self.save_summary = save_summary
        home, away = HOME, 1 - HOME
        self.title = f"match statistics · {names[home]} v {names[away]} · {TIMES[phase].lower()}"
        self.name_label.setText(self.title)
        self.set_enter("Continue", self.go_on)
        # [designed: owner, #667; T213] The score and man of the match over the scorers and the complete original board.
        from goal2.ui.cells import Cells, CellPara
        from goal2.ui.cell_parts import CellTableRow
        from goal2.ui.corner_block import CornerBlock
        from goal2.ui.country_parts import framed
        body = Cells(theme.COLS, theme.ROWS - self.KEY_ROWS, "boardBody")
        self.body_layout.addWidget(body,1)
        # [derived: t156-192-fulltime-board.png] The score and match details belong beside the corner.
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        score_at = CornerBlock.COLS + 1
        first = body.text(names[home], "h1", score_at, 0, 16)
        colour(first,kits.colour(home))
        score = data["score"]
        self.score_label = body.text(f"{score[home]}  {score[away]}", "h1", score_at + 17, 0, 10)
        second = body.text(names[away], "h1", score_at + 28, 0, 16)
        colour(second,kits.colour(away))
        # [designed: T243] A right-aligned label ends at column 89, not on the page's last pixel: the last glyph's
        # right bearing is clipped when it sits on column 90 at every scale.
        time_at = score_at + 46
        time = body.text(TIMES[phase], "h1", time_at, 0, body.cols - time_at - 1)
        time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.time_label = time
        half = data["half_time"]
        detail = (f"half time {half[home]}:{half[away]} · " if half is not None and phase!="half" else "")+kind
        detail_text = CellPara(detail,"sub")
        detail_text.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        body.put(detail_text, score_at, 1, body.cols - score_at - 1)
        self.detail_label = detail_text
        motm = data["man_of_the_match"]
        motm_name = data["motm_name"] if "motm_name" in data else full_name(model,motm) if motm else ""
        self.motm = body.text(f"MAN OF THE MATCH {motm_name}" if motm_name else "", "value",
                              score_at, 2, body.cols - score_at)
        colour(self.motm,theme.VALUE)
        # [confirmed: t156-119-halftime-board.png] The watched board names itself with a small MATCH and STATISTICS line
        # art, both in the card labels' brown; at full time the man of the match takes that place (t156-192), and the
        # quick boards show QUICK RESULT (t156-270, t156-310). [designed: #674, T288] The rebuild has no free rows
        # under its bars once the dense scorer lists and the summary question are in view, so the title goes beside
        # the corner, in the rows the full-time man of the match uses: every counter, bar and scorer row stays put.
        self.match_word = None
        if not data["quick"] and not motm_name:
            from goal2.ui.stencil import StencilTitle
            self.match_word = body.text("MATCH", "sub", score_at, 3, 5)
            colour(self.match_word, theme.CARD_LABEL)
            body.put(StencilTitle("STATISTICS", rows=3, colour=theme.CARD_LABEL),
                     score_at + 6, 2, body.cols - score_at - 7, CornerBlock.ROWS - 2)
        self.scorer_texts = []
        for team in (home,away):
            frozen = data.get("scorer_names")
            self.scorer_texts.append([f"{frozen[team][i] if frozen is not None else full_name(model,w) if w else '?'} {m}′"
                                     for i,(w,m) in enumerate(data["scorers"][team])] or ["—"])
        scorer_rows = max((len(lines)+1)//2 for lines in self.scorer_texts)
        scorers_at = CornerBlock.ROWS
        for column,team,lines in zip((0,46),(home,away),self.scorer_texts):
            frame,inner = framed(f"{names[team]} scorers",44,scorer_rows)
            for row in range((len(lines)+1)//2):
                inner.text(" · ".join(lines[2*row:2*row+2]),"value",0,row,44)
            body.put(frame, column, scorers_at, 44, scorer_rows + 1)
        dense = scorer_rows > 3
        quick = data["quick"]
        stats_rows = 12 if dense else 15
        stats_cols = 40 if quick else body.cols
        stats, inner = framed("" if quick else "match statistics", stats_cols, stats_rows)
        self.stat_rows = []
        self.bar_labels = []
        self.bar_cells = []
        self.bar_scales = []
        self.banner = stats if quick else None
        if quick:
            from goal2.ui.stencil import StencilTitle
            # [confirmed: t156-270-quick-halftime.png] QUICK and RESULT are centered on separate lines.
            title_rows = 5
            line_spacing = title_rows + 1   # the Q descender fits in this extra row
            top = (stats_rows - line_spacing - title_rows) // 2
            for text, row, height in (("QUICK", top, line_spacing), ("RESULT", top + line_spacing, title_rows)):
                title = StencilTitle(text, rows=title_rows, columns=stats_cols - 2,
                                     colour=theme.KEY_HINT, centered=True)
                inner.put(title, 0, row, stats_cols, height)
        else:
            for col,team in ((0,home),(60,away)):
                heading = inner.text(names[team],"sub",col,0,30)
                heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
            for row,(key,text) in enumerate(COUNTERS,1):
                values = data["counters"][key]
                line = CellTableRow(-1,(30,30,30),aligns=(Qt.AlignmentFlag.AlignHCenter,)*3)
                if values is None:
                    line.set((NOT_YET,text,NOT_YET),(theme.TEXT_NORMAL,)*3)
                else:
                    line.set((str(values[home]),text,str(values[away])),(theme.TEXT_BRIGHT,theme.TEXT_NORMAL,theme.TEXT_BRIGHT))
                line.setCursor(Qt.CursorShape.ArrowCursor)
                inner.put(line,0,row if dense else (1,2,3,5,6,7,9,10,11)[row-1],90)
                self.stat_rows.append(tuple(line.texts()))
            # [confirmed: t156-119-halftime-board.png, t156-192-fulltime-board.png] The original stacks the two bars under one
            # scale. [designed: T391, #1189] So here, the scale on the section's own rule; long scorer lists leave the board no
            # row for it, so there the bars stand side by side, each under its own scale.
            places = ((17, 10, 11), (61, 10, 11)) if dense else ((32, 12, 13), (32, None, 14))
            for (at, scale_row, bar_row), name, values in zip(places, ("possession", "territory"), data["bars"] or (None, None)):
                cells = summary_bar(values[0], values[1]) if values is not None else None
                if values is None:
                    text = f"{name}: {NOT_YET}"
                elif cells is None:
                    text = f"{name}:"
                else:
                    # [T381] team 1 (side B, the home side) from the left in its kit, team 0 after it in its kit
                    text = (f'{name}:<span style="color:{kits.colour(1)}">{"█" * cells}</span>'
                            f'<span style="color:{kits.colour(0)}">{"█" * (BAR_CELLS - cells)}</span>')
                left = at - len(name)   # the colon is under the scale's left corner, the bar's cells right of it
                bar_text = inner.text(text, "sub", left, bar_row, at + BAR_CELLS + 1 - left)
                bar_text.setTextFormat(Qt.TextFormat.RichText)
                self.bar_cells.append(cells)
                self.bar_labels.append(bar_text)
                if scale_row is not None and values is not None:
                    scale = inner.text(BAR_SCALE, "sub", at, scale_row, len(BAR_SCALE))
                    colour(scale, theme.KEY_HINT)
                    self.bar_scales.append(scale)
        if not dense and not quick:
            # [designed: owner, #667; T213] Split the counters at their existing gaps. Repeat the countries at the
            # discipline section so its columns still name the sides; these are headings, never new match values.
            from goal2.ui.frame import FrameRule
            inner.put(FrameRule("goal attempts"),0,4,90)
            inner.put(FrameRule(names[home]),0,8,17)
            inner.put(FrameRule("discipline"),18,8,54)
            inner.put(FrameRule(names[away]),73,8,17)
            if self.bar_scales:   # the scale stands between the rule's two parts
                inner.put(FrameRule("possession and territory"),0,12,31)
                inner.put(FrameRule(""),59,12,31)
            else:
                inner.put(FrameRule("possession and territory"),0,12,90)
        stats_at = scorers_at + (scorer_rows + 1 if dense else 4)
        body.put(stats, (body.cols - stats_cols) // 2, stats_at, stats_cols, stats_rows + 1)
        # [designed: T260] The existing save question takes one row below the complete board.
        self.note = CellPara("","sub")
        body.put(self.note, 0, body.rows - 1, body.cols)
        if save_summary:
            from goal2.ui.screen import set_para
            set_para(self.note, 'Do you want to save the match summary? (Y/N)')
            self.bind((Qt.Key.Key_Y,), 'save summary', self.save_board)
            self.bind((Qt.Key.Key_N,), 'continue', self.without_saving)
            self.set_enter('Answer Y or N', self.go_on)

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

    def escape(self):
        """Esc: the bench (S19), else continue."""
        if self.save_summary:
            return self.without_saving()
        if self.bench is not None:
            return self.bench()
        return self.onward(None)
