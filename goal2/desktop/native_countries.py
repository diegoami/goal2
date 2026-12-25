"""[designed: T393] The new career's country list, read from a native world without any widget: S04's and the web app's.

Moved unchanged from goal2/ui/s04_country.py (T163, T328)."""
from __future__ import annotations

GROUP = 16           # [confirmed: T156-R1 step 3; s04-country.html] the list shows 16 countries at a time


def native_countries(image):
    """[confirmed: 000E:715E, T170br `views.ranked_countries`; F023 the continent byte +0x2C] The list's rows from a
    native world, in `DesktopModel.countries()`'s shape: (number, name, world rank, continent, rank within it)."""
    from goal2.core import views
    memory = views.Memory(image)
    return [(row["country"], row["name"], row["world_rank"], memory.country(row["country"], 0x2C),
             row["continent_rank"]) for row in views.ranked_countries(image)]


def native_first_match(image, country):
    """[designed: T328, as `DesktopModel.summary()`'s `campaign: next`] The country's first coming fixture in a native
    world: the season and stage, the opponent and the kind."""
    from goal2.core import views
    from goal2.desktop.model import STAGES
    from goal2.game.native_new_game import season
    year, stage = season(image)
    rows = views.country_fixtures(image, country)
    if not rows:
        return f"{year} {STAGES.get(stage, '')}: Stage complete"
    row = rows[0]
    opponent = row["second_name"] if row["first"] == country else row["first_name"]
    kind = "Friendly" if row["kind"] == 1 else "Qualifier" if row["kind"] in (2, 5) else STAGES.get(stage, "Competitive")
    return f"{year} {STAGES.get(stage, '')}: {opponent} / {kind}"


def ordered(countries, continental):
    """The countries in the list's order: under `continental` by continent (Europe, America, Africa, Asia) and their
    rank within it, else by world rank. `countries` are `DesktopModel.countries()` rows (number, name, world,
    continent, rank within it). [confirmed: t156-005-country-holland.png, m244-team-info-2030.png; #559]"""
    key = (lambda c: (c[3], c[4], c[0])) if continental else (lambda c: (c[2], c[0]))
    return sorted(countries, key=key)
