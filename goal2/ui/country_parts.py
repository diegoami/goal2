"""[designed: owner, 2026-11-09, #667; T211b] A panel of the screens on the 16 x 32 grid: a frame over a body placed by cell. The country card's parts that stood here
are the original's sheet since T414 and T415 (goal2/ui/panel_parts.py `PanelTeamCard`)."""
from __future__ import annotations

from goal2.ui.cells import Cells
from goal2.ui.frame import Frame


def framed(label, cols, rows, kind="red"):
    """A panel: a frame (a rule with its lowercase label) over a body of `cols` x `rows` cells. Returns (frame, its body's cells)."""
    frame = Frame(label, kind)
    inner = Cells(cols, rows, "panelRows")
    frame.add(inner, 1)
    return frame, inner


__all__ = ["framed"]
