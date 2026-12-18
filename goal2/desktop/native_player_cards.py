"""[designed: T170bd/T170bt] Detached original records for the shared player-card decoder."""

from types import SimpleNamespace

from goal2.core.views import Memory


def read_player_data(image, country, words, *, display_name=None):
    players = tuple(image.players())
    countries = tuple(image.countries())
    if len(words) != 20 or len(set(words)) != 20 or any(not 1 <= word < len(players) for word in words):
        raise ValueError('The native squad does not contain twenty distinct players.')

    memory = Memory(image)
    initial_and_surname = [('', '')]
    for word in range(1, len(players)):
        name = memory.raw_player_name(word)
        if display_name is not None:
            name = display_name(word, name)
        initial_and_surname.append(name.split(' ', 1))
    names = SimpleNamespace(
        player_initials=tuple(initial for initial, _ in initial_and_surname),
        player_names=tuple(surname for _, surname in initial_and_surname),
    )
    state = SimpleNamespace(
        players=players, countries=countries, managed_country=country, managed_squad=words,
        starting_eleven=words[:11], country_tactics=countries[country][0x2D],
        mem=image.memory_component(), vga=b'',
    )
    return state, names
