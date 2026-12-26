"""T406 (#1229; the owner, 2026-12-26): the fixture list shows the whole stage, and a mark on a match of a later round waits for its round.

[confirmed: opengoal2 98663526, src/pascal/news.pas, `choose_matches_to_watch` 000E:0000: from `next_fixture` to `fixture_end - 1`]
"""
import unittest

from goal2.core.views import Memory, native_round_fixtures, native_stage_fixtures
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.tests import requires
from goal2.tests.test_native_fixture_watch_t354 import second_round


def image_of(state):
    return Image.from_state(state, engine_tables.load())


def next_computer_match(state):
    """The first match of two other countries after the coming round, before the manager's second own match."""
    image = image_of(state)
    country, = image.managed_countries()
    later = [row for row in native_stage_fixtures(image, country) if not row['coming']]
    return next(row['fixture_id'] for row in later if not row['own'])


def two_rounds(state):
    """Under PyPy: a mark set two rounds ahead; what the season asks to watch in each of two presses, and the mark in between."""
    from goal2.game.native_fixture_watch import toggle_fixture_watch
    from goal2.game.season_worker import SeasonWorker
    number = next_computer_match(state)
    marked = toggle_fixture_watch(state, number)['state']
    seen, marks = [], []
    for _ in range(2):
        worker, request = SeasonWorker(), [0]

        def ask(action, **fields):
            request[0] += 1
            return worker.dispatch(dict(op='season', action=action, request=request[0], **fields))
        ask('open', state=marked, watch=True)
        answer = ask('press')
        asked = []
        while answer['observation']['status'] == 'match':
            match = worker.session.pending_match
            asked.append((match.opts['index'], match.side is None))
            ask('configure', frames=True)
            quick = False
            while True:
                part = ask('next', count=32)
                if part['decision'] is not None:
                    ask('answer', decision=part['decision'], answer={})
                elif part['frames'] and not quick:
                    ask('quick')
                    quick = True
                if part['exhausted']:
                    break
            answer = ask('resume')
        seen.append(asked)
        marked = answer['state']
        row = {row['fixture_id']: row for row in native_stage_fixtures(image_of(marked), image_of(marked).managed_countries()[0])}.get(number)
        marks.append(None if row is None else row['watch'])
        if answer['observation']['status'] != 'complete':
            break
    return dict(number=number, seen=seen, marks=marks)


class Listing(unittest.TestCase):
    def test_the_stage_is_every_match_to_come_and_the_round_its_first_part(self):
        image = image_of(second_round())
        country, = image.managed_countries()
        memory = Memory(image)
        stage, coming = native_stage_fixtures(image, country), native_round_fixtures(image, country)
        self.assertEqual([row['fixture_id'] for row in coming], [2, 3, 4, 5])
        self.assertEqual([row['fixture_id'] for row in stage if row['coming']], [2, 3, 4, 5])
        self.assertEqual([{k: v for k, v in row.items() if k != 'coming'} for row in stage[:4]], coming)
        to_come = [n for n in range(memory.game(0x26, 2), memory.game(0x28, 2)) if memory.fixture(n)['kind'] and memory.fixture(n)['mark'] >= 0xFE]
        self.assertEqual([row['fixture_id'] for row in stage], to_come)
        self.assertGreater(len(stage), 100)
        self.assertGreater(sum(row['own'] for row in stage), 1)
        self.assertTrue(all(row['watch'] for row in stage if row['own']))

    def test_a_later_match_can_be_marked_and_your_own_later_match_cannot(self):
        from goal2.game.native_fixture_watch import toggle_fixture_watch, verify_fixture_watch_edit
        state = second_round()
        number = next_computer_match(state)
        result = toggle_fixture_watch(state, number)
        verify_fixture_watch_edit(image_of(state), image_of(result['state']))
        country, = image_of(state).managed_countries()
        rows = {row['fixture_id']: row for row in native_stage_fixtures(image_of(result['state']), country)}
        self.assertTrue(rows[number]['watch'] and not rows[number]['coming'])
        own = next(n for n, row in rows.items() if row['own'] and not row['coming'])
        for refused in (own, max(rows) + 1):
            with self.subTest(refused=refused), self.assertRaises(ValueError):
                toggle_fixture_watch(state, refused)

    def test_the_web_apps_list_stays_the_round(self):
        from goal2.desktop.native_desk_fixtures import read
        from goal2.game.season_publication import SeasonCampaign
        campaign = SeasonCampaign(second_round())
        self.assertEqual([row['fixture_id'] for row in read(campaign)['rows']], [2, 3, 4, 5])
        self.assertGreater(len(read(campaign, whole_stage=True)['rows']), 100)


@requires.need(slow=True)
class Rounds(unittest.TestCase):
    def test_a_mark_two_rounds_ahead_is_kept_and_offered_in_its_round(self):
        from goal2.tests.pypy_engine import call
        result = call(__name__ + ':two_rounds', second_round())
        self.assertEqual(len(result['seen']), 2)
        self.assertNotIn((result['number'], True), result['seen'][0])
        self.assertIs(result['marks'][0], True)
        self.assertIn((result['number'], True), result['seen'][1])
        self.assertIsNone(result['marks'][1])


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class Screen(unittest.TestCase):
    def setUp(self):
        from goal2.tests.test_ui_native_desk_play_t170bc import Play
        self.play = Play()
        self.addCleanup(self.play.doCleanups)
        self.play.setUp()
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.game.season_publication import SeasonCampaign
        self.desk = self.play.window.open_career(NativeSaveOwner(SeasonCampaign(second_round())))
        self.desk.fixture_list()
        self.screen = self.play.window.current()

    def line(self):
        """Where the ruled line is drawn: the row on screen above it, or None."""
        return self.screen.round_end() if self.screen._round_edge() else None

    def test_the_line_stands_under_your_next_match_and_moves_with_the_list(self):
        from PySide6.QtCore import Qt
        screen, key = self.screen, self.play.key
        self.assertGreater(len(screen.items), 100)
        self.assertEqual((self.line(), screen.shown_rows()[3][5]), (3, 'your match'))
        self.assertIn('then the rest of the stage', screen.heading())
        ((_, top, _, bottom),) = screen._round_edge()
        self.assertEqual((top, bottom), (screen.rows[3].geometry().bottom(),) * 2)
        for _ in range(17):
            key(Qt.Key.Key_Down)
        self.assertEqual((screen.top, self.line()), (2, 1))
        key(Qt.Key.Key_PageDown)
        self.assertIsNone(self.line())
        key(Qt.Key.Key_End)
        self.assertEqual(screen.index, len(screen.items) - 1)
        key(Qt.Key.Key_Home)
        self.assertEqual(self.line(), 3)

    def test_enter_marks_a_match_of_a_later_round(self):
        from PySide6.QtCore import Qt
        screen = self.screen
        n = next(i for i, row in enumerate(screen.items) if not row['coming'] and not row['own'])
        for _ in range(n):
            self.play.key(Qt.Key.Key_Down)
        self.assertFalse(screen.items[n]['watch'])
        self.play.key(Qt.Key.Key_Return)
        self.play.until(lambda: screen.job is None)
        self.assertTrue(screen.items[n]['watch'])
        self.assertEqual((screen.index, screen.shown_rows()[n - screen.top][0]), (n, '✓'))


if __name__ == '__main__':
    unittest.main()
