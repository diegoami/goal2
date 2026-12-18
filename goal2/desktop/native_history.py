"""[designed: T170bz] The managed country's history from one committed holding."""

from goal2.core import views
from goal2.desktop.core_names import resolver_for
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables


def read(campaign, *, data_path=None):
    state, _ = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    country, = image.managed_countries()
    memory = views.Memory(image)
    if memory.manager_country(0x80 + memory.game(1)) != country:
        raise ValueError('The current manager differs from the saved country.')
    with views.display_player_names(resolver_for(image, data_path, campaign.name_intent)):
        return views.history(image, country)
