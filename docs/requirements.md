# Requirements

The 13 requirements tested in the Software Testing portfolio. Tests are numbered as in `VERSION.md`.

## The need

A small group of friends wants to agree on a time to play a game and be reminded before it starts, without anyone organising it by hand. The bot also posts a song each morning. R1-R12 are checked against this specification (verification); R13 is judged by users (validation).

## Summary

| ID | Requirement | Type | Level | Depends on | Test approach | Test | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | `/session` schedules a session and posts its box | Functional | System | `bot.session`, `table` | End to end with Discord mocked | 12 | |
| R2 | `timeparse` accepts the valid formats and rejects the rest | Functional | Unit | `timeparse.parse` | Equivalence partitioning, boundary values | 1, 2 | |
| R3 | Times are read as UK time on any server | Functional | Unit | `timeparse.parse`, `bot.session` | Boundary values across clock changes, two host zones | 3 | Defect found, fixed |
| R4 | At most 3 future sessions at once | Functional | Integration | `bot.session`, `table.add_session_if_room` | Boundary values, forced interleaving | 12, 6 | Defect found, fixed |
| R5 | Double join or stray leave changes nothing | Functional | Integration | `AttendButton.callback`, `table` | State-based tests, in-memory database | 8 | |
| R6 | Buttons on old posts work after a restart | Robustness | Integration | `AttendButton.from_custom_id` | Button rebuilt from its `custom_id` | 8 | |
| R7 | Reminders 10 min before the start, at most 30 s late | Timing | System | `reminder_loop` | Live sample of logged lateness | none | Not yet measured |
| R8 | No second reminder after a restart; missed window skipped | Robustness | Integration | `table.due_for_reminder`, `mark_reminded` | Boundary values on the window | 5 | |
| R9 | At most one song per day, at 09:00 UK time | Functional | Integration | `sotd_loop`, `table.add_sotd` | Loop run twice on the same day | 9 | |
| R10 | Song still posts if Spotify fails or hangs | Robustness | Integration | `songsearch.get_album_art` | Fault injection, local server | 7 | Risk found, fixed |
| R11 | User input cannot change the SQL that runs | Security | Unit | `table` (all queries) | Injection strings, review of every query | 4 | |
| R12 | Autocomplete returns ranked matches quickly | Timing | Unit | `gamesearch.search` | Ranking cases, timing over 930 searches | 11, 10 | |
| R13 | The session box is readable | Qualitative | System | `SessionView`, `avatar_strip` | Manual checklist | none | Not yet judged |

Counts: functional 6, robustness 3, timing 2, security 1, qualitative 1. Unit 4, integration 6, system 3.

## Acceptance criteria

- **R1:** a valid future time adds one session row (UTC epoch), adds the creator as attendee, posts one box with Join/Leave (`session_join:<id>`, `session_leave:<id>`) and stores the message id. A past time or bad format gets a private reply and adds nothing.
- **R2:** accepts `dd/mm/yyyy` (one-digit day/month too) with `20:00`, `8:30pm` or `8pm`, any case or spacing; boundaries `00:00`, `23:59`, `12am`, `12pm`, `29/02/2028`. Rejects impossible dates, hour 24, `13pm`, words and empty input with a `ValueError` naming the format.
- **R3:** `01/07/2026 20:00` is stored as 1782932400 on a UTC or London host; spring-gap times are rejected; autumn-overlap times take the first (BST) occurrence.
- **R4:** with 3 upcoming sessions, `/session` is refused privately; two overlapping commands with 2 booked leave exactly 3.
- **R5:** Join twice or Leave when not joined changes nothing and replies privately; otherwise the box is redrawn.
- **R6:** after a restart, a button rebuilt from its `custom_id` behaves exactly as in R5.
- **R7:** at least 95% of reminders within 30 s, with 95% confidence: zero late in at least 59 live reminders.
- **R8:** a session is due only inside the 10-minute window and only once; a session already started is skipped.
- **R9:** a second attempt on the same date posts nothing. If a send fails after the day is claimed, that day has no song (documented).
- **R10:** on an error status, invalid JSON, no connection or a hang, the lookup returns no art within 10 s and the song posts without it.
- **R11:** SQL-like game names are stored unchanged, other rows untouched, all tables intact; every query uses `?` placeholders.
- **R12:** at most 25 results, ordered exact match, then prefix, then word match, then substring; p95 search time under 100 ms (inside Discord's 3 s).

## R13 checklist (desktop and mobile, light and dark)

1. Game name is the heading, with its icon if Discord has one.
2. Date and time show in the viewer's own time zone.
3. Attendee count matches the names listed (up to 20).
4. Avatar row shows up to 10 attendees as undistorted circles.
5. Join and Leave sit inside the box.

## Out of scope

Load testing (one small server), `/hello` and the welcome message, Discord's own rendering beyond R13, multiple servers.