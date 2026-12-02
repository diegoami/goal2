"""The competition's banner in line art, shared by S06, S12 and S14.

[confirmed: t156-013-hub.png, m244-tournament-group-f.png, round-results.png] The original prints the competition in
two lines of light-red line art (`European` over `Championship`) with the year and the phase in yellow, beside the
corner on the hub, the tournament and the round's results. [designed: owner, 2026-12-02, #1035; T293, T297]
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import theme
from goal2.ui.cells import Cells
from goal2.ui.corner_block import CornerBlock
from goal2.ui.squad_card import colour


class CompetitionBanner(Cells):
    """[confirmed: t156-013-hub.png, m244-finals-stage-hub.png] The hub's competition banner: the name in two lines of
    light-red line art, `European` over `Championship`, with the year and the phase (`QUALIFYING`, `FINALS`) in yellow
    between them. [designed: owner, 2026-12-02, #1035; T293] The lines share the corner's five rows, each two rows tall
    or shorter where the name is wider than the banner's cells; the year sits with the phase rather than in a box.
    `text()` is the banner as one line, as the earlier text banner read."""

    def __init__(self, cols):
        super().__init__(cols, CornerBlock.ROWS, "deskBanner")
        from goal2.ui.stencil import StencilTitle
        self.cols = cols
        self.lines = []
        for row in (0, 3):
            title = StencilTitle("", 2, columns=cols, colour=theme.TITLE_BANNER, centered=True)
            self.put(title, 0, row, cols, 2)
            self.lines.append(title)
        self.phase = self.text("", "sub", 0, 2, cols)
        self.phase.setAlignment(Qt.AlignmentFlag.AlignCenter)
        colour(self.phase, theme.VALUE)
        self._text = ""

    def show_banner(self, competition, fallback):
        """`competition`: the model's {'year', 'name', 'phase'}, or None outside a competition (`fallback` names it)."""
        if competition is None:
            words, middle, self._text = fallback.split(), "", fallback
        else:
            words = competition["name"].split()
            middle = " ".join(str(part) for part in (competition["year"], competition["phase"]) if part)
            self._text = f'{competition["year"]} {competition["name"]}' + (
                f' · {competition["phase"]}' if competition["phase"] else "")
        first, last = (" ".join(words[:-1]), words[-1]) if len(words) > 1 else ("", words[0] if words else "")
        for title, text in zip(self.lines, (first, last)):
            title.set_text(text)
        self.phase.setText(middle)

    def text(self, *args, **kwargs):
        """With no arguments, the banner as one line; with arguments, `Cells.text` (a label in a cell)."""
        if args or kwargs:
            return super().text(*args, **kwargs)
        return self._text
