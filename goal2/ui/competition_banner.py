"""The competition's banner in line art, shared by S06, S12 and S14.

[confirmed: t156-013-hub.png, m244-tournament-group-f.png, round-results.png] The original prints the competition in
two lines of light-red line art (`European` over `Championship`) with the year and the phase in yellow, beside the
corner on the hub, the tournament and the round's results. [designed: owner, 2026-12-02, #1035; T293, T297]

[confirmed: m244-world-qualifying-a.png, m244-world-finals-bracket.png] The World Cup's banner is one line: `World cup`
in light-red line art, with the host and the year in yellow above and the phase below, `QUALIFYING` in yellow on the
qualifying display and `FINALS` in light red on the bracket. [designed: T313, #674] The model's banner carries the year
and not the host, so the year is printed at the title's right end, as the original's is, without the host's leader.
[confirmed: m244-world-finals-bracket.png; goal2-archaeology named/seg_1771_04.c, 1771:5AC4] On the bracket the original's
band is six rows: the host and a leader to the year, `World cup` four rows tall, the phase on the sixth row. [designed: owner,
2026-12-05, #1077; T320] `CompetitionBanner(cols, rows=6)` draws that band, the host (the model's `host`, when it has one)
from the title's left end and a dark-grey leader to the year.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt

from goal2.ui import theme
from goal2.ui.cells import Cells, cell_w
from goal2.ui.corner_block import CornerBlock
from goal2.ui.squad_card import colour

WORLD_CUP_LINE = "World cup"   # [confirmed: m244-world-qualifying-a.png, m244-world-finals-bracket.png] a small c in the line art


class CompetitionBanner(Cells):
    """[confirmed: t156-013-hub.png, m244-finals-stage-hub.png] The hub's competition banner: the name in two lines of
    light-red line art, `European` over `Championship`, with the year and the phase (`QUALIFYING`, `FINALS`) in yellow
    between them. [designed: owner, 2026-12-02, #1035; T293] The lines share the corner's five rows, each two rows tall
    or shorter where the name is wider than the banner's cells; the year sits with the phase rather than in a box.
    `text()` is the banner as one line, as the earlier text banner read.
    [T313] A World Cup takes the corner's rows another way: its name on one line three rows tall, the year above at
    the title's right end and the phase below (`one_line`, `year`, and the same `phase` label moved to the last row)."""

    def __init__(self, cols, rows=CornerBlock.ROWS):
        super().__init__(cols, rows, "deskBanner")
        from goal2.ui.stencil import StencilTitle
        self.cols, self.rows = cols, rows
        self.lines = []
        for row in (0, 3):
            title = StencilTitle("", 2, columns=cols, colour=theme.TITLE_BANNER, centered=True)
            self.put(title, 0, row, cols, 2)
            self.lines.append(title)
        self.one_line = StencilTitle("", rows - 2, columns=cols, colour=theme.TITLE_BANNER, centered=True)
        self.put(self.one_line, 0, 1, cols, rows - 2)
        # [T320] the host and its leader to the year, on the first row; shown only in a World Cup band with a host
        self.host = self.text("", "sub", 0, 0, cols)
        self.host.hide()
        self.year = self.text("", "sub", 0, 0, cols)
        self.year.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        colour(self.year, theme.VALUE)
        self.phase = self.text("", "sub", 0, 2, cols)
        self.phase.setAlignment(Qt.AlignmentFlag.AlignCenter)
        colour(self.phase, theme.VALUE)
        self._text = ""

    def show_banner(self, competition, fallback, *, phase_colour=None):
        """`competition`: the model's {'year', 'name', 'phase'}, or None outside a competition (`fallback` names it).
        `phase_colour`: the phase's colour, where a display prints it in another (the World Cup bracket's light red);
        yellow by default."""
        from goal2.desktop.model import WORLD_CUP
        if competition is None:
            words, year, phase = fallback.split(), "", ""
            self._text = fallback
        else:
            name = competition["name"]
            year, phase = str(competition["year"]), competition["phase"]
            self._text = f"{year} {name}" + (f" · {phase}" if phase else "")
            words = [] if name == WORLD_CUP else name.split()
        colour(self.phase, phase_colour or theme.VALUE)
        if competition is not None and competition["name"] == WORLD_CUP:
            self.one_line.set_text(WORLD_CUP_LINE)
            for title in self.lines:
                title.hide()
            self.one_line.show()
            self.year.show()
            self.year.setText(year)
            self.move(self.phase, 0, self.rows - 1, self.cols)
            self._year_above_the_titles_end()
            self._host_from_the_titles_start(competition.get("host", ""))
            self.phase.setText(phase)
            return
        else:
            first, last = (" ".join(words[:-1]), words[-1]) if len(words) > 1 else ("", words[0] if words else "")
            for title, text in zip(self.lines, (first, last)):
                title.set_text(text)
                title.show()
            self.one_line.hide()
            self.year.hide()
            self.host.hide()
            self.move(self.phase, 0, 2, self.cols)
        self.phase.setText(" ".join(part for part in (year, phase) if part))

    def _year_above_the_titles_end(self):
        """[confirmed: m244-world-qualifying-a.png, m244-world-finals-bracket.png] `2030` ends a cell or two inside the
        title's right end: the year's label ends as many cells inside the centred title's span, its text right-aligned."""
        across = cell_w(self)
        span = math.ceil(self.one_line.ink_box().width() / across)
        right = math.ceil((self.cols + span) / 2) - 1
        width = len(self.year.text()) + 1
        self.year_col = max(0, right - width)
        self.move(self.year, self.year_col, 0, width)

    def _host_from_the_titles_start(self, host):
        """[confirmed: m244-world-finals-bracket.png, `Italy ……:::2030:::`] The host at the title's left end and a dark-grey
        leader to the year, in the six-row band only; the five-row band and a band without a host show none."""
        if not host or self.rows <= CornerBlock.ROWS:
            self.host.hide()
            return
        import html
        span = math.ceil(self.one_line.ink_box().width() / cell_w(self))
        left = max(0, (self.cols - span) // 2)
        year_at = self.year_col
        width = max(len(host), year_at - left)
        leader = "─" * max(0, width - len(host) - 1)
        self.host.setTextFormat(Qt.TextFormat.RichText)
        self.host.setText(f'<span style="color:{theme.VALUE}">{html.escape(host)}</span>'
                          f'<span style="color:{theme.FRAME_DARK}">&nbsp;{leader}</span>' if leader else
                          f'<span style="color:{theme.VALUE}">{html.escape(host)}</span>')
        self.move(self.host, left, 0, width)
        self.host.show()

    def text(self, *args, **kwargs):
        """With no arguments, the banner as one line; with arguments, `Cells.text` (a label in a cell)."""
        if args or kwargs:
            return super().text(*args, **kwargs)
        return self._text
