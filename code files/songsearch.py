from pathlib import Path
import json
import asyncio
import random
import ssl
import aiohttp
import certifi
import logging

log = logging.getLogger("sessionbot.songsearch")

''' - - - - - - - - - Read JSON file  - - - - - - - - -'''
PATH = Path(__file__).parent.parent / "json files" / "songs.json"
with open(PATH, encoding="utf-8") as f:
    SONGS = json.load(f)

# this machine's default certificates don't cover Spotify, so use certifi's
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())
TIMEOUT = aiohttp.ClientTimeout(total=5)   # R10: give up on Spotify after 5 s and post without art
OEMBED_URL = "https://open.spotify.com/oembed?url=https://open.spotify.com/track/{track_id}"   # tests point this at a local server

''' - - - - - - - - - Pick a song  - - - - - - - - -'''
def random_song():
    return random.choice(SONGS)

''' - - - - - - - - - Album cover for a track  - - - - - - - - -'''
async def get_album_art(track_id):
    url = OEMBED_URL.format(track_id=track_id)
    try:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as http:
            async with http.get(url, ssl=SSL_CONTEXT) as resp:
                if resp.status != 200:
                    log.warning("Spotify oEmbed returned %s for %s", resp.status, track_id)
                    return None
                return (await resp.json()).get("thumbnail_url")
    except (aiohttp.ClientError, ssl.SSLError, asyncio.TimeoutError) as e:
        log.warning("Spotify oEmbed failed for %s: %r", track_id, e)
        return None

''' - - - - - - - - - Testing  - - - - - - - - -'''
if __name__ == "__main__":
    print(len(SONGS), "songs loaded")
    print(random_song())
