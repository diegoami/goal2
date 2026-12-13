"""[designed: owner, 2026-12-13, #1103; T335] A filled extra place of a native 22-place squad reaches the held match.

The claims this protects:
- a place may be filled with a made-pool player outside the twenty and emptied again; anything else is refused;
- the filled places ride in the `.g2game` document and come back checked against the state;
- a selected extra that leaves the pool (or joins the twenty) empties his place (`repaired`);
- `configure` takes `extra_players`: the held match's pre-match decision lists the extras on an eleven-man bench, a pre-match
  swap plays one of them into the eleven, and a match configured without extras is the match of today.
"""
import json
import unittest

from goal2.engine.original_match.image import Image
from goal2.game import engine_tables, native_extended, native_season_save
from goal2.game.season_publication import SeasonCampaign
from goal2.game.season_worker import SeasonRequestError, validate_request
from goal2.tests.test_prematch_preview_t170s import reference_raw


def state():
    return Image.from_bytes(reference_raw()).state(engine_tables.load())


def made_pool(s):
    return native_extended.words(s)


class Campaign(unittest.TestCase):
    def setUp(self):
        self.state = state()
        self.core, self.pool = made_pool(self.state)
        self.campaign = SeasonCampaign.new_career(self.state)

    def test_a_pool_player_fills_a_place_and_the_place_empties_again(self):
        a, b = self.pool[:2]
        self.campaign.fill_extra(0, a)
        self.campaign.fill_extra(1, b)
        self.assertEqual(self.campaign.extra_squad, (a, b))
        self.campaign.fill_extra(0, None)
        self.assertEqual(self.campaign.extra_squad, (None, b))
        self.assertEqual(self.campaign.revision, 0)

    def test_only_a_pool_player_outside_the_twenty_and_not_twice_fills_a_place(self):
        a = self.pool[0]
        for slot, word in ((0, self.core[0]), (0, 3060 if 3060 not in self.pool else 1), (2, a), (-1, a), (0, 'x')):
            with self.subTest(slot=slot, word=word), self.assertRaises(ValueError):
                self.campaign.fill_extra(slot, word)
        self.campaign.fill_extra(0, a)
        with self.assertRaisesRegex(ValueError, 'already has an extra place'):
            self.campaign.fill_extra(1, a)
        self.assertEqual(self.campaign.extra_squad, (a, None))

    def test_a_twenty_place_squad_has_no_extra_places_to_fill(self):
        ordinary = SeasonCampaign(self.state)
        with self.assertRaises(ValueError):
            ordinary.fill_extra(0, self.pool[0])

    def test_resizing_keeps_a_filled_place_that_still_fits_and_twenty_drops_it(self):
        a = self.pool[0]
        self.campaign.fill_extra(0, a)
        self.campaign.resize_squad(22)
        self.assertEqual(self.campaign.extra_squad, (a, None))
        self.campaign.resize_squad(20)
        self.assertEqual(self.campaign.extra_squad, ())
        self.campaign.resize_squad(22)
        self.assertEqual(self.campaign.extra_squad, (None, None))

    def test_a_filled_place_survives_a_save_and_a_load_and_is_checked_against_the_state(self):
        a, b = self.pool[:2]
        self.campaign.fill_extra(1, a)
        raw = native_season_save.encode(self.campaign)
        document = json.loads(raw)
        self.assertEqual(document['squad'], {'capacity': 22, 'players': [None, a]})
        back = native_season_save.decode(raw)
        self.assertEqual((back.squad_capacity, back.extra_squad), (22, (None, a)))
        for players in ([self.core[0], None], [a, a], [None, 3061]):
            tampered = dict(document, squad={'capacity': 22, 'players': players})
            tampered.pop('sha256')
            tampered['sha256'] = native_season_save.canonical_hash(tampered)
            with self.subTest(players=players), self.assertRaises(native_season_save.NativeSeasonSaveError):
                native_season_save.decode(json.dumps(tampered).encode())

    def test_a_place_whose_player_left_the_pool_or_joined_the_twenty_is_emptied(self):
        a, b = self.pool[:2]
        gone = next(w for w in range(1, 3061) if w not in self.pool and w not in self.core)
        self.assertEqual(native_extended.repaired(22, (a, b), self.state), (22, (a, b)))
        self.assertEqual(native_extended.repaired(22, (a, gone), self.state), (22, (a, None)))
        self.assertEqual(native_extended.repaired(22, (self.core[3], b), self.state), (22, (None, b)))
        self.assertEqual(native_extended.repaired(20, (), self.state), (20, ()))


class Request(unittest.TestCase):
    def header(self, **values):
        return dict(op='season', request=1, action='configure', **values)

    def test_configure_takes_one_to_four_distinct_player_words(self):
        validate_request(self.header(extra_players=[2564, 2617]))
        for bad in ([], [1, 1], [0], [3061], ['1'], 'abc', [1, 2, 3, 4, 5], None):
            with self.subTest(bad=bad), self.assertRaises(SeasonRequestError):
                validate_request(self.header(extra_players=bad))


def pre_match(raw, mode):
    """In the PyPy worker: a held native match of the reference state, configured as `mode` says; what its pre-match
    decision shows, and (mode 'swap') the eleven after a pre-match swap of an extra into it and the first minute."""
    import hashlib
    import sys
    from goal2.engine.original_match.image import Image
    from goal2.engine.original_match.machine import MEM_SIZE
    from goal2.game import engine_tables
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season import SeasonSession
    assert sys.implementation.name == 'pypy'
    session = SeasonSession(Image.from_bytes(raw).state(engine_tables.load()))
    assert session.advance().status == 'match'
    m = session.pending_match
    extras = [w for w in m._pool() if m._available(w)][:2]
    seam = PrematchSeam(m, extra_players=extras if mode in ('extras', 'swap') else None)

    def decision():
        for event in m.events():
            if event.kind == 'decision':
                return event.data
        raise AssertionError('no pre-match decision')
    d = decision()
    out = dict(extras=extras, bench=d['bench'], eleven=d['eleven'], pool=d['pool'], squad=d.get('national_squad'),
               memory=hashlib.sha256(m.m.read(0, MEM_SIZE)).hexdigest())
    if mode == 'swap':
        outgoing = d['eleven'][3]
        seam.swap(outgoing, extras[0])
        after = decision()
        out.update(swapped=[outgoing, extras[0]], eleven_after=after['eleven'], bench_after=after['bench'])
    return out


def through_the_worker(raw):
    """In the PyPy worker: `configure` with a selected extra, a core word and a word outside the pool; the worker plays the
    extra that is still in the made pool and drops the others (a retirement between the campaign and the match entry)."""
    import sys
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.season_worker import SeasonWorker
    assert sys.implementation.name == 'pypy'
    worker, number = SeasonWorker(), 0

    def ask(action, **values):
        nonlocal number
        number += 1
        return worker.dispatch(dict(op='season', request=number, action=action, **values))
    ask('open', state=Image.from_bytes(raw).state(engine_tables.load()))
    assert ask('advance')['observation']['status'] == 'match'
    m = worker.session.pending_match
    pool, core = m._pool(), m._squad(m.opts['managed'])
    good = next(w for w in pool if m._available(w))
    outside = next(w for w in range(1, 3061) if w not in pool and w not in core)
    ask('configure', extra_players=[good, core[0], outside])
    decision = None
    while decision is None:
        packet = ask('next', count=32)
        decision = packet['decision']
        data = next((e['data'] for e in packet['events'] if e['kind'] == 'decision'), None)
    return dict(good=good, bench=data['bench'], squad=data['national_squad'])


class HeldMatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from goal2.tests import requires
        requires.require(**requires.HALFTIME)
        cls.raw = reference_raw()

    def call(self, mode):
        from goal2.tests import pypy_engine
        return pypy_engine.call(__name__ + ':pre_match', self.raw, mode)

    def test_the_extras_are_on_an_eleven_man_bench_and_the_pool_is_unchanged(self):
        plain, with_extras = self.call('plain'), self.call('extras')
        self.assertEqual(len(plain['bench']), 9)
        self.assertIsNone(plain['squad'])
        extras = with_extras['extras']
        self.assertEqual(len(with_extras['bench']), 11)
        self.assertEqual(with_extras['bench'][-2:], extras)
        self.assertEqual(len(with_extras['squad']), 22)
        self.assertEqual(with_extras['eleven'], plain['eleven'])
        self.assertEqual(with_extras['bench'][:9], plain['bench'])
        self.assertEqual(with_extras['pool'], plain['pool'], 'the DOS layout (twenty and eighty) is not widened')
        self.assertEqual(with_extras['memory'], plain['memory'], 'configuring writes no guest memory')

    def test_the_worker_plays_the_extras_still_in_the_pool_and_drops_the_others(self):
        from goal2.tests import pypy_engine
        result = pypy_engine.call(__name__ + ':through_the_worker', self.raw)
        self.assertEqual(result['bench'][-1], result['good'])
        self.assertEqual(len(result['bench']), 10)
        self.assertEqual(len(result['squad']), 21)

    def test_a_match_configured_without_extras_is_the_match_of_today(self):
        self.assertEqual(self.call('plain'), self.call('plain'))

    def test_a_pre_match_swap_plays_an_extra_into_the_eleven(self):
        result = self.call('swap')
        outgoing, extra = result['swapped']
        self.assertIn(extra, result['eleven_after'])
        self.assertNotIn(extra, result['eleven'])
        self.assertEqual(len(result['eleven_after']), 11)


if __name__ == '__main__':
    unittest.main()
