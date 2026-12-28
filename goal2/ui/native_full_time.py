"""[designed: T401; #1220, #1221, #1222] The end of a match as the original runs it, and the boards of a watched computer match.

[confirmed: opengoal2 98663526, src/pascal/matchday.pas, `run_match` 0791:F1F6; t156-192, t156-193, t156-198, t156-310, t156-316] After the
final whistle: the board (S20), after R too; on Enter or Esc the match menu (S15) with *exit* in the place of *play*; the summary question,
after a watched match only; the table of the group after a competitive match; then the round. Any other key at the board goes on
without the menu. The pitch does not come back.
[confirmed: the same file, `pre_half_sequence` 0791:9A32] A match of two other countries has the board at half time and at full time
too. Its menu comes only on Enter or Esc.
"""
from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtCore import Qt

from goal2.game.memory_names import overlay
from goal2.ui.cells import CellPara, Cells
from goal2.ui.native_half_time import NativeBenchStopScreen, keep_replay_setting
from goal2.ui.native_review import match_board
from goal2.ui.s15_match_menu import MenuScreen
from goal2.ui.screen import Screen

FRIENDLY = 1   # [confirmed: globals.pas, `friendly`] the kind of a fixture that has no table


def tournament_view(window, image, name_intent):
    """The tournament a match's memory holds: after the whistle the match counts in it [confirmed: F1F6, `update_group_tables`]."""
    from goal2.core.views import display_player_names
    from goal2.desktop.core_names import resolver_for
    from goal2.desktop.native_tournament import read_image
    with display_player_names(resolver_for(image, window.target.goal_dat, name_intent)):
        return read_image(image)


def open_tournament(window, image, name_intent):
    from goal2.ui.native_tournament import NativeTournamentScreen
    return window.push(NativeTournamentScreen(window, tournament_view(window, image, name_intent)))


class HangOn(Screen):
    """What stands while the engine works on a round: before its first page [T436], and between the match and its last results. The corner, and the original's words
    [confirmed: t156-002-hang-on-a-tick.png, t156-267-quick-hang-on.png]."""
    GRID = True
    title = 'round'
    escape_text = None
    shows_title_bar = False
    waits_for = "The other matches of the round are being played."

    def __init__(self, window):
        super().__init__(window)
        from goal2.ui.corner_block import CornerBlock
        from goal2.ui.s17_pitch import HANG_ON
        body = Cells(90, 26, 'hangOn')
        self.body_layout.addWidget(body, 1)
        body.put(CornerBlock(), 0, 0, CornerBlock.COLS, CornerBlock.ROWS)
        self.head = body.text(HANG_ON, 'h1', CornerBlock.COLS + 1, 1, 60)
        self.detail = CellPara(self.waits_for, 'sub')
        body.put(self.detail, CornerBlock.COLS + 1, 3, 90 - CornerBlock.COLS - 2, 4)


class Ending:
    """The steps after the final board, the same for a managed match and a watched computer match. The user says what `quick`,
    `state`, `data`, `names` and `board_of_the_whistle()` are, and `finished()` hands the match back."""

    asked = False
    cover = None

    def stand_by(self, image):
        """The match's screens are done: something else than the pitch stands there from now on, and the owner of the match day shows the
        table over it at once, while the match is handed back."""
        self.cover = self.window().push(HangOn(self.window()))
        self.pitch.leaving = True
        if self.on_leave is not None:
            self.on_leave(self.pitch, image, self.cover)

    def handed_back(self):
        if self.on_leave is None:
            self.window().remove(self.cover)

    def full_board(self):
        """The board first; Enter or Esc leaves it for the menu, any other key goes on."""
        board = self.push_board(any_key=lambda: self.after_board(menu=False), onward=lambda _: self.after_board(menu=True),
                                onward_text='Match menu')
        return board

    def after_board(self, *, menu):
        window = self.window()
        window.pop()
        if menu:
            return self.open_menu()
        return self.leave()

    def leave_menu(self):
        """S15's *exit*, or its Esc."""
        self.window().pop()
        return self.leave()

    def leave(self):
        """[confirmed: F1F6, `if (quick = 0) and ask_do_you_want('to save the match summary to disk')`] once, then the match goes back."""
        if self.asked or self.pitch.controller.quick:
            return self.finished()
        self.asked = True
        return self.push_board(save_summary=True, onward=lambda _: self.after_question())

    def after_question(self):
        self.window().pop()
        return self.finished()


class NativeFullTimeScreen(Ending, NativeBenchStopScreen):
    """The managed match's `post_match` decision. This page is S15's *players*: both twenties with their performance, to look at only
    [confirmed: F1F6 sets `tactics_locked` before the menu]."""
    GRID = True
    uses_substitutions = False
    renames = False   # [designed] the original's F2 works here too; the engine takes a new name at a stop of the match only (`NAME_CONTEXTS`)
    title = 'Full time'
    primary_label = ''
    statistics_phase = 'full'
    menu_phase = 'full'
    time_label = 'full time'
    _board_shown = False
    opens_when_read = True

    def __init__(self, pitch, waiting, on_leave=None):
        self.on_leave = on_leave
        super().__init__(pitch, waiting)

    def window(self):
        return self.window_

    def build_controls(self):
        super().build_controls()
        for binding in [b for b in self.bindings if b.keys and b.keys[0] in (self.team_tactics_key, Qt.Key.Key_Space)]:
            self.bindings.remove(binding)   # nothing to play on with, and no tactics to change
        self._refresh_bar()

    def tactics_available(self, data):
        return False

    def refresh_controls(self):
        super().refresh_controls()
        self.budget.setText('')

    def exit_review(self):
        pass   # Enter on this page: the match is left from the menu

    def first_shown(self):
        if not self._board_shown and self.available():
            self._board_shown = True
            self.full_board()

    def push_board(self, **options):
        return self._open_board(**options)

    def open_menu(self):
        return super().escape()

    def finished(self):
        from goal2.engine.original_match.image import Image
        self.phase = 'exiting'
        self.stand_by(Image.from_memory_component(self.state.mem))
        self.pitch.answer_native(self.decision, {'post_match_exit': True})

    def update_review(self):
        if self.phase != 'exiting':
            return super().update_review()
        if self.driver.pending:
            return False
        if self.waiting_here():   # refused: the match still waits at its end, and the page says why
            self.pitch.leaving = False
            while self.window_.current() is not self:
                self.window_.pop()
            self.retry(self.driver.message)
            return False
        self.phase = 'finished'
        self.window_.remove(self)
        self.handed_back()
        return True


class WatchedStop(Ending):
    """The half time or the end of a computer match the player watches: the boards, and a menu to look at. No page of its own: the
    pitch is under them until the match goes on."""

    def __init__(self, pitch, phase, on_leave=None):
        self.pitch, self.stop, self.on_leave = pitch, phase, on_leave
        self.driver = pitch.controller.driver
        self.day = self.state = self.data = self.names = None
        self.done = False
        self.phase = 'reading'
        self.driver.request_watched_view()

    def window(self):
        return self.pitch.window_

    def failed(self, message):
        self.done = True

    def update_review(self):
        if self.phase == 'reading' and not self.driver.pending:
            view = self.driver.watched_view
            if view is None:
                raise ValueError(self.driver.message or 'The watched match could not be read.')
            self.phase = 'shown'
            self.show(view)
        return self.done

    def show(self, view):
        self.image, self.sides = view.image, view.sides
        model = self.pitch.model
        self.state = view.display_state(model.state)
        self.data = overlay(model.goaldat, self.state.mem, explicit=self.driver.name_intent)
        self.names = tuple(self.data.country_names[country] for country in view.sides)
        if self.stop == 'full':
            return self.full_board()
        # [designed: T401] After R the engine is past half time when the board is read, so the menu's elevens would be later ones: there the
        # quick-result board, which needs only the events, goes on with any key.
        quick = self.pitch.controller.quick
        return self.push_board(any_key=self.go_on, onward=lambda _: self.go_on() if quick else self.after_board(menu=True),
                               onward_text='Continue' if quick else 'Match menu')

    def push_board(self, **options):
        final = None
        if self.stop == 'full':
            final = next(event['data'] for event in reversed(self.driver.events) if event['kind'] == 'full_time')
        return self.window().push(match_board(self.pitch, self.stop, self.state, self.data, self.names, self.sides,
                                              final_board=final, **options))

    def open_menu(self):
        return self.window().push(MenuScreen(self.window(), WatchedMenuDay(self), self.stop, score=self.score()))

    def score(self):
        return self.pitch.controller.shown()[-1]['score']

    def go_on(self):
        """The board, or the menu, closes and the second half begins."""
        self.window().pop()
        self.driver.play_second_half()
        self.done = True

    def finished(self):
        self.stand_by(self.image)
        self.handed_back()
        self.done = True


class WatchedMenuDay:
    """What S15 needs of a computer match: both sides to look at."""
    bench = None

    def __init__(self, stop):
        controller = stop.pitch.controller
        self.stop = stop
        self.fixture = SimpleNamespace(side_a=stop.sides[0], side_b=stop.sides[1])
        self.kind_name = controller.display.kind
        self.model = SimpleNamespace(state=stop.state, goaldat=stop.data, held_prematch=True, home=lambda fixture: fixture.side_b,
                                     prematch_kits=lambda _: controller.kits)

    @property
    def replay_auto(self):
        return self.stop.pitch.replay_auto

    def set_replay_auto(self, enabled):
        keep_replay_setting(self.stop.pitch, self.stop.window(), enabled)

    def open_tournament(self):
        return open_tournament(self.stop.window(), self.stop.image, self.stop.driver.name_intent)

    def moment(self, phase):
        from goal2.game.match_board import moment
        return moment(self.stop.pitch.controller, phase)

    def show_stats(self, _menu):
        return self.stop.push_board()

    def play(self, _menu):
        return self.stop.go_on()

    def exit(self):
        return self.stop.leave_menu()
