"""Test 9 (R9): at most one song of the day per date."""
import datetime as dt

import bot
import songsearch
import table
from fakes import FakeChannel

SONG = {"track_id": "t1", "track_name": "Song", "artist": "Artist",
        "album_name": "Album", "track_genre": "indie-pop"}


async def test_one_song_per_day(monkeypatch):
    channel = FakeChannel()

    async def fake_channel():
        return channel

    async def no_art(track_id):
        return None

    monkeypatch.setattr(bot, "sotd_channel", fake_channel)
    monkeypatch.setattr(songsearch, "random_song", lambda: SONG)
    monkeypatch.setattr(songsearch, "get_album_art", no_art)

    await bot.sotd_loop.coro()
    await bot.sotd_loop.coro()                      # second attempt the same day, e.g. after a restart
    (_, kwargs), = channel.sent                     # exactly one post
    assert kwargs["embed"].title == "Song"
    tomorrow = (dt.datetime.now(bot.SOTD_TIMEZONE).date() + dt.timedelta(days=1)).isoformat()
    assert table.add_sotd(tomorrow, "t2") is True   # the next day can still be claimed
