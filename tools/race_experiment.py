"""T2 evaluation: how often does the R4 race show up WITHOUT the controlled interleaving?

Model (time scaled down 100x so 1,000 trials run in seconds):
  - two /session commands arrive with a random gap of 0-1 s   (here 0-10 ms)
  - Discord's defer() round trip takes 50-150 ms              (here 0.5-1.5 ms)
  - two sessions are already booked, so one slot is left
A trial "fails" if more than three future sessions exist afterwards.

Run against the code before the R4 fix by applying docs/prefix/r4-before-fix.patch to a copy:
  cp -r . /tmp/pre_r4 && (cd /tmp/pre_r4 && git apply docs/prefix/r4-before-fix.patch)
  CODE_DIR="/tmp/pre_r4/code files" python tools/race_experiment.py --trials 1000
and against the current code with no CODE_DIR.
"""
import argparse
import asyncio
import datetime as dt
import math
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, os.environ.get("CODE_DIR", str(ROOT / "code files")))
sys.path.insert(0, str(ROOT / "tests" / "integration"))
os.environ.setdefault("SERVER_ID", "1")

import bot  # noqa: E402
import table  # noqa: E402
from fakes import FakeInteraction  # noqa: E402

FUTURE = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=30)).strftime("%d/%m/%Y")


async def _none(*a, **k):
    return None

bot.resolve_user = _none
bot.avatar_strip = _none


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


async def trial(rng):
    table.connect(":memory:")
    base = int(dt.datetime.now().timestamp()) + 86_400
    for i in range(2):
        table.add_session("Filler", base + i * 3600, 10, 99)

    def latency():
        async def hook():
            await asyncio.sleep(rng.uniform(0.0005, 0.0015))
        return hook

    a = FakeInteraction(user_id=1, defer_hook=latency())
    b = FakeInteraction(user_id=2, defer_hook=latency())

    async def later(coro, delay):
        await asyncio.sleep(delay)
        await coro

    await asyncio.gather(
        bot.session.callback(a, "Tetris", FUTURE, "20:00"),
        later(bot.session.callback(b, "Chess", FUTURE, "21:00"), rng.uniform(0, 0.010)),
    )
    return len(table.upcoming()) > bot.MAX_SESSIONS


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    fails = 0
    for _ in range(a.trials):
        fails += await trial(rng)
    lo, hi = wilson(fails, a.trials)
    print("code:", "before the R4 fix (docs/prefix/r4-before-fix.patch)" if os.environ.get("CODE_DIR") else "current")
    print(f"trials {a.trials}, cap exceeded in {fails} ({100 * fails / a.trials:.1f}%), "
          f"95% Wilson interval {100 * lo:.1f}%-{100 * hi:.1f}%")


if __name__ == "__main__":
    asyncio.run(main())
