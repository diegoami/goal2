"""[designed: T170bv] The next Play call's fixture list from one committed holding."""

from goal2.core.views import Memory, native_round_fixtures
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import PublishedCall


def read(campaign):
    state, ledger = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    country, = image.managed_countries()
    memory = Memory(image)
    manager = memory.game(1)
    if memory.manager_country(0x80 + manager) != country:
        raise ValueError('The current manager differs from the saved country.')

    rounds = [row for row in ledger if isinstance(row, PublishedCall)]
    listing = {'round': len(rounds) + 1, 'country': None, 'rows': []}
    if memory.game(0x47 + manager):
        listing['round'] = None
        listing['empty_text'] = 'The manager has been dismissed.'
    elif rounds and rounds[-1].status == 'deferred-rollover':
        listing['round'] = None
        listing['empty_text'] = 'The season is complete. No coming fixtures.'
    else:
        listing['rows'] = native_round_fixtures(image, country)
        if not listing['rows']:
            listing['empty_text'] = 'No fixtures in this round.'
    return listing
