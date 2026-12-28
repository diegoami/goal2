"""[T434, #1215] Real samples of a match for the tests of what follows the pitch; run in the PyPy child, which has no window library."""


def real_samples(count):
    """The first samples of the reference round's own match, what the sounds read of them."""
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season import SeasonSession
    from goal2.game.watched_pitch import snapshot
    from goal2.tests.test_prematch_preview_t170s import reference_raw
    session = SeasonSession(Image.from_bytes(reference_raw()).state(engine_tables.load()))
    session.press()
    match, samples = session.pending_match, []
    PrematchSeam(match, frames=True)
    for event in match.events():
        if event.kind == 'tick':
            frame = snapshot(match, event, len(samples), 0)
            samples.append({key: frame[key] for key in ('officials', 'ball', 'players')})
            if len(samples) >= count:
                return samples
        elif event.kind == 'decision':
            match.answer(**{'pre_match': {'captain': None}, 'set_piece': {'taker': None}, 'substitution_opportunity': {'opportunity': 'timeout'}}.get(event.data['context'], {}))
    return samples
