"""[designed: T170bz] A country's history from one committed holding: the managed one's, or any other's [T404, #1230]."""

from goal2.core import views
from goal2.desktop.core_names import resolver_for
from goal2.engine.original_match.image import Image
from goal2.game import engine_tables


def read(campaign, *, data_path=None, country=None):
    state, _ = campaign.committed_snapshot()
    image = Image.from_state(state, engine_tables.load())
    managed, = image.managed_countries()
    memory = views.Memory(image)
    if memory.manager_country(0x80 + memory.game(1)) != managed:
        raise ValueError('The current manager differs from the saved country.')
    if country is None:
        country = managed
    if type(country) is not int or not 1 <= country <= 128:
        raise ValueError('Country must be 1 through 128.')
    with views.display_player_names(resolver_for(image, data_path, campaign.name_intent)):
        return views.history(image, country)
