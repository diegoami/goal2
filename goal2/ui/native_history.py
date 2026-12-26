"""[designed: T170bz; T417] S13 over the committed native history, on the original's screen."""

from goal2.ui import panels
from goal2.ui.panel_parts import PanelPage
from goal2.ui.s13_history import HistoryScreen


SEASON_FIELDS = ('season', 'competition', 'won', 'drawn', 'lost', 'for', 'against', 'best')
VENUES = ('home', 'away', 'neutral')
EMPTY = '—'


class Line:
    """The words of a row of the page, in order: what a test reads."""

    def __init__(self, label, *texts):
        self.label, self.written = label, texts

    def texts(self):
        return [*([self.label] if self.label is not None else []), *(text.text() for text in self.written)]


class NativeHistoryScreen(HistoryScreen):
    """[designed: owner, 2026-12-26, #1241; T417; confirmed: 1771:1D5C `country_record_screen`, m244-history.png] The original's page of a country's history.
    `others`: what Enter opens, the list of every country, from your own country's page. [T404, #1230; confirmed: opengoal2 98663526,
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

    def _build(self):
        view = self.model
        page = self.area = PanelPage(panels.history(), 'historyBody')
        self.body_layout.addWidget(page, 1)
        own = panels.country_ink(view['country'])

        def write(row, col, words, cols=None, ink=own, right=False):
            text = page.write(row, col - cols + 1 if right else col, cols or len(str(words)), ink, right)
            text.setText(words)
            return text

        top, ends = panels.HISTORY_RUNS
        # the view's columns go from left to right: home, away and all, each now and then the top
        self.statistics = [Line(label, *(write(top + i, end, count, 3, right=True) for end, count in zip(sorted(ends), counts)))
                           for i, (label, counts) in enumerate(view['statistics'].items())]
        rows, ends = panels.HISTORY_REACHED
        self.successes = [Line(label, *(write(row, end, count, 3, right=True) for end, count in zip(ends, view['successes'][key])))
                          for row, label, key in zip(rows, ('WC', 'CH'), ('world_cup', 'championship'))]
        top, season_at, cup_at, ends, (best_at, best_cols) = panels.HISTORY_SEASON
        self.season_rows = []
        for i, result in enumerate(view['results']):
            row = top + i
            self.season_rows.append(Line(
                None, write(row, season_at, result['season'], ink=3), write(row, cup_at, result['competition'], ink=7 if result['competition'] == 'WC' else own),
                *(write(row, end, result[name], 2, right=True) for end, name in zip(ends, SEASON_FIELDS[2:7])),
                write(row, best_at + best_cols - 1, result['best'], best_cols, right=True)))
        self.scorers, self.caps = (
            [Line(None, write(top + i, name_at, one['name'], 15, ink), write(top + i, end, one['count'], 3, ink, right=True)) for i, one in enumerate(view[key])]
            for (top, name_at, end), key, ink in ((panels.HISTORY_SCORERS, 'top_scorers', 7), (panels.HISTORY_CAPS, 'top_caps', 5)))
        rows, columns = panels.HISTORY_RECORDS
        self.records = [Line(venue, *(self._record(page, write, row, col, kind, venue) for kind, col in zip(('wins', 'defeats'), columns)))
                        for row, venue in zip(rows, VENUES)]
        page.lead(*panels.HISTORY_COUNTRY, 15, view['name'])
        self.country = write(*panels.HISTORY_COUNTRY, view['name'], 15, 15)

    def _record(self, page, write, row, col, kind, venue):
        """The score about the page's `v`, the opponents after it; an empty record leaves the `v` alone. [confirmed: 1771:76FA, 1771:1D5C]"""
        record = self.model['records'][kind][venue]
        if record is None:
            return write(row, col + 4, '', 1)
        if record['score'] is not None:
            first, second = record['score']
            ink = 6 if first == second else 15 if first > second else 13
            write(row, col - 1, first, 2, ink, right=True)
            write(row, col + 1, second, 2, ink)
        name = ' '.join(record['opponents'])
        page.lead(row, col + 4, 15, name)
        return write(row, col + 4, name, 21, panels.country_ink(record['countries'][0]) if record['countries'] else 7)

    def shown_texts(self):
        return [tuple(row.texts()) for row in self.season_rows]

    def lines(self):
        return [('season', tuple(str(row[field]) for field in SEASON_FIELDS)) for row in self.model['results']]
