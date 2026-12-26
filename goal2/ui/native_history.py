"""[designed: T170bz] The accepted S13 frame with committed native history."""

from PySide6.QtCore import Qt

from goal2.ui import theme
from goal2.ui.cell_parts import CellTableRow
from goal2.ui.cells import FittedCellLabel
from goal2.ui.country_parts import framed
from goal2.ui.s13_history import RECORDS, HistoryScreen


SEASON_FIELDS = ('season', 'competition', 'won', 'drawn', 'lost', 'for', 'against', 'best')
VENUES = ('home', 'away', 'neutral')
EMPTY = '—'


class NativeHistoryScreen(HistoryScreen):
    """`others`: what Enter opens, the list of every country, from your own country's page. [T404, #1230; confirmed: opengoal2 98663526,
    news.pas, the main menu's item 4, `country_list_screen(3)`; manage.pas, 1771:25EA ff.] The original shows your own history first and the
    list after the next key; Enter there shows the history of the country under the bar."""
    GRID = True

    def __init__(self, window, view, others=None, back=None):
        if back is not None:
            self.escape_text = back
        super().__init__(window, view)
        if others is not None:
            self.set_enter('Other countries', others)

    def _country_name(self):
        return self.model['name']

    def _build_panels(self, body):
        view = self.model
        self.statistics = self._table(
            body, 'statistics', (13, 0, 52, 7), (22, 5, 5, 5, 5, 5, 5),
            ('', 'now', 'top', 'now', 'top', 'now', 'top'),
            [(label, *counts) for label, counts in view['statistics'].items()],
            groups=(('home', 22), ('away', 32), ('all', 42)),
        )
        self.successes = self._table(
            body, 'successes', (66, 0, 24, 7), (8, 4, 4, 4, 4),
            ('', '1st', '2nd', '3rd', '4th'),
            [('WC', *view['successes']['world_cup']), ('CH', *view['successes']['championship'])],
        )
        self.season_rows = self._table(
            body, f"results · {self._country_name()}", (0, 7, 44, 14), (8, 4, 3, 3, 3, 3, 3, 17),
            ('season', '', 'W', 'D', 'L', 'F', 'A', 'best place'),
            [cells for _, cells in self.lines()],
        )
        self.scorers = self._table(body, 'top scorers', (45, 7, 22, 14), (17, 5), ('player', 'goals'),
                                   [(row['name'], row['count']) for row in view['top_scorers']])
        self.caps = self._table(body, 'top caps', (68, 7, 22, 14), (17, 5), ('player', 'caps'),
                                [(row['name'], row['count']) for row in view['top_caps']])
        self.records = self._table(
            body, 'records', RECORDS, (8, 26, 26), ('venue', 'wins', 'defeats'),
            [(venue, self._record('wins', venue), self._record('defeats', venue)) for venue in VENUES],
        )

    def _record(self, kind, venue):
        record = self.model['records'][kind][venue]
        if record is None:
            return EMPTY
        score = '–'.join(map(str, record['score'])) if record['score'] is not None else EMPTY
        return f"{score}  {' '.join(record['opponents'])}"

    @staticmethod
    def _table(body, title, geometry, widths, headings, values, *, groups=()):
        col, row, cols, rows = geometry
        frame, inner = framed(title, cols, rows - 1)
        heading_row = int(bool(groups))
        for label, at in groups:
            cell = inner.text(label, 'sub', at, 0, 10)
            cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
        align = (None,) + (Qt.AlignmentFlag.AlignHCenter,) * (len(widths) - 1)
        header = CellTableRow(-1, widths, aligns=align, plain=True, label_type=FittedCellLabel)
        header.set(headings, (theme.HEADING,) * len(widths))
        header.setCursor(Qt.CursorShape.ArrowCursor)
        inner.put(header, 0, heading_row, cols)
        content = []
        for line, data in enumerate(values, heading_row + 1):
            item = CellTableRow(-1, widths, aligns=align, plain=True, label_type=FittedCellLabel)
            item.set(tuple(map(str, data)), (theme.TEXT_BRIGHT,) * len(widths))
            item.setCursor(Qt.CursorShape.ArrowCursor)
            inner.put(item, 0, line, cols)
            content.append(item)
        if not values:
            inner.text(EMPTY, 'sub', 0, heading_row + 1, cols)
        body.put(frame, col, row, cols, rows)
        return content

    def shown_texts(self):
        return [tuple(row.texts()) for row in self.season_rows]

    def lines(self):
        return [('season', tuple(str(row[field]) for field in SEASON_FIELDS)) for row in self.model['results']]
