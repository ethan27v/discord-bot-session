"""Test 7 (R10): fault injection. Art when Spotify works; no art but no hang, within 10 s, when it fails."""
import asyncio
import time

import pytest
from aiohttp import web

import songsearch

BOUND = 10


async def ok(request):
    return web.json_response({"thumbnail_url": "https://i.scdn.co/image/abc"})


async def server_error(request):
    return web.Response(status=500)


async def not_json(request):
    return web.Response(text="<html>oops</html>", content_type="text/html")


async def hang(request):
    await asyncio.sleep(15)
    return web.json_response({})


@pytest.mark.parametrize("fault, expected", [
    ("ok", "https://i.scdn.co/image/abc"),   # control case: Spotify works
    ("500", None),
    ("notjson", None),
    ("hang", None),                          # would wait 300 s without a timeout
    ("unreachable", None),
])
async def test_album_art_or_none_within_bound(fault, expected, monkeypatch):
    app = web.Application()
    app.router.add_get("/ok", ok)
    app.router.add_get("/500", server_error)
    app.router.add_get("/notjson", not_json)
    app.router.add_get("/hang", hang)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    url = "http://127.0.0.1:9/?id={track_id}" if fault == "unreachable" \
        else f"http://127.0.0.1:{port}/{fault}?id={{track_id}}"
    monkeypatch.setattr(songsearch, "OEMBED_URL", url)
    start = time.monotonic()
    try:
        result = await asyncio.wait_for(songsearch.get_album_art("t1"), timeout=BOUND + 2)
        elapsed = time.monotonic() - start
    except asyncio.TimeoutError:
        pytest.fail(f"still waiting on Spotify after {BOUND + 2} s")
    finally:
        await runner.cleanup()          # waits for the hanging handler; not part of the bound
    assert result == expected
    assert elapsed <= BOUND
