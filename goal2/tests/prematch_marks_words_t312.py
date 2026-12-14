"""[designed: owner playtest, 2026-12-03, under #862; T312, T339] The engine side of T312's pre-match marking proof, run in the
PyPy child (goal2.tests.pypy_engine). It lives apart from `test_prematch_marks_t312` because that module needs PySide6 at
import and the PyPy child has none: the child imported it, raised the module's skip, and the proof never ran (T339)."""


def words_at_the_stops(raw):
    """Under PyPy: the managed side's marking words at the `pre_match` decision, after the team editor's element-8 row
    turned off and on again, and at the next stop after play."""
    from goal2.engine.original_match import screens as S
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season import SeasonSession
    tables = engine_tables.load()
    session = SeasonSession(Image.from_bytes(raw).state(tables))
    assert session.advance().status == "match"
    m = session.pending_match
    seam = PrematchSeam(m)   # as the window: configured before any event runs
    side = m.side
    squad = {slot: word for slot, word in enumerate(m._squad(side), 1) if word}

    def words():
        return {slot: m.m.rd(S.MARKING - 2 + 40 * side + 2 * slot, 2) for slot in squad}

    def decision():
        for event in m.events():
            if event.kind == "decision":
                return event.data
        raise AssertionError("no decision")

    data = decision()
    found = words()
    seam.set_team_tactic(8, False)
    decision()
    off = words()
    seam.set_team_tactic(8, True)
    decision()
    rebuilt = words()
    seam.play()
    data = decision()
    return dict(context=data.get("context"), tactics=data["tactics"], found=found, off=off, rebuilt=rebuilt,
                later=words(), roles={slot: m._player(word, 6) for slot, word in squad.items()},
                protected={slot: bool(m._player(word, 16) & 0x40) for slot, word in squad.items()})
