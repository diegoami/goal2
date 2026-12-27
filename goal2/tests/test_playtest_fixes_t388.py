"""[designed: T388] What the owner's playtest of 0.2.0 found on the native match day (#1201, #1202, #1203, and the captain page's mark)."""
import unittest

from goal2.core.views import Memory, native_round_fixtures
from goal2.engine.original_match.image import GAME_PTR, Image
from goal2.game import engine_tables
from goal2.game.native_fixture_watch import toggle_fixture_watch
from goal2.game.season_publication import SeasonCampaign
from goal2.tests import pypy_engine, requires
from goal2.tests.test_prematch_preview_t170s import reference_raw

COUNTRY = 7   # the reference career's managed country


def at_round(start):
    """The reference career with the calendar moved on to fixture `start`, as `test_native_fixture_watch_t354.second_round`."""
    image = Image.from_bytes(reference_raw())
    at = image.far(GAME_PTR) + 0x26
    image.memory[at:at + 2] = start.to_bytes(2, 'little')
    return image.state(engine_tables.load())


def fixtures(image):
    memory = Memory(image)
    return [memory.fixture(n) for n in range(memory.game(0x26, 2), memory.game(0x28, 2))]


def rivals(image):
    """The other countries of the managed group: every opponent of a match of the managed country that is no friendly."""
    return {country for row in fixtures(image) if COUNTRY in (row['a'], row['b']) and row['kind'] > 1
            for country in (row['a'], row['b'])} - {COUNTRY}


def a_long_round():
    """(the state, its rows) at the career's longest coming round that holds a match of two group rivals."""
    image = Image.from_bytes(reference_raw())
    own = [row['number'] for row in fixtures(image) if COUNTRY in (row['a'], row['b'])]
    group = rivals(image)
    best = None
    for start in own[:-1]:
        state = at_round(start + 1)
        rows = native_round_fixtures(Image.from_state(state, engine_tables.load()), COUNTRY)
        if any({row['first'], row['second']} <= group for row in rows) and (best is None or len(rows) > len(best[1])):
            best = state, rows
    return best


class Ticks(unittest.TestCase):
    """#1201: the list's ticks and the stored marks."""

    def test_the_matches_of_the_managed_group_start_marked_to_be_watched_and_no_other(self):
        """[confirmed: goal2-archaeology F023, 1771:6617 `mark_group_fixtures_managed`] What the playtest took for a second tick:
        the stage builder marks every match of the managed country's group, before the player opens the list."""
        image = Image.from_bytes(reference_raw())
        group = rivals(image)
        self.assertEqual(len(group), 3)
        others = [row for row in fixtures(image) if COUNTRY not in (row['a'], row['b'])]
        marked = {row['number'] for row in others if row['mark'] == 0xFE}
        self.assertEqual(marked, {row['number'] for row in others if {row['a'], row['b']} <= group and row['kind'] > 1})
        self.assertEqual(len(marked), 6)

    def test_a_tick_changes_its_own_row_of_a_long_round_and_no_other(self):
        """Write and read are of the same fixture, at both ends of the list, at a match that starts ticked and through the middle."""
        state, first = a_long_round()
        self.assertGreater(len(first), 60)
        preset = next(i for i, row in enumerate(first) if row['watch'] and not row['own'])
        for index in sorted({0, 1, 17, len(first) // 2, len(first) - 2, preset}):
            row = first[index]
            self.assertFalse(row['own'])
            with self.subTest(row=index + 1, fixture=row['fixture_id']):
                edited = toggle_fixture_watch(state, row['fixture_id'])['state']
                after = native_round_fixtures(Image.from_state(edited, engine_tables.load()), COUNTRY)
                expected = [dict(r, watch=not r['watch'], mark=not r['mark']) if r is row else r for r in first]
                self.assertEqual(after, expected)


class Job:
    """The tick's job, answered at once with the real edit: the pipe is not this test's subject."""
    operation = 'fixture_watch'

    def __init__(self, campaign, number):
        self.reply = dict(toggle_fixture_watch(campaign.state, number), revision=campaign.revision)

    def poll(self):
        return 'fixture_watch', self.reply

    def cancel(self):
        pass


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class List(unittest.TestCase):
    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, until, key = _Window.setUp, _Window.close_window, _Window.until, _Window.key
    del _Window

    def test_the_tick_stays_on_its_row_while_the_list_scrolls_and_the_note_names_the_group(self):
        from PySide6.QtCore import Qt
        from goal2.desktop.native_save_owner import NativeSaveOwner
        from goal2.ui.s11_fixtures import FixturesScreen
        state, rows = a_long_round()
        owner = NativeSaveOwner(SeasonCampaign(state))
        owner.start_fixture_watch = lambda number: Job(owner.campaign, number)
        screen = self.window.push(FixturesScreen(self.window, owner))
        self.assertEqual([row['fixture_id'] for row in screen.items[:len(rows)]], [row['fixture_id'] for row in rows])
        rows = list(screen.items)      # [T406] the coming round, then the rest of the stage
        ticked = {row['fixture_id'] for row in rows if row['watch']}
        index = next(i for i, row in enumerate(rows) if not row['watch'] and i)
        for _ in range(index):
            self.key(Qt.Key.Key_Down)
        self.key(Qt.Key.Key_Return)
        self.until(lambda: screen.job is None, check_failures=False)
        ticked.add(rows[index]['fixture_id'])

        def seen(screen):
            """The ticked fixtures as the rows read, from the first page to the last and back."""
            found = {}
            # [T406] the whole stage is hundreds of rows: a row at a time over the first forty, then by pages to the end and back
            pages = len(rows) // 8
            for step, presses in ((Qt.Key.Key_Home, 1), (Qt.Key.Key_Down, 40), (Qt.Key.Key_PageDown, pages), (Qt.Key.Key_PageUp, pages),
                                  (Qt.Key.Key_Down, 40)):
                for press in range(presses):
                    self.key(step)
                    if step == Qt.Key.Key_Down and press % 8 and press != presses - 1:
                        continue   # a page is sixteen rows: every row is read at least twice
                    for place, shown in enumerate(screen.shown_rows()):
                        item = screen.items[screen.top + place]
                        self.assertEqual((shown[1], shown[3]), (item['first_name'], item['second_name']))
                        found.setdefault(item['fixture_id'], set()).add(bool(shown[0]))
            self.assertEqual(set(found), {row['fixture_id'] for row in rows})
            self.assertTrue(all(len(states) == 1 for states in found.values()), 'no row changes while the list scrolls')
            return {number for number, states in found.items() if states == {True}}

        self.assertEqual(seen(screen), ticked)
        self.window.pop()
        self.assertEqual(seen(self.window.push(FixturesScreen(self.window, owner))), ticked)
        from goal2.ui.cells import CellPara
        notes = [label.text() for label in screen.findChildren(CellPara)]
        self.assertTrue(any("Your group's matches start ticked" in text for text in notes), notes)


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class Offers(unittest.TestCase):
    """#1202: R against the substitution offers of 0791:8062."""

    def setUp(self):
        from goal2.data.goaldat import load
        from goal2.tests.test_native_pitch_t170ad import WindowControls
        WindowControls.setUpClass()
        self.case = WindowControls('test_quick_never_answers_decisions_and_delivers_once')
        self.case.pause_controls = self.case.opportunity_controls = True
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.case.model.goaldat = load((requires.CACHE / 'GOAL.DAT').read_bytes())
        self.case.owner.managed_country = COUNTRY
        self.number = 2

    def offer(self, keeper=False):
        """The engine stops at an offer; returns its decision number."""
        from goal2.tests.test_native_driver_t170ac import event
        from goal2.tests.test_native_opportunity_t170am import sample
        self.number += 1
        self.packet = sample(keeper)
        self.packet['preview']['decision'] = self.number
        self.case.owner.batch(events=[event('decision', self.packet['data'])], decision=self.number, total=self.number + 1)
        self.case.tick()
        return self.number

    def read(self):
        from goal2.tests.test_stopped_view_t170af import respond
        self.assertEqual(self.case.owner.sent[-1], ('stopped_preview', {'decision': self.number}))
        respond(self.case.owner, self.packet)
        self.case.tick()

    def take_r(self):
        self.assertEqual(self.case.owner.sent[-1], ('quick', {}))
        self.case.owner.reply('quick', quick=True)
        self.case.tick()

    def answers(self):
        return [(v['decision'], v['answer']) for name, v in self.case.owner.sent if name == 'answer']

    def answered(self):
        self.case.owner.reply('answer')
        self.case.tick()

    def test_after_r_every_offer_is_passed_with_no_notice_no_line_and_no_wait(self):
        from PySide6.QtCore import Qt
        case = self.case
        case.key(Qt.Key.Key_R)
        case.tick()
        self.take_r()
        for minute in range(5):
            number = self.offer()
            self.assertFalse(case.screen.stop_box.open)
            self.assertIsNone(case.screen.opportunity)
            self.assertEqual(self.answers()[-1], (number, {'opportunity': 'timeout'}))
            self.assertEqual(len(self.answers()), minute + 1)
            self.answered()
        self.assertFalse(any('OPPORTUNITY' in line for line in case.screen.lines), case.screen.lines)
        self.assertEqual((case.failures, case.decisions), ([], []))

    def test_a_refused_pass_is_asked_again_and_then_offers_the_retry(self):
        """The review's R1: the stop stayed, with nothing shown and nothing sent again."""
        from PySide6.QtCore import Qt
        case = self.case

        def refuse():
            case.owner.number += 1
            case.owner.queue.put(('season_error', dict(request=case.owner.number, error='Refused.', lost=False)))
            case.tick()
        case.key(Qt.Key.Key_R)
        case.tick()
        self.take_r()
        number = self.offer()
        refuse()
        self.read()
        self.assertEqual(self.answers(), [(number, {'opportunity': 'timeout'})] * 2)
        refuse()
        self.assertIn('Retry', case.screen.enter_action[0])
        case.key(Qt.Key.Key_Return)
        self.read()
        self.assertEqual(len(self.answers()), 3)
        self.answered()
        self.assertIsNone(case.screen.opportunity)
        self.assertEqual(case.failures, [])

    def test_r_at_an_open_offer_passes_it_and_goes_to_the_engine(self):
        from PySide6.QtCore import Qt
        case = self.case
        case.tick()
        number = self.offer()
        self.read()
        self.assertTrue(case.screen.stop_box.open)
        case.key(Qt.Key.Key_R)
        self.assertFalse(case.screen.stop_box.open)
        self.assertEqual(self.answers(), [(number, {'opportunity': 'timeout'})])
        self.assertEqual(case.screen.result_binding.text, 'HANG ON A TICK')
        self.answered()
        case.tick()
        self.take_r()
        self.assertEqual(case.owner.sent.count(('quick', {})), 1)
        self.assertEqual(case.failures, [])

    def test_r_while_the_offer_is_being_read_is_not_lost(self):
        from PySide6.QtCore import Qt
        case = self.case
        case.tick()
        number = self.offer()
        case.key(Qt.Key.Key_R)
        self.assertTrue(case.screen.controller.quick)
        self.read()
        self.assertFalse(case.screen.stop_box.open)
        self.assertEqual(self.answers(), [(number, {'opportunity': 'timeout'})])
        self.answered()
        case.tick()
        self.take_r()

    def test_a_missing_goalkeeper_still_stops_after_r_and_r_does_not_close_it(self):
        from PySide6.QtCore import Qt
        case = self.case
        case.key(Qt.Key.Key_R)
        case.tick()
        self.take_r()
        number = self.offer(keeper=True)
        self.read()
        self.assertTrue(case.screen.stop_box.open)
        case.key(Qt.Key.Key_R)
        self.assertTrue(case.screen.stop_box.open)
        self.assertEqual(self.answers(), [])
        case.key(Qt.Key.Key_Return)
        self.assertEqual(self.answers(), [(number, {'opportunity': 'accept'})])

    def asked(self, wanted=True):
        """What Enter's request, or its cancel at the paused bench, leaves behind (`_advance_pitch_request`)."""
        self.case.screen.controller.driver.choices.append(('pause', {'edit_only': True, 'request_substitution': wanted}))

    def test_the_players_own_request_is_offered_once_after_r_whether_made_before_it_or_since(self):
        """[designed: owner, 2026-12-23, #1204]"""
        from PySide6.QtCore import Qt
        for before in (True, False):
            with self.subTest(before=before):
                case = self.case
                if before:
                    self.asked()
                    case.key(Qt.Key.Key_R)
                    case.tick()
                    self.take_r()
                else:
                    self.asked()
                    case.tick()
                number = self.offer()
                self.read()
                self.assertTrue(case.screen.stop_box.open)
                self.assertEqual(case.screen.stop_box.opportunity_timer.interval(), 4000)
                case.screen.stop_box.opportunity_timer.timeout.emit()
                self.assertEqual(self.answers()[-1], (number, {'opportunity': 'timeout'}))
                self.answered()
                case.tick()
                case.tick()
                for _ in range(2):
                    number = self.offer()
                    self.assertIsNone(case.screen.opportunity)
                    self.assertEqual(self.answers()[-1], (number, {'opportunity': 'timeout'}))
                    self.answered()
                self.assertEqual(case.failures, [])

    def test_r_at_the_own_requests_offer_passes_it_and_a_cancelled_or_used_request_is_not_offered(self):
        from PySide6.QtCore import Qt
        case = self.case
        self.asked()
        case.key(Qt.Key.Key_R)
        case.tick()
        self.take_r()
        number = self.offer()
        self.read()
        case.key(Qt.Key.Key_R)
        self.assertEqual(self.answers()[-1], (number, {'opportunity': 'timeout'}))
        self.answered()
        case.tick()
        driver = case.screen.controller.driver
        for after in (lambda: self.asked(False), lambda: driver.choices.append(('half_time', {'substitutions': [[1, 2]]}))):
            self.asked()
            after()
            number = self.offer()
            self.assertIsNone(case.screen.opportunity)
            self.assertEqual(self.answers()[-1], (number, {'opportunity': 'timeout'}))
            self.answered()

    def test_without_r_an_offer_is_shown_every_time(self):
        """[confirmed: 0791:8062, 7FCF; designed: owner, #636] At normal pace the original's repeats stay the player's."""
        case = self.case
        case.tick()
        for _ in range(2):
            self.offer()
            self.read()
            self.assertTrue(case.screen.stop_box.open)
            case.screen.stop_box.answer(None)
            self.answered()
            case.tick()

    def test_r_at_the_other_sides_notice_dismisses_it_and_is_r(self):
        from PySide6.QtCore import Qt
        from goal2.tests.test_native_driver_t170ac import event
        case = self.case
        case.tick()
        notice = event('substitution', dict(team=1, off=1, on=2, off_name='A', on_name='B'))
        case.screen.controller.notice = notice
        case.screen.show_stop('notice', 'SUBSTITUTION', '', lambda key: case.screen.dismiss())
        case.key(Qt.Key.Key_R)
        self.assertFalse(case.screen.stop_box.open)
        self.assertIsNone(case.screen.controller.notice)
        self.assertTrue(case.screen.controller.quick)

    def test_the_feed_and_the_headline_print_the_engines_goal_line_letter_for_letter(self):
        """#1203. [confirmed: the commentary template 38 of the original's memory] `**** GOAL **** by`: the feed adds the minute only.
        The report's GDAL is the VGA font's square O; this keeps the words the engine's."""
        from goal2.engine.original_match.image import names_and_templates
        image = Image.from_bytes(reference_raw())
        template = names_and_templates(Memory(image).read_bytes, image.DS, image.far)[1][38]
        self.assertEqual(template, '**** GOAL **** by\x01')
        text = template.replace('\x01', ' Poulsen')
        screen = self.case.screen
        screen.controller.shown = lambda: [dict(kind='commentary', minute=59, score=(1, 0), data=dict(text=text, team=0))]
        screen.refresh()
        self.assertEqual(screen.lines[-1], '59′ ' + text)
        self.assertEqual(' '.join(screen.commentary.lines()), '59′ ' + text)
        self.assertEqual(screen.band.events[0].text(), text)


@requires.need(modules=('PySide6',), files=('GOAL.DAT',))
class TakersMark(unittest.TestCase):
    from goal2.tests.test_native_choices_t170ak import Window as _Window
    setUp, show_choice, reply_read = _Window.setUp, _Window.show_choice, _Window.reply_read
    del _Window

    def test_the_takers_page_names_the_man_a_player_marks(self):
        """The same card as the bench's: the flag of a mark of the player's own says neither zone nor man."""
        from unittest.mock import patch
        from goal2.game.stopped_view import StoppedMatchView
        from goal2.engine.original_match.image import PLAYER_SIZE, PLAYERS_PTR
        image = Image.from_bytes(reference_raw())
        players = image.players()
        named, zone, picked = [w for w in image.squad(COUNTRY)[:11] if players[w][6] >= 2][:3]
        target, other = image.squad(19)[8:10]
        for word in (named, zone):   # the flag of a mark of the player's own, in his record
            image.memory[image.far(PLAYERS_PTR) + PLAYER_SIZE * word + 16] |= 0x40
        marks = {named: target, picked: other}
        with patch.object(Image, 'from_bytes', lambda raw: image), \
             patch.object(StoppedMatchView, 'marking_word', lambda view, word: marks.get(word, 0)):
            screen = self.show_choice('set_piece', role=2)
        pick = next(card['mark'] for card in screen.cards if card['id'] == picked)
        self.assertIn(self.case.model.goaldat.player_names[other], pick)
        self.assertFalse(pick.endswith(' P'), "the engine's own pick is not the player's")
        self.assertEqual(next(c['mark'] for c in screen.cards if c['id'] == zone), 'Protect zone P')
        mark = next(card['mark'] for card in screen.cards if card['id'] == named)
        self.assertIn(self.case.model.goaldat.player_names[target], mark)
        self.assertTrue(mark.endswith(' P'), mark)


@requires.need(slow=True, modules=('PySide6',), files=('GOAL.DAT',))
class RealMatch(unittest.TestCase):
    """#1202 in the real native match day under PyPy: a pending request, then R."""

    from goal2.tests.test_native_match_day_t170at import Window as _Window
    setUp, close_window, dispose, until, key, kickoff, open_match_day = (
        _Window.setUp, _Window.close_window, _Window.dispose, _Window.until, _Window.key, _Window.kickoff,
        _Window.open_match_day)
    del _Window

    def test_a_pending_request_is_offered_once_after_r_and_the_match_is_the_originals_with_no_key(self):
        from PySide6.QtCore import Qt
        from goal2.ui.native_half_time import NativeBenchStopScreen, NativeHalfTimeScreen
        from goal2.ui.native_review import NativeReviewScreen
        from goal2.ui.s16_choose import ChooseScreen
        from goal2.ui.s20_board import BoardScreen

        self.kickoff()
        pitch = self.day.pitch
        driver = pitch.controller.driver
        self.until(lambda: driver.frames)
        sent, send = {}, driver._send

        def recording(action, **values):
            if action in ('pause', 'quick'):
                sent.setdefault(action, (len(driver.frames), len(driver.events)))
            send(action, **values)
        driver._send = recording
        self.key(Qt.Key.Key_Return)
        self.until(lambda: any(values.get('request_substitution') for _, values in driver.choices) and not pitch._pitch_request)
        self.key(Qt.Key.Key_R)
        shown = []

        def step():
            current = self.window.current()
            if current is pitch and pitch.stop_box.open:
                if pitch.stop_box.timed and driver.waiting is not None and driver.waiting['decision'] not in shown:
                    shown.append(driver.waiting['decision'])   # left alone: it ends by itself
                elif not pitch.stop_box.timed:
                    self.key(Qt.Key.Key_Return)
            elif isinstance(current, ChooseScreen):
                self.key(Qt.Key.Key_C)
            elif isinstance(current, (NativeHalfTimeScreen, NativeBenchStopScreen)) and current.phase == 'ready':
                shown.extend([] if isinstance(current, NativeHalfTimeScreen) else [type(current).__name__])
                self.key(Qt.Key.Key_Space)
            elif isinstance(current, BoardScreen):
                self.key(Qt.Key.Key_N if current.save_summary else Qt.Key.Key_Return)
            elif type(current).__name__ == 'NativeTournamentScreen' or getattr(current, 'phase', None) == 'full':
                self.key(Qt.Key.Key_Return)   # [T401] S15's exit, the group's table
            elif type(current).__name__ == 'MenuScreen':
                self.key(Qt.Key.Key_Space)
            elif isinstance(current, NativeReviewScreen) and current.phase == 'ready':
                self.key(Qt.Key.Key_Return)

        from goal2.tests.native_interval import ended
        self.until(lambda: ended(self.day), step=step, limit=900)
        passed = [values for context, values in driver.choices if context == 'substitution_opportunity']
        self.assertGreater(len(passed), 20, 'the quick engine asks at each minute without a goal')
        self.assertTrue(all(values == {'opportunity': 'timeout'} for values in passed))
        self.assertEqual(len(shown), 1, 'the request is offered once; then nothing stops R but half time and the end')
        self.assertEqual(sum('OPPORTUNITY' in line for line in pitch.lines), 1, pitch.lines)
        reference = pypy_engine.call('goal2.tests.native_quick_reference:direct_quick_match', self.raw, sent['quick'], driver.choices,
                                     pause_at=sent['pause'])
        self.assertEqual([(e['kind'], e['minute'], list(e['score'])) for e in driver.events],
                         [(kind, minute, list(score)) for kind, minute, score in reference['events']])
        self.assertEqual((len(driver.frames), reference['pressed'], reference['unused']), (reference['frames'], True, []))


if __name__ == '__main__':
    unittest.main()
