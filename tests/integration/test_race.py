"""Test 6 (R4, T2): at most three future sessions, even when two /session commands overlap.

Both commands are held at defer() until both have started, which forces the
interleaving review found (check, await, insert). Against the faulty code this
fails on every run, not once in a while.
"""
import asyncio
import datetime as dt

import table
from fakes import FakeInteraction, Gate

FUTURE = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=30)).strftime("%d/%m/%Y")


async def test_overlapping_commands_cannot_exceed_cap(offline_bot):
    bot = offline_bot
    base = int(dt.datetime.now().timestamp()) + 86_400
    for i in range(2):                                   # two booked, one slot left
        table.add_session("Filler", base + i * 3600, 10, 99)
    gate = Gate()
    a = FakeInteraction(user_id=1, defer_hook=gate.wait)
    b = FakeInteraction(user_id=2, defer_hook=gate.wait)
    tasks = [asyncio.create_task(bot.session.callback(a, "Tetris", FUTURE, "20:00")),
             asyncio.create_task(bot.session.callback(b, "Chess", FUTURE, "21:00"))]
    while gate.waiting < 2:
        await asyncio.sleep(0)
    gate.release()
    await asyncio.gather(*tasks)
    assert len(table.upcoming()) <= bot.MAX_SESSIONS
