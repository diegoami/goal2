"""The original's title page, shared by S02 Start and S03 New game.

[confirmed: title-load-prompt.png, title-player-count.png, t156-243-load-name.png] One page carries the title's
three questions: the corner, the copyright in a dark-grey frame at the top right (`(c)` and `1993` in cyan), an empty
gap, full-width dark-grey rules banding a first band (the cyan tagline, or *How many players* with its numbers), an
empty band and three credit bands (magenta labels and joins, grey names), and a prompt at the foot: the cyan dotted
Y/N, the save's name, or the magenta browse and select cue. [designed: owner, 2026-12-02, #1035; T292, T294] goal2
draws that page on the 90 by 26 cells and puts its own additions in the gap.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import theme

# [confirmed: title-load-prompt.png] the credit bands' words
CREDITS = (("design and coding", ("Mantra", "L.B.")),
           ("testing and feedback", ("Celtic Ray", "Mr Scott", "Big Mac", "Carl Wilky")),
           ("distribution", ("Silverwitch", "Tom de Notre Dame")))
BANDS_AT, GAP_AT, PROMPT_ROW = 13, 5, 25
TITLE_GROUND = "#0b111c"  # [designed: #1141] A cool neutral behind the cyan and yellow controls.


def credit_line(label, names):
    """[designed: #1141] Neutral credit labels and bright names leave colour for navigation."""
    def span(text, colour):
        return f'<span style="color:{colour}">{text}</span>'
    joined = []
    for i, name in enumerate(names):
        if i:
            joined.append(span(" and " if i == len(names) - 1 else ", ", theme.TEXT_NORMAL))
        joined.append(span(name, theme.TEXT_BRIGHT))
    return span(f"{label} : ", theme.TEXT_NORMAL) + "".join(joined)


class TitlePage:
    """The page's parts on `body` (a 90 by 26 `Cells`): `corner`, `copyright`, `bands` with its first band `banner`
    and the `credits`, and `prompt` on the last row. `covered()` says whether something lies over the first two bands
    (S02's list), whose rules are then not drawn."""

    def __init__(self, body, *, covered=lambda: False, prompt_style="sub"):
        from goal2.ui.cells import Cells, CellLabel
        from goal2.ui.corner_block import CornerBlock
        from goal2.ui.frame import PanelOutline
        from goal2.ui.squad_card import colour
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        body.setStyleSheet(f"#{body.objectName()} {{ background: {TITLE_GROUND}; }}")
        self.corner = CornerBlock()
        body.put(self.corner, 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        copyright_ = self.copyright = Cells(15, 5, "startCopyright")
        for row, line in enumerate(("(c)", "new", "era", "software", "1993")):
            label = copyright_.text(line, "sub", 1, row, 14)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            colour(label, theme.HEADING if line in ("(c)", "1993") else theme.TEXT_NORMAL)

        def copyright_frame():
            bottom = copyright_.height() - 1
            return ((0, 0, 0, bottom), (0, bottom, copyright_.width(), bottom))

        copyright_.grid.addWidget(PanelOutline(copyright_, copyright_frame, colour=theme.FRAME_DARK))
        body.put(copyright_, 75, 0, 15, 5)
        bands = self.bands = Cells(90, 10, "startBands")

        def rules():
            width, step = bands.width(), bands.height() / 5
            first = 2 if covered() else 0
            return tuple((0, round(step * i) - (1 if i == 5 else 0), width, round(step * i) - (1 if i == 5 else 0))
                         for i in range(first, 6))

        self.band_rules = PanelOutline(bands, rules, colour=theme.FRAME_DARK)
        bands.grid.addWidget(self.band_rules)
        self.banner = Cells(90, 2, "startBanner")
        bands.put(self.banner, 0, 0, 90, 2)
        self.credits = []
        for i, (label, names) in enumerate(CREDITS):
            line = CellLabel(credit_line(label, names), "sub")
            line.setTextFormat(Qt.TextFormat.RichText)
            line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            bands.put(line, 0, 4 + 2 * i, 90, 2)
            self.credits.append(line)
        body.put(bands, 0, BANDS_AT, 90, 10)
        self.prompt = body.text("", prompt_style, 0, PROMPT_ROW, 90)
        self.prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        colour(self.prompt, theme.HEADING)

    def dotted(self, text):
        """[confirmed: title-load-prompt.png] `text` centred in a row of the original's small squares, 90 cells wide."""
        dots = (90 - len(text) - 2) // 2
        self.prompt.setText("■" * dots + f" {text} " + "■" * (90 - dots - len(text) - 2))

    def update_rules(self):
        self.band_rules.update()
