# Tests: 12 functions, 64 cases

Requirements and which test checks each: docs/requirements.md.

| # | File | Test | Req | Cases |
|---|---|---|---|---|
| 1 | tests/test_parse.py | test_accept_valid_formats | R2 | 11 |
| 2 | tests/test_parse.py | test_reject_invalid_formats | R2 | 10 |
| 3 | tests/test_parse.py | test_uk_time | R3 | 10 |
| 4 | tests/test_table.py | test_sql_injection | R11 | 4 |
| 5 | tests/test_table.py | test_due_reminder | R8 | 5 |
| 6 | tests/integration/test_race.py | test_overlapping_commands_cannot_exceed_cap | R4 | 1 |
| 7 | tests/integration/test_spotify.py | test_album_art_or_none_within_bound | R10 | 5 |
| 8 | tests/integration/test_buttons.py | test_join_and_leave (one case after a restart) | R5, R6 | 5 |
| 9 | tests/integration/test_song.py | test_one_song_per_day | R9 | 1 |
| 10 | tests/test_search.py | test_search_p95_under_100_ms | R12 | 1 |
| 11 | tests/test_search.py | test_best_match_first | R12 | 7 |
| 12 | tests/integration/test_session.py | test_session_posted_or_refused | R1 | 4 |

## Defects found and fixed

Each of these tests fails on the code from before its fix. The pre-fix code is kept as patches in `docs/prefix/`, and the failing output is in `docs/results/red-runs.txt`. To reproduce: `git apply docs/prefix/<patch>`, run the test, then `git apply -R docs/prefix/<patch>`.

| Req | Where | Why it failed | Test that fails before the fix | Fix |
|---|---|---|---|---|
| R3 | `timeparse.parse`, `bot.session` | `parse` returned a naive datetime, so `.timestamp()` used the server's zone; on a UTC server summer times were stored an hour late, and times in the spring clock-change gap were accepted | Test 3: 5 of 10 cases fail on a UTC host (e.g. `assert 1782936000 == 1782932400`) | `parse` returns a Europe/London datetime and rejects gap times; `/session` compares with UK time |
| R4 | `bot.session` | The cap was checked, then `defer()` was awaited, then the session inserted; two overlapping commands could both pass the check | Test 6: `assert 4 <= 3` | Check and insert are one SQL statement (`table.add_session_if_room`) |
| R10 | `songsearch.get_album_art` | No explicit timeout (aiohttp default 300 s) and `asyncio.TimeoutError` not caught | Test 7, hang case: still waiting after 12 s | 5 s `ClientTimeout`; timeout caught, song posts without art |

The tests were written after the bot's features. Code review (`docs/review.md`) found these three defects first; each test was then run against the pre-fix code to confirm it detects the defect.

Demo pull request for CI: `docs/demo-race-pr.patch` puts the R4 defect back (test 6 fails, the other 63 cases pass).
