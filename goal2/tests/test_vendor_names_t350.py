"""T350: the re-vendored kit (upstream T145, goal2-archaeology #750, 05cbc108) answers F2, rename a player, at the held team menus.

[confirmed: goal2-archaeology `Match.answer(..., names={word: text})`, its README "Native rename, F2 (T145)"] With `edit_only`, the text is
typed into the original's editor (1771:4859 over 214B:1086) for the player, which makes the name in its own regions: the initial
at DS:9B70 + word, the surname record (a Pascal string, 11 bytes a word) at DS:9B6C + 11 * word. A decision whose team menu does not
open SELECT TEAM refuses it, naming the context, and consumes nothing. [designed: T350] This is the kit's own contract, visited once
at the pre-match decision (configured) and once at half time; goal2's worker, controller and window do not use it yet (the next task).

The match runs in a PyPy child (`pypy_engine.call`), as the other kit tests do; this module imports no PySide6."""
import unittest

from goal2.tests import pypy_engine
from goal2.tests.test_extended_bench_kit_t234 import entry
from goal2.tests.test_prematch_preview_t170s import reference_raw

INITIALS, SURNAMES = 0x9B70, 0x9B6C       # [confirmed: 1771:4859] far pointers to the initials (a byte a word) and the surname records
TEXT = 'X Zorro'                           # [measured: T341] the editor leaves initial `X` and surname `Zorro` over any old name


def regions(m, word):
    """What the original's own arrays hold for `word`: (initial byte, the 11-byte surname record)."""
    return (bytes(m.m.read(m.m.far(INITIALS) + word, 1)), bytes(m.m.read(m.m.far(SURNAMES) + 11 * word, 11)))


def decision(stream):
    for event in stream:
        if event.kind == 'decision':
            return event.data
    raise AssertionError('no decision')


def renamed(m, stream, word, before):
    """One rename through `m.answer(names=...)` at the waiting decision, then the fresh decision it yields."""
    events = []
    m.answer(edit_only=True, names={word: TEXT})
    for event in stream:
        events.append(event)
        if event.kind == 'decision':
            break
    else:
        raise AssertionError('no decision after the rename')
    initial, record = regions(m, word)
    assert before != (initial, record), 'the player kept his name'
    assert initial == b'X', initial
    assert record[0] == 5 and record[1:6] == b'Zorro', record      # the surname as a Pascal string
    named = [e.data for e in events if e.kind == 'player_name']
    assert len(named) == 1 and named[0]['player'] == word and named[0]['initial'] == 'X' and named[0]['name'] == 'Zorro', named
    return events[-1].data


def at_pre_match(raw):
    """The configured pre-match decision: the answer renames a squad player and again a pool player (made pool, no budget)."""
    m = entry(raw)
    m.configure_route_entry(pre_match_edits=True)
    stream = iter(m.events())
    d = decision(stream)
    assert d['context'] == 'pre_match', d['context']
    word = m._squad(m.opts['managed'])[3]
    pool_word = m._pool()[0]
    d = renamed(m, stream, word, regions(m, word))
    assert d['context'] == 'pre_match'
    renamed(m, stream, pool_word, regions(m, pool_word))
    # a refused rename consumes nothing: the same decision answers on
    for bad in ({word: ''}, {word: ' X'}, {word: 'X' * 13}, {word: 'café'}, {0: TEXT}, {pool_word + 3061: TEXT}):
        before = (m.st['waiting'], m.save())
        try:
            m.answer(edit_only=True, names=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(('rename accepted', bad))
        assert (m.st['waiting'], m.save()) == before
    try:
        m.answer(names={word: TEXT})          # Play never carries a rename
    except ValueError as exc:
        assert 'pre_match' in str(exc) and 'edit_only' in str(exc), exc
    else:
        raise AssertionError('a rename without edit_only was accepted')
    return dict(context='pre_match', initial=regions(m, word)[0].decode())


def at_other_context(raw):
    """No pre-match edits configured: the entry has no pre_match decision, and the post-match review, a decision with no team menu,
    refuses a rename naming its context and consumes nothing."""
    m = entry(raw)
    m.configure_route_entry(post_match_review=True)
    stream = iter(m.events())
    d = decision(stream)
    assert d['context'] != 'pre_match', d['context']
    while d['context'] != 'post_match':
        assert d['context'] in ('half_time', 'substitution', 'pause', 'extra_time'), d['context']
        m.answer(quick=True)
        d = decision(stream)
    word = m._squad(m.opts['managed'])[3]
    before = (m.st['waiting'], m.save(), regions(m, word))
    try:
        m.answer(edit_only=True, names={word: TEXT})
    except ValueError as exc:
        assert 'post_match' in str(exc), str(exc)
    else:
        raise AssertionError('a rename was accepted at the post-match review')
    assert (m.st['waiting'], m.save(), regions(m, word)) == before
    return d['context']


def at_half_time(raw):
    m = entry(raw)
    m.configure_route_entry(pre_match_edits=True, substitutions=2)
    stream = iter(m.events())
    decision(stream)
    m.answer(quick=True)
    while True:
        d = decision(stream)
        if d['context'] == 'half_time':
            break
        m.answer(quick=True)
    word = m._squad(m.opts['managed'])[3]
    d = renamed(m, stream, word, regions(m, word))
    assert d['context'] == 'half_time'
    return dict(context=d['context'], substitutions_left=d['substitutions_left'])


class VendoredNames(unittest.TestCase):
    def test_the_kit_renames_at_the_configured_pre_match_decision(self):
        self.assertEqual(pypy_engine.call(__name__ + ':at_pre_match', reference_raw()), dict(context='pre_match', initial='X'))

    def test_a_decision_without_a_team_menu_refuses_and_names_its_context(self):
        self.assertEqual(pypy_engine.call(__name__ + ':at_other_context', reference_raw()), 'post_match')

    def test_the_kit_renames_at_half_time_without_spending_a_substitution(self):
        result = pypy_engine.call(__name__ + ':at_half_time', reference_raw())
        self.assertEqual(result, dict(context='half_time', substitutions_left=2))


if __name__ == '__main__':
    unittest.main()
