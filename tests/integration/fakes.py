"""Small stand-ins for the discord.py objects the bot's handlers touch.

They record what the bot sent so tests can check it. They are not discord.py:
they only model the attributes bot.py uses (see docs/LO2-test-plan.md, 'fakes').
"""
import asyncio
import itertools
from types import SimpleNamespace

_ids = itertools.count(1000)


class FakeResponse:
    def __init__(self, defer_hook=None):
        self.sent = []          # (text, kwargs)
        self.edits = []
        self.deferred = False
        self._defer_hook = defer_hook

    async def send_message(self, content=None, **kwargs):
        self.sent.append((content, kwargs))

    async def defer(self, **kwargs):
        self.deferred = True
        if self._defer_hook:
            await self._defer_hook()

    async def edit_message(self, **kwargs):
        self.edits.append(kwargs)


class FakeFollowup:
    def __init__(self):
        self.sent = []

    async def send(self, content=None, **kwargs):
        self.sent.append((content, kwargs))
        return SimpleNamespace(id=next(_ids))


class FakeInteraction:
    def __init__(self, user_id=1, channel_id=10, defer_hook=None, message_id=None):
        self.user = SimpleNamespace(id=user_id, name=f"user{user_id}")
        self.channel_id = channel_id
        self.guild = None
        self.response = FakeResponse(defer_hook)
        self.followup = FakeFollowup()
        self.message = SimpleNamespace(id=message_id)


class FakeChannel:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    async def send(self, content=None, **kwargs):
        if self.fail:
            import discord
            raise discord.HTTPException(SimpleNamespace(status=500, reason="fake"), "fake failure")
        self.sent.append((content, kwargs))
        return SimpleNamespace(id=next(_ids))


class Gate:
    """Holds every coroutine that awaits it until release() is called."""
    def __init__(self):
        self._event = asyncio.Event()
        self.waiting = 0

    async def wait(self):
        self.waiting += 1
        await self._event.wait()

    def release(self):
        self._event.set()
