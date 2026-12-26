"""The level of difficulty of a country, as the original's country browser names it. [T403, #1224]

[confirmed: opengoal2 98663526, src/pascal/manage.pas, `country_rating` 1771:10E7 and `country_list_screen` 1771:25EA ff., which prints
`difficulty[country_rating div 10]`; E031 C13-C13d: TOO EASY for Germany, SIMPLE for Holland and Denmark, EASY TASK for Italy, QUITE EASY for Costa Rica]
"""
LEVELS = ('IMPOSSIBLE', 'VERY HARD', 'A STRUGGLE', 'HARD TASK', 'DIFFICULT', 'CHALLENGE', 'AVERAGE', 'POSSIBLE', 'QUITE EASY',
          'EASY TASK', 'VERY EASY', 'SIMPLE', 'TOO EASY')


def rating(world_rank, continent_rank, continent):
    """`continent`: 1 Europe, 2 the Americas, 3 Africa, 4 Asia."""
    return (129 - world_rank + (33 - continent_rank) * (5 - continent)) // 2


def level(world_rank, continent_rank, continent):
    return LEVELS[rating(world_rank, continent_rank, continent) // 10]
