"""S05 Bulletin: THE SOCCER BULLETIN, page *n of m*, Enter (any key) for the next page and then on.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S05 and its mockup s05-bulletin.html] The original's
three newspaper pictures: the tallest front page in the middle and a story on each side. A page is the shape today's
bulletins have (goal2/core/views.py `bulletin`, goal2/desktop/bulletin_page.py): `{"left", "middle", "right"}`, each
`{"masthead": str, "lines": [str]}`; an optional `"tag"` labels a page (the screenshot's stand-ins say so).
[confirmed: F032/E038, views.BULLETIN_PANELS; T156-R1 steps 11–12, 200, 317]

[designed: owner, #509; T170au] The page consumes supplied stories. The native match-day entry can supply
verified news cells after a round. `Window.open_career` shows the screen whenever its caller supplies pages.
"""
from __future__ import annotations

from PySide6.QtCore import Qt

from goal2.ui import panels
from goal2.ui.panel_parts import PanelPage
from goal2.ui.screen import Clickable, Screen


class BulletinScreen(Screen):
    GRID = True   # [designed: owner, #667; T216]
    title = "news"
    shows_title_bar = False
    escape_text = None   # [confirmed: T156-R1 steps 11–12] the bulletin goes forward only

    def __init__(self, window, pages, then):
        super().__init__(window)
        self.pages, self.then, self.index = list(pages), then, 0
        # [designed: owner, 2026-12-26, #1241; T422; confirmed: 000E:038E, bulletin.png] The original's three papers; the stories take the place of their rows of print.
        page = self.area = PanelPage(panels.news(), "bulletinBody")
        self.body_layout.addWidget(page, 1)
        self.count = page.write(0, 60, 29, 15, right=True)
        self.tag = page.write(25, 0, 90, 14)
        self.stories = {}
        self.advance_plate = plate = Clickable("panelStripRow")
        plate.setAccessibleName("hit any key")
        plate.clicked.connect(self.next_page)
        page.put(plate, 36, 24, 14)
        self.set_enter("Next page", self.next_page)
        self._show()

    def _show(self):
        page = self.pages[self.index]
        for texts in self.stories.values():
            for text in texts:
                self.area.texts.remove(text)
        self.stories = {}
        for paper, (first, start, width, ink) in panels.NEWS_PAPERS.items():
            lines = page[paper]["lines"]
            self.stories[paper] = []
            for row, words in zip(page[paper].get("rows") or range(first, first + len(lines)), lines):
                blank = self.area.write(row, start, width, ink)                    # the line's row has no print of the sheet left
                blank.setText(" " * width)
                text = self.area.write(row, panels.news_line(paper, words), width + 2, ink)
                text.setText(words)
                self.stories[paper] += [blank, text]
        self.count.setText(f" FRONT PAGE · {self.index + 1} OF {len(self.pages)}")
        self.tag.setText(page.get("tag", ""))
        self.area.changed()

    def story(self, paper):
        """What a paper says, a line a row."""
        return [text.text() for text in self.stories[paper][1::2]]

    def count_text(self) -> str:
        return self.count.text().strip()

    def next_page(self):
        """The next page; after the last, on (`then`)."""
        if self.index + 1 < len(self.pages):
            self.index += 1
            self._show()
            return None
        return self.then()

    def handle_key(self, key) -> bool:
        """Any key turns the page, as the original's news (F1 still opens the help)."""
        if key == Qt.Key.Key_F1:
            return super().handle_key(key)
        if key in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            return False
        self.next_page()
        return True
