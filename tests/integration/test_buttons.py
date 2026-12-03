"""R5 and R6: the Join and Leave buttons, including on a post made before a restart."""
import datetime as dt

import pytest

import table
from fakes import FakeInteraction

START = int(dt.datetime.now().timestamp()) + 86_400


# Test 8 (R5, R6): a real join or leave redraws the box; a double join or stray leave
# changes nothing and replies privately; a button rebuilt from its id after a restart works the same
@pytest.mark.parametrize("action, user, attendees_after, private_reply, after_restart", [
    ("join", 2, [1, 2], None, False),          # new attendee: box redrawn
    ("join", 1, [1], "already", False),        # creator presses Join again
    ("leave", 3, [1], "not in", False),        # someone who never joined presses Leave
    ("leave", 1, [], None, False),             # an attendee leaves
    ("join", 2, [1, 2], None, True),           # R6: old post, bot restarted, no view in memory
])
async def test_join_and_leave(offline_bot, action, user, attendees_after, private_reply, after_restart):
    bot = offline_bot
    sid = table.add_session("Tetris", START, 10, 1)
    table.attending(sid, 1)
    if after_restart:
        match = bot.AttendButton.__discord_ui_compiled_template__.fullmatch(f"session_{action}:{sid}")
        button = await bot.AttendButton.from_custom_id(None, None, match)
    else:
        button = bot.AttendButton(sid, action)
    it = FakeInteraction(user_id=user)
    await button.callback(it)
    assert table.attendees(sid) == attendees_after
    if private_reply:
        (text, kwargs), = it.response.sent
        assert private_reply in text and kwargs["ephemeral"] is True
        assert not it.response.edits
    else:
        assert it.response.edits
