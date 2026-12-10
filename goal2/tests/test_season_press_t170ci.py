"""[designed: T170ci/#705] SeasonSession.press(): one press of the manager menu's Play action.

Fast cases patch the route; the real case runs the vendored sealed route in the PyPy worker on the published E006 state
with two declared in-memory changes (a retiree, finals fixtures), as upstream's tests/test_play_action_sealed.py does,
and checks each press against a direct route.play_action call on the same state."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from goal2.engine.original_match.route import Keys, RoundStep
from goal2.game.season import SeasonSession
from goal2.tests.test_season_session_t170b import state, step


class Press(unittest.TestCase):
    def test_a_press_is_one_play_action_call_and_a_pause_is_a_rest_point(self):
        value = state()
        paused = step('retirements', value)
        again = step('finals_news', value, (), ({'pages': [{'text': ['squad for the finals']}]},))
        with patch('goal2.game.season.route.play_action', side_effect=[paused, again]) as play, \
                patch('goal2.game.season.route.play_round') as round_:
            session = SeasonSession(value)
            first = session.press()
            self.assertEqual((first.call_number, first.status, first.played_fixtures), (1, 'retirements', ()))
            second = session.press()
            self.assertEqual((second.call_number, second.status, len(second.news_pages)), (2, 'finals_news', 1))
            self.assertEqual(play.call_count, 2)
            self.assertFalse(round_.called)

    def test_advance_and_the_assistant_refuse_a_pause_without_touching_the_session(self):
        value = state()
        with patch('goal2.game.season.route.play_action', return_value=step('retirements', value)), \
                patch('goal2.game.season.route.play_round') as round_:
            session = SeasonSession(value)
            session.press()
            before = session.observe()
            for refused in (session.advance, session.prepare_twenty, session.select_twenty):
                with self.assertRaises(ValueError):
                    refused()
                self.assertEqual(session.observe(), before)
            self.assertFalse(round_.called)

    def test_a_match_is_resumed_as_for_advance_and_a_press_refuses_while_it_is_held(self):
        value = state()
        match, token = SimpleNamespace(over=False), object()
        held = step('match', value, (), (), match, token)
        done = step('complete', value, ({'fixture': 1, 'score': [1, 0]},), ())
        with patch('goal2.game.season.route.play_action', return_value=held), \
                patch('goal2.game.season.route.resume_round', return_value=done) as resume:
            session = SeasonSession(value)
            self.assertEqual(session.press().status, 'match')
            before = session.observe()
            with self.assertRaises(ValueError):
                session.press()
            self.assertEqual(session.observe(), before)
            match.over = True
            self.assertEqual(session.resume(match).status, 'complete')
            self.assertEqual(resume.call_count, 1)

    def test_every_press_after_a_completed_round_calls_the_route(self):
        """[designed: T330, upstream T144] No press repeats a boundary: the year's last round is 'complete'."""
        value = state()
        with patch('goal2.game.season.route.play_action', return_value=step('complete', value)) as play:
            session = SeasonSession(value)
            self.assertEqual([session.press().call_number for _ in range(2)], [1, 2])
            self.assertEqual(play.call_count, 2)

    def test_the_session_never_leaves_a_press_in_a_status_it_does_not_name(self):
        self.assertEqual(SeasonSession.PRESS_PAUSES, ('retirements', 'finals_news', 'next_manager'))


def actual_presses(raw):
    """Under the PyPy worker: the retirement press, the finals-news press and the press that plays, on the published
    E006 state with a retiree and finals fixtures, each equal to a direct route.play_action call."""
    import sys
    from goal2.engine.original_match import route
    from goal2.engine.original_match.image import Image, GAME_PTR, FIXTURES_PTR
    from goal2.game import engine_tables
    from goal2.game.season import canonical_hash
    tables = engine_tables.load()
    image = Image.from_savestate(raw)

    def far(off):
        return image.rd(off + 2) * 16 + image.rd(off)
    game = far(GAME_PTR)
    image.memory[game + 0x38:game + 0x3A] = (1).to_bytes(2, 'little')
    manager = image.memory[game + 1]
    country = image.memory[far(0xA91F) + (manager + 0x80) * 3]
    first = int.from_bytes(image.memory[far(0xA917) + 0xBF * country:][:2], 'little')
    player = far(0xA91B) + 0x14 * first
    image.memory[player + 1] = 60
    image.memory[player + 8:player + 10] = bytes(2)
    cursor = int.from_bytes(image.memory[game + 0x26:game + 0x28], 'little')
    for index in range(cursor, cursor + 40):
        image.memory[far(FIXTURES_PTR) + 8 * (index - 1) + 2] = 3
    value = image.state(tables)
    keys, reference_keys = route.Keys(route.DEFAULT_KEYS), route.Keys(route.DEFAULT_KEYS)
    session = SeasonSession(value, tables, keys)
    seen = []
    for expected in ('retirements', 'finals_news', 'match'):
        direct = route.play_action(session.state, tables, reference_keys)
        observation = session.press()
        assert observation.status == direct.status == expected, (observation.status, direct.status, expected)
        assert session.state == direct.state
        assert observation.news_pages == direct.news_pages and observation.played_fixtures == direct.played_fixtures
        seen.append((observation.status, observation.output_hash == canonical_hash(direct.state), len(observation.news_pages)))
        if expected != 'match':
            before = session.observe()
            try:
                session.advance()
            except ValueError:
                pass
            else:
                raise AssertionError('advance() accepted a press pause')
            assert session.observe() == before
    assert 'unicorn' not in sys.modules
    return seen


class ActualPresses(unittest.TestCase):
    def test_real_pypy_retirement_finals_news_and_match_presses_equal_a_direct_play_action(self):
        from pathlib import Path
        from goal2.engine.original_match.assets import REFERENCE, reference_image
        from goal2.tests import requires, pypy_engine
        requires.require(files=(REFERENCE['asset'],))
        raw = reference_image(Path(__file__).resolve().parents[2] / '.cache')
        seen = pypy_engine.call(__name__ + ':actual_presses', raw)
        self.assertEqual([s[0] for s in seen], ['retirements', 'finals_news', 'match'])
        self.assertTrue(all(s[1] for s in seen))
        self.assertGreater(seen[0][2], 0, 'the retirement news page is published')
        self.assertGreater(seen[1][2], 0, 'the finals-squad page is published')


if __name__ == '__main__':
    unittest.main()
