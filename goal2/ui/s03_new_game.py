"""S03 New game: how many managers, and the optional starting year.

[designed: owner, 2026-11-03, #526; docs/design/ui-2026-11, S03 and its mockup s03-new-game.html; T163, #537]
- The six numbers, 1 chosen. The design keeps the original's 1 to 6 managers, hot seat [owner decision 5]; the
  Python route has one manager, so 2 to 6 are shown, marked *coming later*, and choosing one only says so (#551).
- One optional field, the starting year [owner decision 9]: empty means the PC clock's year, as the original takes
  it. Either way the original's rule applies: the start year is the year + 1, rounded up to even, and its first
  stage is 2 (continental qualifying) when the start year is divisible by 4, else 5 (World Cup qualifying)
  [confirmed: NG-9, docs/assumptions.md]. The screen shows the start year and its first competition before Enter.
  The stage and its words are the model's own (`campaign.opening_calendar`, `model.STAGES`).
- **←→** number, **Tab** to the year field, **Enter** accept, **Esc** back to S02. A busy line shows while the game is
  prepared (the original's HANG ON A TICK, T156-R1 step 2).

[confirmed: title-player-count.png] The original asks the number on the title page itself: *How many players* and
the six numbers in the tagline's band, the magenta *Use ↔ to choose number, ◄┘ to select* at the foot, the credits
kept. [designed: owner, 2026-12-02, #1035; T294] goal2 asks it on the same page (goal2/ui/title_page.py); the step,
its explanation, the optional year and the screen's message sit in the gap the original leaves empty.
"""
from __future__ import annotations

import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QProgressBar

from goal2.desktop.model import STAGES
from goal2.game.campaign import CampaignError, opening_calendar
from goal2.ui import theme
from goal2.ui.screen import Clickable, Screen, set_para
from goal2.ui.start_look import refresh

MANAGERS = 6
# [confirmed: NG-9] the years DOS's clock answers (AH=2Ah); the original checks none, so goal2 takes the same range
DOS_YEARS = (1980, 2099)
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def clock_year() -> int:
    """The PC clock's year, as the original reads the DOS date. [confirmed: NG-9]"""
    return datetime.date.today().year


def start_year(year: int) -> int:
    """The original's start year from the clock's year: + 1, rounded up to even. [confirmed: NG-9, 1771:9B85]"""
    start = year + 1
    return start + start % 2


def first_competition(start: int) -> str:
    """The start year's first stage in the model's words, by `campaign.opening_calendar`."""
    return STAGES[opening_calendar(start)[1]]


class NewGameScreen(Screen):
    GRID = True   # [designed: owner, #667; T214]
    title = "new game · step 1 of 3"
    pre_game = True
    escape_text = "back to title"
    shows_title_bar = False   # [designed: #673, T263]

    def __init__(self, window, *, back="back to title"):
        self.escape_text = back  # [designed: #799] Name the screen actually underneath S03.
        super().__init__(window)
        self.chosen = 1
        self.prepare_job = None
        self.bind((Qt.Key.Key_Left,), "", lambda: self.choose(self.chosen - 1), captions=("←",), shown=False)
        self.bind((Qt.Key.Key_Right,), "", lambda: self.choose(self.chosen + 1), captions=("→",), shown=False)
        self.bind((), "number", None, captions=("←", "→"))
        self.bind((Qt.Key.Key_Tab,), "starting year", self.toggle_year, captions=("Tab",))
        esc = next(b for b in self.bindings if Qt.Key.Key_Escape in b.keys)
        self.bindings.remove(esc)
        self.bindings.append(esc)
        self._refresh_bar()
        self.key_bar.setStyleSheet(f"#keyLabel {{ color: {theme.VALUE}; }}")
        self._build()
        self.set_enter("Accept", self.accept)
        self._show()

    def _build(self):
        """[confirmed: title-player-count.png; designed: owner, 2026-12-02, #1035; T294] The title page with the
        question and the six numbers in the first band, the step's frame in the gap and the cue on the last row."""
        from goal2.ui.cells import Cells, CellLabel, CellPara
        from goal2.ui.cell_parts import CellLineField
        from goal2.ui.country_parts import framed
        from goal2.ui.squad_card import colour
        from goal2.ui.title_page import GAP_AT, TitlePage
        body = Cells(theme.COLS, theme.ROWS - self.KEY_ROWS, "newGameBody")
        self.body_layout.addWidget(body,1)
        page = self.page = TitlePage(body, prompt_style="hint")
        self.corner, self.copyright, self.banner, self.credits = page.corner, page.copyright, page.banner, page.credits
        # [confirmed: title-player-count.png] the cyan question and the numbers, the chosen one highlighted
        question = CellLabel("How many managers?", "titleBrand")
        question.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.banner.put(question, 0, 0, 30, 2)
        self.digits=[]
        for n in range(1,MANAGERS+1):
            digit=Clickable("digit")
            digit.setStyleSheet("border: none;")
            layout=QHBoxLayout(digit)
            layout.setContentsMargins(0,0,0,0)
            text=CellLabel(str(n),"digitText" if n==1 else "digitLater")
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(text)
            digit.clicked.connect(lambda n=n:self.choose(n))
            self.banner.put(digit,31+(n-1)*4,0,3,2)
            self.digits.append(digit)
        later = self.banner.text("2 to 6: coming later","muted",56,0,30)
        later.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.banner.move(later, 56, 0, 30, 2)
        # [designed: T263, T294] the step, its explanation, the optional year and the message in the gap
        frame,inner=framed(self.title,78,7)
        inner.put(CellPara("Each manager takes a country of their own; they play in turn at the desk, and the "
                           "country and name steps repeat for each.","sub"),0,0,78,2)
        inner.put(CellPara("Starting year\n(optional)","muted"),0,2,14,2)
        self.year_field=CellLineField(4,on_click=self.toggle_year)
        inner.put(self.year_field,15,2,7)
        self.year_note=CellPara("","sub")
        inner.put(self.year_note,23,2,55,2)
        self.note_box=Cells(78,3,"newGameNote")
        self.note=CellPara("","value")
        self.note_box.put(self.note,0,0,78,2)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Preparing the 128 countries")
        self.progress.setStyleSheet(
            f"QProgressBar {{ border: 1px solid {theme.FRAME}; background: {theme.GROUND}; }} "
            f"QProgressBar::chunk {{ background: {theme.HEADING}; }}")
        self.note_box.put(self.progress, 0, 1, 78, 2)
        self.progress.hide()
        inner.put(self.note_box,0,4,78,3)
        body.put(frame, 6, GAP_AT, 78, 8)
        # [designed: #1141] Keep the browse and select cue in cyan, with yellow key descriptions.
        self.navigation_hint = page.prompt
        colour(self.navigation_hint, theme.HEADING)

    # What the screen shows.
    def year(self):
        """The start year the field gives (None while it holds no usable year), and the words that say so."""
        typed = self.year_field.text
        clock = clock_year()
        if not typed:
            year, source = clock, "the PC clock's year, as the original"
        elif len(typed) == 4 and DOS_YEARS[0] <= int(typed) <= DOS_YEARS[1]:
            year, source = int(typed), "your year"
        else:
            return None, f"a year from {DOS_YEARS[0]} to {DOS_YEARS[1]}, or empty for the PC clock's year ({clock})"
        start = start_year(year)
        try:
            words = first_competition(start)
        except CampaignError as exc:   # every start year of the rule is even, so this is not expected
            return None, str(exc)
        return start, f"{source}: the game starts in {start} with {words}"

    def _show(self, note=None):
        for n, digit in enumerate(self.digits, start=1):
            digit.setProperty("on", n == self.chosen)
            refresh(digit)
        self.year_field.placeholder = str(clock_year())
        self.year_field.set_text(self.year_field.text)
        self.navigation_hint.setText("Type a year · Tab to finish editing" if self.year_field.active
                                     else "Use ←→ to choose a number · Enter to accept")
        _, words = self.year()
        set_para(self.year_note, words)
        if note is None and self.chosen > 1:
            note = self.later()
        self.note_plain = note or ""
        set_para(self.note, self.note_plain)
        self.note_box.setVisible(bool(note))

    def later(self):
        return (f"{WORDS[self.chosen].capitalize()} managers are coming later (#551): goal2 plays one manager for now. "
                "Choose 1.")

    def start_year_shown(self):
        """What the screen says of the start year now."""
        return self.year_note.text()

    def note_text(self):
        return self.note_plain if self.note_box.isVisible() else ""

    # The keys.
    def choose(self, n):
        if self.prepare_job is not None:
            return
        self.chosen = max(1, min(n, MANAGERS))
        self._show()

    def toggle_year(self):
        if self.prepare_job is not None:
            return
        self.year_field.set_active(not self.year_field.active)
        self._show()

    def type_text(self, key, text) -> bool:
        """While the year field is active, digits and Backspace edit it."""
        if not self.year_field.active:
            return False
        if key == Qt.Key.Key_Backspace:
            self.year_field.backspace()
        elif text and text.isdigit() and len(text) == 1:
            self.year_field.type(text)
        else:
            return False
        self._show()
        return True

    def handle_key(self, key):
        return self.prepare_job is not None or super().handle_key(key)

    def accept(self):
        """Enter prepares the country list while the new-game screen stays responsive."""
        if self.prepare_job is not None:
            return None
        if self.chosen > 1:
            self._show(self.later())
            return None
        start, words = self.year()
        if start is None:
            self._show(f"The starting year cannot be used: type {words}.")
            return None
        from goal2.ui.s04_country import Job, prepare_country_browser

        path = self.window_.target.goal_dat
        self.note_box.move(self.note, 0, 0, 78, 1)
        self._show("Preparing the 128 countries…")
        self.progress.show()
        self.set_enter('', self.accept)
        self.prepare_job = Job(self, lambda: prepare_country_browser(path, start),
                               lambda job: self.countries_ready(start, job))
        return None

    def countries_ready(self, start, job):
        from goal2.ui.s04_country import CountryScreen

        self.prepare_job = None
        self.progress.hide()
        self.note_box.move(self.note, 0, 0, 78, 2)
        self.set_enter('Accept', self.accept)
        if self.window_.current() is not self:
            return None
        if job.error is not None:
            if not isinstance(job.error, (OSError, RuntimeError, ValueError)):
                raise job.error
            self._show(str(job.error))
            return None
        self._show()
        return self.window_.push(CountryScreen(self.window_, start, prepared=job.result))

    def wait(self):
        """Wait for the prepared country list in tests and non-interactive captures."""
        if self.prepare_job is not None:
            self.prepare_job.wait()

    def shown(self):
        self._show()
