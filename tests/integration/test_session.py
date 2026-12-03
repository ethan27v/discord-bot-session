"""Test 12 (R1): /session posts a box with Join and Leave, or refuses privately."""
import datetime as dt

import pytest

import table
from fakes import FakeInteraction

FUTURE = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=30)).strftime("%d/%m/%Y")


@pytest.mark.parametrize("date, clock, booked, refusal", [
    (FUTURE, "20:00", 0, None),                 # posted
    ("01/01/2020", "20:00", 0, "past"),         # in the past
    ("tomorrow", "8pm", 0, "dd/mm/yyyy"),       # bad format
    (FUTURE, "20:00", 3, "already 3"),          # cap full
])
async def test_session_posted_or_refused(offline_bot, date, clock, booked, refusal):
    bot = offline_bot
    base = int(dt.datetime.now().timestamp()) + 86_400
    for i in range(booked):
        table.add_session("Filler", base + i * 3600, 10, 99)
    it = FakeInteraction(user_id=1)
    await bot.session.callback(it, "Tetris", date, clock)
    if refusal:
        (text, kwargs), = it.response.sent
        assert refusal in text and kwargs["ephemeral"] is True
        assert len(table.upcoming()) == booked
        return
    sid = table.upcoming()[0][0]
    assert table.attendees(sid) == [1]                          # creator is attending
    view = it.followup.sent[0][1]["view"]
    ids = [c.custom_id for c in view.walk_children() if hasattr(c, "custom_id") and c.custom_id]
    assert f"session_join:{sid}" in ids and f"session_leave:{sid}" in ids
    assert table.get_session(sid)[5] is not None                # message id kept for later edits
