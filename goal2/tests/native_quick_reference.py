"""[T385] The reference of a quick match, played through the kit alone. No Qt here: it runs in the PyPy child (T339)."""


def direct_quick_match(raw, at, choices, pause_at=None):
    """Under PyPy: the same match through the kit alone. R after `at` (samples, events since the hand-off), the window's answers
    in their order. [T388] `pause_at`: where Enter's pause was asked for, before R."""
    from goal2.engine.original_match.image import Image
    from goal2.game import engine_tables
    from goal2.game.prematch_seam import PrematchSeam
    from goal2.game.season import SeasonSession

    session = SeasonSession(Image.from_bytes(raw).state(engine_tables.load()))
    session.press()
    match = session.pending_match
    PrematchSeam(match, frames=True, post_match_review=True)   # no campaign: the engine's own budget
    events, frames, answers, playing, pressed = [], 0, list(choices), False, False
    for event in match.events():
        if event.kind == 'tick':
            frames += 1
        elif playing:
            events.append((event.kind, event.minute, event.score))
        if event.kind == 'decision':
            if event.data['context'] == 'pre_match':
                match.answer(captain=None)
                playing = True
                frames = 0
                continue
            context, values = answers.pop(0)
            if context != event.data['context']:
                raise AssertionError((context, event.data['context']))
            match.answer(**values)
        if playing and pause_at is not None and [frames, len(events)] == list(pause_at):
            pause_at = None
            match.pause()
        if playing and not pressed and [frames, len(events)] == list(at):
            pressed = True
            match.quick()
    return dict(events=events, frames=frames, pressed=pressed, unused=answers)
