"""Make the bot's modules importable and give every test a fresh in-memory database."""
import os
import sys
from pathlib import Path

import pytest

# tools/mutation.py points CODE_DIR at a mutated copy; normally the real folder is used
CODE = Path(os.environ.get("CODE_DIR", Path(__file__).resolve().parent.parent / "code files"))
sys.path.insert(0, str(CODE))
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("SERVER_ID", "1")   # bot.py reads this at import

import table  # noqa: E402


@pytest.fixture(autouse=True)
def db():
    con = table.connect(":memory:")
    yield con
    con.close()


@pytest.fixture
def offline_bot(monkeypatch):
    """Bot handlers without Discord: user lookups and the avatar download are stubbed."""
    import bot

    async def none(*args, **kwargs):
        return None

    monkeypatch.setattr(bot, "resolve_user", none)
    monkeypatch.setattr(bot, "avatar_strip", none)
    return bot
