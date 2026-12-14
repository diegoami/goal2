import sys, time
sys.path.insert(0, "/home/user/goal2")
from pathlib import Path
from goal2.engine.original_match.image import Image
from goal2.engine.original_match.assets import reference_image
from goal2.game import engine_tables
from goal2.game.native_player_name import rename_player, verify_player_name_edit
from goal2.core.views import Memory, pool
image = Image.from_bytes(reference_image(Path("/home/user/goal2/.cache")))
tables = engine_tables.load()
state = image.state(tables)
country, = image.managed_countries()
squad_word = image.squad(country)[0]
pool_word = next(r["player"] for r in pool(image)["rows"] if r["player"])
cases = {"X Zorro": "X Zorro", "q jones": "Q Jones", "Pele": "P Ele", "Z": "Z Schmeichel", "ab cd": "A B Cd", "X ZORRO": "X ZORRO",
         "z-y": "Z -y", "XAbcdefghijk": "X Abcdefghij"}
bad = []
t = time.time()
for word in (squad_word, pool_word):
    before = Memory(image).raw_player_name(word)
    for text, want in cases.items():
        r = rename_player(state, word, text)
        edited = Image.from_state(r["state"], tables)
        verify_player_name_edit(Image.from_state(state, tables), edited)
        got = Memory(edited).raw_player_name(word)
        # surname for the pool word: initial/suffix differ per player; compare to the model on his own name
        from goal2.game.native_player_name import renamed
        if got != renamed(before, text) or r["name"] != got:
            bad.append((word, text, got, renamed(before, text)))
print("renamed", len(cases) * 2, "in", round(time.time() - t, 1), "s; bad:", bad)
for word in (squad_word, pool_word):
    print(word, Memory(image).raw_player_name(word))
