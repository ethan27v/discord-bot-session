from pathlib import Path
import json
import random
import ssl
import aiohttp
import certifi

''' - - - - - - - - - Read JSON file  - - - - - - - - -'''
PATH = Path(__file__).parent.parent / "json files" / "songs.json"
with open(PATH, encoding="utf-8") as f:
    SONGS = json.load(f)

# this machine's default certificates don't cover Spotify, so use certifi's
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

''' - - - - - - - - - Pick a song  - - - - - - - - -'''
def random_song():
    return random.choice(SONGS)

''' - - - - - - - - - Album cover for a track  - - - - - - - - -'''
async def get_album_art(track_id):
    url = f"https://open.spotify.com/oembed?url=https://open.spotify.com/track/{track_id}"
    try:
        async with aiohttp.ClientSession() as http:
            async with http.get(url, ssl=SSL_CONTEXT) as resp:
                if resp.status != 200:
                    return None
                return (await resp.json()).get("thumbnail_url")
    except (aiohttp.ClientError, ssl.SSLError):
        return None

''' - - - - - - - - - Testing  - - - - - - - - -'''
if __name__ == "__main__":
    print(len(SONGS), "songs loaded")
    print(random_song())
