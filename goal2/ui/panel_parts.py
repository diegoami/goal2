"""[designed: owner, 2026-12-26, #1241; T410] What a screen of the window drawn on the original's sheet is made of (goal2/ui/panels.py has the sheets).

`PanelPage` paints a sheet; the live words are labels placed on it by cell, at the original's rows and columns. `PanelStrip` is the squad in the sheet's
frame, `PanelOption` an option whose box the sheet draws, `PanelBanner` the competition's banner in the original's letters.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QWidget

from goal2.ui import panels, theme
from goal2.ui.cell_parts import LINE_COLOUR
from goal2.ui.cells import CellLabel, CellPara, Cells, cell_w, row_px
from goal2.ui.screen import Clickable, Option
from goal2.ui.squad_card import colour

# The sixteen colours of an attribute [confirmed: docs/design/ui-2026-11 §3; the VGA text palette].
INK = ("#000000", "#0000aa", "#00aa00", "#00aaaa", "#aa0000", "#aa00aa", "#aa5500", "#aaaaaa",
       "#555555", "#5555ff", "#55ff55", "#55ffff", "#ff5555", "#ff55ff", "#ffff55", "#ffffff")


class PanelText:
    """Words written on a page's cells: `cols` of them from (row, col), or up to their end. Where the words are, the sheet's own cells are not."""

    def __init__(self, page, row, col, cols, attribute=7, right=False):
        self.page, self.row, self.col, self.cols, self.attribute, self.right = page, row, col, cols, attribute, right
        self.words, self.lit, self.hidden = "", 0, False
        page.texts.append(self)

    def _set(self, **values):
        if any(getattr(self, name) != value for name, value in values.items()):
            self.__dict__.update(values)
            self.page.changed()

    def setText(self, words, attribute=None):
        self._set(words=str(words)[:self.cols], attribute=self.attribute if attribute is None else attribute)

    def text(self):
        return self.words

    def light(self, cells):
        """The first so many of its cells as the original lights them: black on grey."""
        self._set(lit=cells or 0)

    def setVisible(self, on):
        self._set(hidden=not on)

    def isHidden(self):
        return self.hidden

    def hide(self):
        self.setVisible(False)

    def show(self):
        self.setVisible(True)

    def isVisibleTo(self, widget):
        return not self.hidden and self.page.isVisibleTo(widget)

    def cells(self):
        words = panels.codes(self.words)
        start = self.col + (self.cols - len(words) if self.right else 0)
        return [(self.row, start + i, code) for i, code in enumerate(words)]


class PanelPage(Cells):
    """A sheet's picture, with the live words of the screen on it: written on its cells (`write`), or labels placed over it as in `Cells`. The line
    characters are drawn as lines from edge to edge of their cells, so frames join at every size of the page."""

    def __init__(self, sheet, name="panelPage"):
        super().__init__(sheet.cols, sheet.rows, name)
        self.sheet, self.leaders, self.texts, self._picture = sheet, {}, [], None

    def changed(self):
        self._picture = None
        self.update()

    def show_sheet(self, sheet):
        if sheet is not self.sheet:
            self.sheet = sheet
            self.changed()

    def write(self, row, col, cols, attribute=7, right=False):
        return PanelText(self, row, col, cols, attribute, right)

    def lead(self, row, col, cols, words):
        """The original's dashes after a name, up to `cols` cells. [confirmed: 1771:0F58 `draw_country_name`]"""
        self.leaders[row, col] = (len(words), cols)
        self.changed()

    def picture_cells(self):
        """The sheet with everything written on it: rows of (code, attribute)."""
        cells = [list(row) for row in self.sheet.cells]
        for (row, col), (start, end) in self.leaders.items():
            for at in range(start, end):
                cells[row][col + at] = (45, panels.LEADER)
        shown = [text for text in self.texts if not text.hidden]
        for text in shown:
            for row, col, code in text.cells():
                cells[row][col] = (code, text.attribute)
        for text in shown:
            for col in range(text.col, text.col + text.lit):
                cells[text.row][col] = (cells[text.row][col][0], 0x70)
        return cells

    def _cells(self):
        for row, cells in enumerate(self.picture_cells()):
            for col, (code, attribute) in enumerate(cells):
                if code != 32 or attribute >> 4:
                    yield row, col, code, attribute

    def paintEvent(self, event):
        ratio = self.devicePixelRatioF()
        size = (self.width(), self.height(), ratio)
        if self._picture is None or self._picture[0] != size:
            picture = QPixmap(round(self.width() * ratio), round(self.height() * ratio))
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.GlobalColor.transparent)
            self._draw(picture)
            self._picture = size, picture
        picture = self._picture[1]
        if not self.isVisible():
            self._picture = None                 # drawn for a grab: nothing shows it again
        painter = QPainter(self)
        painter.drawPixmap(0, 0, picture)
        painter.end()

    def hideEvent(self, event):
        """A page under another keeps no picture: it is as large as the window, and is drawn again in a moment. [T414]"""
        self._picture = None
        super().hideEvent(event)

    def _draw(self, picture):
        painter = QPainter(picture)
        painter.setFont(self.font())
        across, down = cell_w(self), row_px(self)
        pen = max(1, round(across / 9))
        for row, col, code, attribute in self._cells():
            left, right, top = round(col * across), round((col + 1) * across), row * down
            ink = QColor(INK[attribute & 15])
            if attribute >> 4:
                painter.fillRect(left, top, right - left, down, QColor(INK[attribute >> 4]))
            arms = panels.ARMS.get(code)
            if arms:
                self._lines(painter, QRect(left, top, right - left, down), arms, pen, ink)
            elif code in (219, 220, 223):
                half = down // 2
                painter.fillRect(left, top + (half if code == 220 else 0), right - left, down if code == 219 else down - half if code == 220 else half, ink)
            else:
                painter.setPen(ink)
                painter.drawText(QRectF(left, top, right - left, down), int(Qt.AlignmentFlag.AlignCenter), panels.glyph(code))
        painter.end()

    @staticmethod
    def _lines(painter, cell, arms, pen, ink):
        """The arms of a line character: from the cell's middle to its edges, one line or two."""
        up, low, left, right = (int(arm) for arm in arms)
        x, y = cell.x() + (cell.width() - pen) // 2, cell.y() + (cell.height() - pen) // 2
        wide_x, wide_y = pen * (max(up, low) == 2), pen * (max(left, right) == 2)
        for lines, reach in ((up, (cell.y(), y + pen + wide_y)), (low, (y - wide_y, cell.y() + cell.height()))):
            for shift in {1: (0,), 2: (-pen, pen)}.get(lines, ()):
                painter.fillRect(x + shift, reach[0], pen, reach[1] - reach[0], ink)
        for lines, reach in ((left, (cell.x(), x + pen + wide_x)), (right, (x - wide_x, cell.x() + cell.width()))):
            for shift in {1: (0,), 2: (-pen, pen)}.get(lines, ()):
                painter.fillRect(reach[0], y + shift, reach[1] - reach[0], pen, ink)

    def shown_text(self):
        """The page's words, a line a row: what a test reads."""
        return "\n".join("".join(panels.glyph(code) for code, _ in row).rstrip() for row in self.picture_cells())


class PanelStripRow(Clickable):
    """A player in the strip: the name in his line's colour, and his position's letter beyond the frame's rule. Lit, the name alone is, as the original's."""
    chosen = Signal(int)
    CODE = panels.STRIP_CODE - panels.STRIP_NAME

    def __init__(self, index):
        super().__init__("panelStripRow")
        self.index, self.on, self.tones = index, False, [None, None]
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.area = Cells(self.CODE + 1, 1, "panelRow")
        layout.addWidget(self.area)
        self.name = self.area.text("", "bright", 0, 0, self.CODE)      # a cell more than the longest name: a rounded edge never squeezes it
        self.code = self.area.text("", "bright", self.CODE, 0, 1)
        for label in (self.name, self.code):
            label.setTextFormat(Qt.TextFormat.PlainText)
        self.cells = [self.code, self.name]          # as cell_parts.CellRow's: the code, then the name
        self.clicked.connect(lambda: self.chosen.emit(self.index))

    def texts(self):
        return [self.code.text(), self.name.text()]

    def set(self, texts, colours=(None, None)):
        self.tones = list(colours)
        for label, words in zip(self.cells, texts):
            label.setText(words)
            colour(label, colours[0])

    def set_on(self, on):
        self.on = bool(on)
        injured = self.property("injured")            # [designed: owner playtest] an injured man stays red when he is lit, and is named so
        colour(self.name, theme.ON_HIGHLIGHT if on and not injured else self.tones[1])
        self.update()

    def paintEvent(self, event):
        if self.on:
            painter = QPainter(self)
            painter.fillRect(0, 0, round((self.CODE - 1) * cell_w(self)), self.height(), QColor(theme.HIGHLIGHT))
            painter.end()


class PanelStrip(QWidget):
    """The country and its squad in the sheet's frame: twenty places or twenty-two, the eleven above the rule. As `GridStrip`, it shows `(code, line, name)`.
    `first`: the first man's row; `country`: the (row, column) of the country's name."""
    chosen = Signal(int)
    MARK_COLS = 9

    def __init__(self, page, count=20, *, first=2, country=(0, panels.STRIP_NAME)):
        super().__init__(page)
        self.hide()                                    # no picture of its own: it keeps the rows that stand on the page
        self.page, self.count, self.label, self.rows = page, count, "", []
        self.first, self.country_at = first, country
        self.country = page.text("", "bright", country[1], country[0], 15)
        self.country.setTextFormat(Qt.TextFormat.PlainText)
        for index in range(count):
            row = PanelStripRow(index)
            row.chosen.connect(self.chosen.emit)
            page.put(row, panels.STRIP_NAME, panels.strip_row(index) - 2 + first, PanelStripRow.CODE + 1)
            self.rows.append(row)
        self.marks = [page.write(panels.strip_row(index) - 2 + first, panels.STRIP_AT - self.MARK_COLS - 1, self.MARK_COLS, 14, right=True) for index in range(count)]

    def show_rows(self, heading, rows, current=-1, gap=True, injured=(), marks=None):
        """`gap`: the rule under the eleven; a page of the pool has none, and its heading is no country's. `injured` rows are in red; `marks` {row: a word}
        stand beside the list, in the columns the original's page does not have."""
        marks = {**{index: "injured" for index in injured}, **{index: word for index, word in (marks or {}).items() if word}}
        self.label = heading
        self.country.setText(heading)
        colour(self.country, theme.TEXT_BRIGHT if gap else theme.VALUE)
        self.page.lead(*self.country_at, 15 if gap else 0, heading)
        for index, row in enumerate(self.rows):
            self.page.move(row, panels.STRIP_NAME, (panels.strip_row(index) if gap else index + 2) - 2 + self.first, PanelStripRow.CODE + 1)
            code, line, name = rows[index] if index < len(rows) else ("", None, "")
            tone = theme.BAD if index in injured else LINE_COLOUR.get(line, theme.TEXT_NORMAL)
            row.set((code, name), (tone, tone))
            row.setProperty("injured", index in injured)
            self.marks[index].setText(marks.get(index, ""), 12 if index in injured else 14)
            said = {"chosen": "marked", "on": "put on", "off": "taken off", "injured": ""}.get(marks.get(index, ""), marks.get(index, ""))
            words = "; ".join(filter(None, (name, code and f"position {code}", "INJURED" if index in injured else "", said)))
            row.setAccessibleName(words)
            row.setVisible(index < len(rows))
            row.set_on(index == current)

    def shown_texts(self):
        return [row.texts() for row in self.rows if not row.isHidden()]

    def setVisible(self, on):
        """The strip's rows and its country's name; the frame is the sheet's and stays."""
        super().setVisible(False)
        for row in getattr(self, "rows", ()):
            row.setVisible(on and bool(row.name.text()))
        if hasattr(self, "country"):
            self.country.setVisible(on)

    def setEnabled(self, on):
        super().setEnabled(on)
        for row in self.rows:
            row.setEnabled(on)

    def remove(self):
        for mark in self.marks:
            self.page.texts.remove(mark)
        for widget in (self.country, *self.rows):
            self.page.layout().removeWidget(widget)
            widget.hide()
            widget.deleteLater()
        self.deleteLater()


class CardValues:
    """Some of a card's values by name: `labels` are the sheet's own words, `values` what is written under them."""

    def __init__(self, values):
        self.values, self.labels = values, dict.fromkeys(values, True)

    def text(self):
        return " · ".join(f"{name} {value.text()}" for name, value in self.values.items())

    def setVisible(self, on):
        for value in self.values.values():
            value.setVisible(on)

    def hide(self):
        self.setVisible(False)

    def show(self):
        self.setVisible(True)

    def isHidden(self):
        return all(value.isHidden() for value in self.values.values())


class CardHeight:
    """The height, whose feet and inches stand on either side of the sheet's own marks."""

    def __init__(self, parts):
        self.parts = parts

    def text(self):
        feet, inches = (part.text() for part in self.parts)
        return f"{feet}'{inches.rjust(2)}\"" if feet else ""

    def setVisible(self, on):
        for part in self.parts:
            part.setVisible(on)

    def isHidden(self):
        return self.parts[0].isHidden()


class CardMarks:
    """His cards, a block each in its own place and colour. [confirmed: 1771:42BC] `text()` names them."""

    def __init__(self, page):
        self.marks = {name: page.write(3, col, 1, attribute) for name, (col, attribute) in panels.CARD_MARKS.items()}

    def show(self, names):
        for name, mark in self.marks.items():
            mark.setText("■" if name in names else "")

    def text(self):
        return ", ".join(name for name, mark in self.marks.items() if mark.text()) or "none"


class CardBars(dict):
    """The card's bars by name; `rows` gives each as (its bar, its word), which are one here."""

    @property
    def rows(self):
        return {name: (bar, bar) for name, bar in self.items()}


class CardBar:
    """A row of the sheet's blocks, the first of them lit; `value` is (lit, blocks)."""

    def __init__(self, page, row, col, cells):
        self.written, self.cells, self.value = page.write(row, col, cells), cells, (None, cells)

    def set(self, filled, words="", attribute=7):
        self.value = (filled, self.cells)
        self.written.setText(words, attribute)
        self.written.light(filled)

    def text(self):
        return self.written.text()


class PanelCard(PanelPage):
    """The original's card of a player: 63 x 18 cells. [confirmed: 1771:42BC `draw_player_screen`, t156-014-squad.png] The values are in the colour of his
    line; a skill lights its blocks, a characteristic too, with its word over them. `set_card(None)` leaves the frame empty."""
    COLS, ROWS = panels.CARD_COLS, panels.CARD_ROWS

    def __init__(self):
        super().__init__(panels.player_card(), "card")
        from goal2.game.player_card import SKILLS, TACTICS
        from goal2.ui.cell_parts import CellNameLine
        places = {name: self.write(row, col, cols, right=right) for name, (row, col, cols, right) in panels.CARD_VALUES.items()}
        self.name, self.readiness, self._height = places["name"], places["readiness"], (places["feet"], places["inches"])
        self.facts = CardValues({name: places.get(name) or CardHeight(self._height) for name in ("age", "caps", "goals", "height", "foot", "performance")})
        self.positions = CardValues({"position": places["position"], "club position": places["club position"], "cards": CardMarks(self)})
        self.skills = CardBars({name: CardBar(self, panels.CARD_SKILLS + i, panels.CARD_SKILL_AT, 25) for i, name in enumerate(SKILLS)})
        self.tactics = CardValues({name: self.write(panels.CARD_TACTICS + i, panels.CARD_TACTIC_AT, panels.CARD_TACTIC_COLS, right=True)
                                   for i, name in enumerate(TACTICS + ("mark",))})
        self.characteristics = CardBars({name: CardBar(self, panels.CARD_TRAITS + i, panels.CARD_TRAIT_AT, panels.CARD_TRAIT_COLS)
                                         for i, name in enumerate(("hardness", "fitness", "energy", "morale", "leadership"))})
        self.name_line = CellNameLine()
        self.name_line.hide()
        self.put(self.name_line, 1, 1, 34)
        self.card = None

    def set_card(self, card):
        self.card = card
        if card is None:
            for text in self.texts:
                text.setText("")
                text.light(0)
            return
        ink = panels.LINE_INK.get(card["line"], 7)
        self.name.setText(card["full_name"], ink)
        feet, _, inches = str(card["height"]).partition("'")
        for text, words in zip(self._height, (feet, inches.strip(' "'))):
            text.setText(words, ink)
        foot = str(card["foot"])
        stars = card.get("performance_bar")
        performance = "*" * stars if stars is not None else "" if card["performance"] is None else f"raw {card['performance']}"
        for name, words in (("age", card["age"]), ("caps", card["caps"]), ("goals", card["goals"]), ("foot", foot.removesuffix(" foot")), ("performance", performance)):
            self.facts.values[name].setText(words, ink)
        for name in ("position", "club position"):
            self.positions.values[name].setText(card[name.replace(" ", "_")], ink)
        self.positions.values["cards"].show(card["cards"])
        readiness = card["readiness"]
        self.readiness.setText(readiness, 12 if readiness.lower().startswith(("injured", "suspended", "sent off")) else 15)
        for name, value in card["skills"]:
            self.skills[name].set(value)
        for name, word, personal in card["tactics"]:
            self.tactics.values[name].setText(word + (" P" if personal else ""), ink)
        self.tactics.values["mark"].setText(card["mark"] or "", ink)
        for name, word, bar, _raw in card["characteristics"]:
            self.characteristics[name].set(bar, word, ink)

    def edit_name(self, on, text=""):
        """The name line in place of the name and its facts (F2), or the name again."""
        for part in (self.name, self.facts):
            part.setVisible(not on)
        self.name_line.setVisible(on)
        if on:
            self.name_line.edit.setText(text)
            self.name_line.edit.selectAll()
            self.name_line.edit.setFocus(Qt.FocusReason.ShortcutFocusReason)


class TeamBars:
    """The four lines' bars of the team's card, as the bars of `panels.TEAM_SKILLS`: `panel` is what they show, None leaves the blocks unlit."""

    def __init__(self, page, row):
        self.panel = None
        self.bars = {name: CardBar(page, row + i, panels.TEAM_BAR_AT, panels.TEAM_BAR_COLS) for i, name in enumerate(("keeper", "defence", "midfield", "attack"))}

    @property
    def rows(self):
        return {name: (bar, bar) for name, bar in self.bars.items()}

    def set_panel(self, panel):
        self.panel = panel
        cells = {} if panel is None else {row["line"]: row["cells"] for row in panel["bars"]}
        for name, bar in self.bars.items():
            bar.set(cells.get(name))

    def isHidden(self):
        return self.panel is None

    def isVisible(self):
        return self.panel is not None

    def isVisibleTo(self, widget):
        return self.panel is not None

    def text(self):
        return " · ".join(f"{name} " + ("undrawn" if bar.value[0] is None else f"{bar.value[0]} of {panels.TEAM_BAR_COLS}") for name, bar in self.bars.items())


class TeamTraits:
    """The team's characteristics: a word over its bar; `grid` is what each row's 16 cells show, (character, lit)."""

    def __init__(self, page):
        self.page, self.panel, self.grid, self.ink = page, None, [], 15
        self.labels = {name: name for name in ("hardness", "fitness", "energy", "morale")}
        self.bars = {name: CardBar(page, panels.TEAM_TRAITS + i, panels.TEAM_TRAIT_AT, panels.TEAM_TRAIT_COLS) for i, name in enumerate(self.labels)}
        self.cells = self

    def set_panel(self, panel):
        from goal2.desktop.country_card import characteristic_view
        self.panel = panel
        self.grid = [] if panel is None else characteristic_view(panel["descriptors"])
        for bar in self.bars.values():
            bar.set(None)
        for descriptor, row in zip(panel["descriptors"] if panel else (), self.grid):
            self.bars[descriptor["field"]].set(sum(lit for _, lit in row), descriptor["text"], self.ink)

    def isVisible(self):
        return self.page.isVisible()

    def text(self):
        return "" if self.panel is None else " · ".join(f"{one['field']} {one['text']}" for one in self.panel["descriptors"])


class TeamShirts:
    """The team's three strips: a face each, on its raw attribute's colours. [confirmed: 1771:157D]"""

    def __init__(self, page):
        row, cols = panels.TEAM_SHIRTS
        self.attributes = None
        self.faces = [page.write(row, col, 1) for col in cols]

    def set_strips(self, attributes):
        self.attributes = None if attributes is None else tuple(attributes)
        for face, attribute in zip(self.faces, self.attributes or (7, 7, 7)):
            face.setText("☻", attribute & 0x7F)

    def set_unknown(self):
        self.attributes = None
        for face in self.faces:
            face.setText("")

    def text(self):
        return " ".join(face.text() for face in self.faces)


class PanelTeamCard(PanelPage):
    """The original's card of a team: 63 x 18 cells. [confirmed: 1771:157D `draw_team_panel`, t156-033-team-tactics.png, m244-team-info-2030.png] The values are in the
    country's colour: white for the manager's own, its continent's for another. The names are those of `s04_country.CountryCard`. `match_context`: in a match the
    performance's bars are lit too."""
    COLS, ROWS = panels.CARD_COLS, panels.CARD_ROWS
    LINES = ("defence system", "protection", "offside", "positioning", "possession", "passing", "tackling", "marking")

    def __init__(self, *, match_context=False):
        super().__init__(panels.team_card(), "teamCard")
        self.match_context = match_context
        places = self.places = {name: self.write(row, col, cols, right=right) for name, (row, col, cols, right) in panels.TEAM_VALUES.items()}
        self.name, self.continent = places["name"], places["continent"]
        self.team = {"status": places["status"], "manager": places["manager"]}
        self.strip_view = TeamShirts(self)
        self.shape = {"skill": places["skill"], "formation": places["formation"], "strips": self.strip_view}
        self.ranks = {name: places[name] for name in ("world", "continental", "top_world", "top_continental")}
        self.skills, self.performance = TeamBars(self, panels.TEAM_SKILLS), TeamBars(self, panels.TEAM_PERFORMANCE)
        self.performance_heading = self.performance
        lines = {name: self.write(row, panels.TEAM_TACTIC_AT, panels.TEAM_TACTIC_COLS, right=True) for name, row in zip(self.LINES, panels.TEAM_TACTIC_ROWS)}
        self.lines = lines
        self.tactics, self.defaults = ({name: lines[name] for name in names} for names in (self.LINES[:3], self.LINES[3:]))
        self.averages = CardValues({"caps": places["caps"], "age": places["age"]})
        self.characteristics = TeamTraits(self)
        self.card = None

    def set_card(self, card, average=None, *, managed=True):
        """`card`: goal2.game.country_card.card's fields, or the native snapshot's. What a route does not know is left empty; a manager's skill can be *unknown*."""
        from goal2.game.country_card import NOT_DECODED
        self.card = card
        own = country_ink(card["continent"], False)
        ink = self.ink = 15 if managed else own
        known = lambda value: "" if value in (None, NOT_DECODED) else str(value)
        self.lead(*panels.TEAM_VALUES["name"][:3], card["name"])
        self.name.setText(card["name"], ink)
        self.team["status"].setText(known(card.get("status")), ink)
        self.team["manager"].setText(card["manager"] or "", ink)
        self.shape["skill"].setText(known(card.get("skill")), ink)
        self.shape["formation"].setText(card["formation"], ink)
        for name, rank in self.ranks.items():
            rank.setText(known(card.get(name)), ink)
        self.continent.setText(card["continent"], own)
        if "strips" in card:
            self.strip_view.set_strips(card["strips"])
        else:
            self.strip_view.set_unknown()
        for pairs in (card["team_tactics"], card["player_defaults"]):
            for name, word in pairs:
                self.lines[name].setText(word, ink)
        self.skills.set_panel(card.get("team_skills"))
        self.performance.set_panel(card.get("performance") if self.match_context else None)
        traits = card.get("characteristics")
        self.characteristics.ink = ink
        self.characteristics.set_panel(traits)
        for number in traits["numbers"] if traits else ():
            self.averages.values[number["field"]].setText(number["text"], ink)


class CountryRow(Clickable):
    """A country of the list: its name with the original's dashes after it, and a word of goal2's beside the list."""
    chosen = Signal(int)

    def __init__(self, page, index):
        super().__init__("panelStripRow")
        self.index, self.on, self.page = index, False, page
        self.row = panels.LIST_ROW + index
        self.name = page.write(self.row, panels.LIST_AT, panels.LIST_COLS, 15)
        self.mark = page.write(self.row, panels.STRIP_AT - 10, 9, 14, right=True)
        self.cells = [self.name, self.mark]
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        page.put(self, panels.LIST_AT, self.row, panels.LIST_COLS)

    def set(self, name, attribute, mark=""):
        self.page.lead(self.row, panels.LIST_AT, panels.LIST_COLS, name)
        self.name.setText(name, attribute)
        self.mark.setText(mark)
        self.setAccessibleName("; ".join(filter(None, (name, mark))))

    def texts(self):
        return [self.name.text(), self.mark.text()]

    def set_on(self, on):
        self.on = bool(on)
        self.name.light(panels.LIST_COLS if on else 0)


class MatchText:
    """A match on a page's own cells: the first side up to the `v`, the second after it, the goals about it. [confirmed: 1771:77C3 `draw_fixture_row`, 1771:76FA]"""
    NAME = 15

    def __init__(self, page, row, home, versus, away):
        self.page, self.row, self.home, self.away = page, row, home, away
        self.first, self.second = page.write(row, home, self.NAME, right=True), page.write(row, away, self.NAME)
        self.versus = page.write(row, versus, 1, 5)
        self.goals = page.write(row, versus - 3, 3, right=True), page.write(row, versus + 1, 3)

    def set(self, first="", second="", score=None, inks=(14, 14)):
        self.page.leaders[self.row, self.home] = (0, self.NAME - len(first)) if first else (0, 0)
        self.page.leaders[self.row, self.away] = (len(second), self.NAME) if second else (0, 0)
        self.first.setText(first, inks[0])
        self.second.setText(second, inks[1])
        self.versus.setText("v" if first else "")
        for text, number in zip(self.goals, score or ("", "")):
            text.setText(number, goals_ink(score))
        self.page.changed()

    def texts(self):
        return [self.first.text(), "v" if not self.goals[0].text() else f"{self.goals[0].text()}–{self.goals[1].text()}", self.second.text()]

    def isHidden(self):
        return not self.first.text()


def kit_ink(kits, team):
    """A side's colour on the sheets: its shirt's, of the sixteen. [confirmed: 0791:1073]"""
    shirt = getattr(kits, "shirt", None)
    return shirt[team] if shirt is not None else next((number for number, tone in enumerate(INK) if tone.lower() == kits.colour(team).lower()), 7)


class PanelClock(PanelText):
    """The minutes left in the original's large digits. [confirmed: 0791:054C]"""

    def __init__(self, page):
        super().__init__(page, 0, panels.CLOCK_AT[0], 0, 3)
        self.left = None

    def show_left(self, left):
        self._set(left=left)

    def digits(self):
        return "" if self.left is None else str(self.left)

    def cells(self):
        return panels.clock(self.left)


class MatchBand:
    """What stands on the band over a match: the sides in their shirts' colours with their goals, the kind of match, the last three lines of the commentary and the
    clock. [confirmed: 0791:A841 `draw_setup_screen`, 0791:0691 `draw_score`]"""

    def __init__(self, page, names, kits, kind):
        self.kits, home = kits, 1
        self.names = [page.write(row, panels.BAND_NAME_AT, 15, kit_ink(kits, team)) for row, team in zip(panels.BAND_NAMES, (home, 1 - home))]
        for text, team in zip(self.names, (home, 1 - home)):
            text.setText(names[team].upper())
        self.goals = [page.write(row, panels.BAND_SCORE_AT, 2, 0x70, right=True) for row in panels.BAND_NAMES]
        self.kind = page.write(0, panels.BAND_KIND_AT, panels.BAND_EVENT_COLS - 1, 5)
        self.kind.setText(kind.upper())
        self.events = [page.write(row, panels.BAND_EVENTS_AT, panels.BAND_EVENT_COLS) for row in (1, 2, 3)]
        self.clock = PanelClock(page)

    def show(self, score, recent=(), left=None, *, plain=12):
        """`score`: by team; `recent`: (words, team or None), the newest last; `plain`: the colour of a line of neither side."""
        for text, team in zip(self.goals, (1, 0)):
            text.setText(score[team])
        for text, (words, team) in zip(self.events, [*recent][-3:] + [("", None)] * 3):
            text.setText(words, plain if team not in (0, 1) else kit_ink(self.kits, team))
        self.clock.show_left(left)


def goals_ink(score):
    """The colour of a result: white for a win of the first side, magenta of the second, brown for a draw. [confirmed: 1771:76FA, `score_colour`]"""
    return 7 if score is None else 6 if score[0] == score[1] else 15 if score[0] > score[1] else 13


class PageTab(Clickable):
    """A box of the sheet with words in it, lit when it is the page's choice."""

    def __init__(self, page, place, words, handler):
        super().__init__("panelStripRow")
        row, col, cols = place
        self.words, self.on, self.lit = words, False, page.write(row, col, cols)
        self.cols = cols
        self.clicked.connect(handler)
        page.put(self, col, row, cols)
        self.setAccessibleName(words)

    def set_on(self, on):
        self.on = bool(on)
        self.lit.light(self.cols if on else 0)


class MatchRow(Clickable):
    """A match of a list: the first side up to the `v`, the second after it, each with the original's dashes, the goals beside the `v`, the kind, a word of goal2's
    and the mark. [confirmed: 1771:7812 `draw_silent_fixture_row`, 1771:76FA, t156-224-fixture-list.png, t156-041-round1-results.png]"""
    chosen = Signal(int)

    def __init__(self, page, index, *, tick=False):
        super().__init__("panelStripRow")
        self.index, self.on, self.page, self.row = index, False, page, panels.LIST_FIRST + index
        write = lambda place, right=False, attribute=7: page.write(self.row, *place, attribute, right)
        self.first, self.second = write(panels.MATCH_HOME, True), write(panels.MATCH_AWAY)
        self.versus, self.goals = write((panels.MATCH_V, 1), attribute=5), (write((panels.MATCH_V - 3, 3), True), write((panels.MATCH_V + 1, 3)))
        self.kind, self.said = write(panels.MATCH_KIND), write((panels.MATCH_SAID, 18))
        self.tick = write((panels.MATCH_TICK, 1), attribute=14) if tick else None
        self.lit = write((panels.MATCH_LIT_AT, panels.MATCH_LIT_COLS))
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        page.put(self, panels.MATCH_LIT_AT, self.row, panels.MATCH_LIT_COLS)

    def set(self, first, second, kind, *, said="", tick="", score=None, inks=(14, 14), kind_ink=7, said_ink=7):
        """`score`: the first side's goals and the second's, or None before the match. The winner's side gives their colour."""
        (row, home, cols), (_, away, _) = (self.row, *panels.MATCH_HOME), (self.row, *panels.MATCH_AWAY)
        for col, dashes in ((home, (0, cols - len(first)) if first else (0, 0)), (away, (len(second), cols) if second else (0, 0))):
            self.page.leaders[row, col] = dashes
        self.first.setText(first, inks[0])
        self.second.setText(second, inks[1])
        self.versus.setText("v" if first else "")
        goals = score or ("", "")
        ink = goals_ink(score)
        for text, number in zip(self.goals, goals):
            text.setText(number, ink)
        self.kind.setText(kind, kind_ink)
        self.said.setText(said, said_ink)
        if self.tick is not None:
            self.tick.setText(tick)
        self.setAccessibleName(" ".join(filter(None, (first, f"{goals[0]} v {goals[1]}" if score else "v", second, kind, said, "will be watched" if tick else ""))))
        self.page.changed()

    def texts(self):
        score = "v" if not self.goals[0].text() else f"{self.goals[0].text()} - {self.goals[1].text()}"
        return [self.tick.text() if self.tick is not None else "", self.first.text(), score, self.second.text(), self.kind.text(), self.said.text()]

    def set_on(self, on):
        self.on = bool(on)
        self.lit.light(panels.MATCH_LIT_COLS if on else 0)

    def hide(self):
        self.set("", "", "")
        self.set_on(False)
        super().hide()


class PanelCountries:
    """The sixteen countries at the page's right, and above them the ranking in use, lit in the original's own words."""

    def __init__(self, page, choose):
        self.rows = [CountryRow(page, index) for index in range(16)]
        for row in self.rows:
            row.chosen.connect(choose)
        self.order = {continental: page.write(row, col, cells) for continental, (row, col, cells) in panels.LIST_ORDER.items()}
        self.continental = None

    def show_order(self, continental):
        self.continental = continental
        for order, words in self.order.items():
            words.light(words.cols if order == continental else 0)


def country_ink(continent, managed):
    """[confirmed: 1771:0E24 `country_colour`] White for a manager's own country, its continent's colour for another. `continent`: its name or its number."""
    from goal2.game.country_card import CONTINENTS
    number = continent if continent in CONTINENTS else next((number for number, name in CONTINENTS.items() if name == continent), 1)
    return 15 if managed else panels.CONTINENT_COLOUR[number]


class TeamTacticLine(Clickable):
    """One of the team's eight lines, which the player can choose: lit when it is the cursor's. [confirmed: 1771:1981] `other` is what Enter makes of it."""
    chosen = Signal(int)

    def __init__(self, card, index, name):
        super().__init__("panelStripRow")
        self.index, self.name, self.value, self.other, self.on = index, name, card.lines[name], "", False
        row = panels.TEAM_TACTIC_ROWS[index]
        self.lit = card.write(row, panels.TEAM_TACTIC_AT, panels.TEAM_TACTIC_COLS)
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        card.put(self, panels.TEAM_TACTIC_AT, row, panels.TEAM_TACTIC_COLS)

    def set(self, texts, _colours=None):
        self.value.setText(texts[1])
        self.other = texts[2] if len(texts) > 2 else ""
        self.setAccessibleName(f"{texts[0]} {texts[1]}")

    def texts(self):
        return [self.name, self.value.text(), self.other]

    def set_on(self, on):
        self.on = bool(on)
        self.lit.light(panels.TEAM_TACTIC_COLS if on else 0)


class TacticLine(Clickable):
    """A line of the card's tactics that the player can choose: lit when it is the cursor's. [confirmed: 1771:4B61, t156-030-player-tactics.png]"""
    chosen = Signal(int)

    def __init__(self, card, index, name):
        super().__init__("panelStripRow")
        self.card, self.index, self.label = card, index, name
        self.lit = PanelText(card, panels.CARD_TACTICS + index, panels.CARD_TACTIC_AT, panels.CARD_TACTIC_COLS)
        self.clicked.connect(lambda: self.chosen.emit(self.index))
        card.put(self, panels.CARD_TACTIC_AT, panels.CARD_TACTICS + index, panels.CARD_TACTIC_COLS)

    def set(self, texts):
        self.card.tactics.values[self.label].setText(texts[1])

    def texts(self):
        return [self.label, self.card.tactics.values[self.label].text()]

    def set_on(self, on):
        self.on = bool(on)
        self.lit.light(panels.CARD_TACTIC_COLS if on else 0)


class FootNote(CellPara):
    """What a screen says, on its page's row `row`; more than a line takes the rows above too, and what stands there (`over`) makes way. A third line, which
    only the longest refusals have, stands on the closing line of the card."""
    MOST = 3

    def __init__(self, page, row, cols, over=()):
        self.place = None
        super().__init__("", "sub")
        colour(self, theme.VALUE)
        palette = self.palette()
        palette.setColor(self.backgroundRole(), QColor(theme.GROUND))
        self.setPalette(palette)
        self.setAutoFillBackground(True)
        self.over = over
        page.put(self, 0, row, cols)
        self.place = page, row, cols

    def setText(self, words):
        super().setText(words)
        if self.place is None:
            return
        page, row, cols = self.place
        more = min(self.MOST, max(1, len(self.lines(round(cols * cell_w(self)))))) - 1
        page.move(self, 0, row - more, cols, 1 + more)
        self.raise_()
        for widget in self.over:
            widget.setVisible(not more)


class PanelOption(Option):
    """An option in a box that the sheet draws: the widget is the box's cells, so a click anywhere in it counts, and only the words are lit, as the original's.
    With `boxed=False` it is a line of words alone. `pad`: the cells beside the words that are lit with them."""

    def __init__(self, screen, text, handler, key=None, enter=None, *, boxed=True, pad=0):
        Clickable.__init__(self, "panelOption")
        self.screen, self.handler, self.key, self.boxed, self.pad = screen, handler, key, boxed, pad
        self.enter = enter if enter is not None else text
        layout = QHBoxLayout(self)
        side = theme.CELL_W * (boxed + pad)
        layout.setContentsMargins(side, 0, 0 if pad else side, 0)
        layout.setSpacing(0)
        self.text_label = CellLabel(text, "optionText")
        layout.addWidget(self.text_label)
        layout.addStretch(1)
        self.setProperty("on", False)
        self.clicked.connect(lambda: screen.activate(self))
        if pad:
            self.set_on(False)

    def set_on(self, on):
        super().set_on(on)
        if self.pad:                                       # the menu's words are grey, the desk's cyan [confirmed: t156-042-match-menu.png, t156-013-hub.png]
            colour(self.text_label, theme.GROUND if on else theme.TEXT_NORMAL)

    def paintEvent(self, event):
        if self.property("on"):
            edge = cell_w(self) if self.boxed else 0
            words = min((len(self.text_label.text()) + 2 * self.pad) * cell_w(self), self.width() - 2 * edge)
            top = row_px(self) if self.boxed else 0
            painter = QPainter(self)
            painter.fillRect(round(edge), top, round(words), row_px(self), QColor(theme.HIGHLIGHT))
            painter.end()


class PanelBanner(Cells):
    """The competition's banner in the original's letters, with the year and the phase in their places. [confirmed: 1771:5AC4; t156-013-hub.png,
    m244-world-qualifying-a.png] Where there is no competition the name alone stands there."""

    COLS, ROWS = panels.BANNER_COLS, panels.BANNER_ROWS

    def __init__(self):
        super().__init__(self.COLS, self.ROWS, "panelBanner")
        self.page = PanelPage(panels.banner(1), "bannerPage")
        self.put(self.page, 0, 0, self.cols, self.rows)
        self.year = self.text("", "bright", 0, 0, 4)
        self.phase = self.text("", "sub", 0, 0, 10)
        colour(self.phase, theme.VALUE)
        self.host = self.text("", "sub", 0, 0, 15)
        colour(self.host, theme.VALUE)
        self.plain = self.text("", "sub", 0, 1, self.cols)
        colour(self.plain, theme.TITLE_BANNER)
        self.kind, self._text = None, ""

    def show_banner(self, competition, fallback, *, phase_colour=None):
        """`competition`: the model's {'year', 'name', 'phase', 'host'}, or None (`fallback` names it)."""
        from goal2.desktop.model import CHAMPIONSHIPS, WORLD_CUP
        name = competition["name"] if competition else fallback
        self.kind = "world" if competition and name == WORLD_CUP else next((number for number, title in CHAMPIONSHIPS.items() if competition and title == name), None)
        year, phase = (str(competition["year"]), competition["phase"]) if competition else ("", "")
        self._text = f"{year} {name}".strip() + (f" · {phase}" if phase else "")
        drawn = self.kind is not None
        if drawn:
            self.page.show_sheet(panels.banner(self.kind))
        self.page.setVisible(drawn)
        self.plain.setText("" if drawn else self._text)
        host = competition.get("host", "") if drawn else ""
        for label, words, place in zip((self.year, self.phase, self.host), (year, phase, host), panels.banner_places(self.kind) if drawn else ((0, 0),) * 3):
            label.setText(words if drawn else "")
            self.move(label, place[1], place[0], label.cols())
        self.page.lead(0, panels.banner_places("world")[2][1], 15 if host else 0, host)
        colour(self.phase, phase_colour or theme.VALUE)

    def text(self, *args, **kwargs):
        """With no arguments, the banner as one line; with arguments, `Cells.text`."""
        return super().text(*args, **kwargs) if args or kwargs else self._text


__all__ = ["INK", "FootNote", "PanelBanner", "PanelCard", "PanelOption", "PanelPage", "PanelStrip", "PanelStripRow", "PanelText", "TacticLine"]
