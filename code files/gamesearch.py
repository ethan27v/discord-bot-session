from pathlib import Path
import json

''' - - - - - - - - - Read JSON file  - - - - - - - - -'''
PATH = Path(__file__).parent.parent / "json files" / "detectable.json"
with open(PATH, encoding="utf-8")  as f:
    GAMES = json.load(f)
for g in GAMES:
    g["lower"] = g["name"].lower()
BY_GAMES = {g["lower"]: g for g in GAMES}


''' - - - - - - - - - Search for games based on user input  - - - - - - - - -'''
def search(query):
    q = query.lower()
    matches = [g for g in GAMES if q in g["lower"]]
    matches.sort(key=lambda g:score(g["lower"], q))

    return matches[:25]

''' - - - - - - - - - Ranking the game to search  - - - - - - - - -'''
def score(name,query):
    if name == query:
        return (0,len(name))
    if name.startswith(query):
        return (1,len(name))
    if any(word.startswith(query) for word in name.split()):
        return (2,len(name))
    return (3,len(name))

def get_icon_url(game):
    g = BY_GAMES.get(game.lower())
    if g and g["icon_hash"]:
        return f"https://cdn.discordapp.com/app-icons/{g['id']}/{g['icon_hash']}.png?size=128"
    return None

''' - - - - - - - - - Testing  - - - - - - - - -'''
if __name__ == "__main__":
    print("game")
    query = input()
    for g in search(query):
        print(g["name"])
        print(g["icon_hash"])

