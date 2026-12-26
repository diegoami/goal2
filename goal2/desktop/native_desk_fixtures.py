"""[designed: T170bv] The next Play call's fixture list from one committed holding."""

from goal2.core.views import Memory, native_round_fixtures, native_stage_fixtures
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables
from goal2.game.season_publication import PublishedCall


def round_number(campaign):
    """The number of the round the next Play call plays: the career's published rounds and one."""
    return 1 + sum(isinstance(row, PublishedCall) for row in campaign.committed_snapshot()[1])


def read(campaign, *, whole_stage=False):
    """The coming round, or with `whole_stage` every match still to come in the stage, the round's marked `coming` [T406, #1229]."""
    state, _ = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    country, = image.managed_countries()
    memory = Memory(image)
    manager = memory.game(1)
    if memory.manager_country(0x80 + manager) != country:
        raise ValueError('The current manager differs from the saved country.')

    listing = {'round': round_number(campaign), 'country': None, 'rows': [], 'managed': country}   # [T382] S11 draws it white
    if memory.game(0x47 + manager):
        listing['round'] = None
        listing['empty_text'] = 'The manager has been dismissed.'
    else:
        listing['rows'] = (native_stage_fixtures if whole_stage else native_round_fixtures)(image, country, include_cancelled=True)
        if not listing['rows']:
            listing['empty_text'] = 'No match is left in this stage.' if whole_stage else 'No fixtures in this round.'
    return listing
