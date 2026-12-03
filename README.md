# Discord Session Bot

A Discord bot for organising gaming sessions. Someone schedules a session, other people
join it by pressing a button, and everyone who joined gets pinged ten minutes before it
starts. It also posts a song of the day each morning.

## Commands

| Command | What it does |
|---|---|
| `/session <game> <date> <time>` | Schedule a session. The game field autocompletes from Discord's list of detectable games. |
| `/upcoming` | Show what's scheduled |
| `/hello` | Replies with a greeting — used for checking the bot is alive |

## Sessions

`/session` posts a box showing the game's icon, the date and the time, with **Join** and
**Leave** buttons inside it. Pressing a button edits the message in place: the attendee
count updates, names are listed, and everyone's profile picture appears in a row
underneath.

Some of the more interesting decisions behind that:

**Times are never written as text.** Every date is posted using Discord's timestamp
markup (`<t:epoch:F>`), which Discord renders in each viewer's own local time. The bot
stores a UTC epoch integer and lets the client do the conversion, so it cannot display a
time that's wrong for someone in another country.

**The box is a Components V2 container, not an embed.** A Discord embed cannot contain
buttons — they always sit below it. A container is a bordered, accent-coloured block that
looks like an embed but holds components, so the Join and Leave buttons live inside the
box rather than beneath it.

**Buttons keep working after a restart.** Rather than holding views in memory, each
button carries its session id inside its `custom_id` (`session_join:42`), and the handler
is registered as a `DynamicItem` matched by a regex template. When the bot restarts it can
reconstruct the right handler from the id in the button that was pressed, so sessions
posted days ago are still joinable.

**Both buttons are always visible.** Message components are part of the message, so every
viewer is sent the same ones — there's no per-viewer state. A single button that reads
"Join" for one person and "Leave" for another is therefore impossible. Instead both are
shown, and pressing the one that doesn't apply to you gets a private reply rather than
doing nothing.

**The avatar row is a generated image.** Embeds and containers have no way to display a
set of small avatars, so the bot downloads each attendee's profile picture, crops it to a
circle with Pillow, pastes them into a single transparent PNG and attaches that. Image
data is cached by URL, so a session re-renders without re-downloading. It shows up to ten
people.

**Only three sessions can be scheduled at a time.** A slot frees itself when a session's
start time passes — the query that counts them only looks at future sessions, so nothing
has to be cleaned up or closed by hand.

## Reminders

A loop wakes every 30 seconds and asks the database for sessions starting within the next
ten minutes that haven't been reminded yet, then mentions everyone attending.

The "haven't been reminded yet" part is a column in the database rather than a flag in
memory, and it's set the moment a session is picked up. That means restarting the bot
inside the ten-minute window can't produce a second ping, and a send that fails doesn't
get retried every 30 seconds forever.

If the bot is offline for the entire window the ping is skipped rather than sent late — a
"starting soon!" message for a session that began an hour ago is worse than silence.

## Song of the day

Each morning at 9am the bot posts a random track in `#song-of-the-day`, creating the
channel if the server hasn't got one. The post shows the title, artist, album and genre,
with the album cover as its thumbnail.

The song pool is `json files/songs.json` — roughly 2,100 tracks filtered from a Spotify
dataset down to a handful of genres and a minimum popularity. Each entry keeps its Spotify
track id, which is what makes the cover art possible: the id is passed to Spotify's public
oEmbed endpoint, which returns the album image without needing an API key or an account.
Tracks that have no art still post, just without a thumbnail.

The date of each post is written to the database as a primary key, so a second attempt on
the same day is rejected by the insert itself. However often the bot restarts, at most one
song goes out per day. The day is claimed before the message is sent, so if that send fails
(or the bot is offline at 9am) there is no song that day.

## How the code is arranged

```
code files/
├── bot.py           commands, buttons, and the two scheduled loops
├── table.py         SQLite schema and every query
├── gamesearch.py    game name search and icon URLs
├── songsearch.py    the song pool and album art lookup
└── timeparse.py     turns the date and time arguments into a datetime
json files/
├── detectable.json  Discord's game list, used for autocomplete and icons
└── songs.json       the song of the day pool
Session db/
└── session.db       created on first run
```

The database has three tables: `session` holds each scheduled session and whether its
reminder has fired, `attending` maps sessions to the users who joined, and `sotd` records
which day each song was posted on.

Everything that talks to Discord lives in `bot.py`. The other modules are plain data and
parsing, with no Discord dependency.

## Known limitations

- **The bot serves one server.** Slash commands are synced to a single guild.
- **The session cap is server-wide, not per person.** One user scheduling three sessions
  blocks everyone else until one of them starts.
- **A session frees its slot when it starts, not when it ends**, because there's no field
  recording how long a session runs.
- **`/upcoming` posts a separate message per session.** Running it twice leaves the older
  listing in the channel, and those older copies don't update when somebody joins — only
  the original announcement does.
- **Reminders can be up to 30 seconds late**, which is how often the loop polls.
- **A reminder or song whose send fails is not retried.** Both are marked as done before
  sending, so a restart can never double-post; the failure is logged instead.
- **Times you type are UK time** (GMT or BST), whatever zone the machine running the bot is in.
  A time that doesn't exist because the clocks go forward is refused.
- **Album art depends on Spotify being reachable** when the song is posted. The lookup gives up
  after 5 seconds and the song posts without art.
- **The song list is fixed.** It was generated from a CSV that isn't part of the repo, so
  rebuilding it would mean sourcing that dataset again.

## Testing

```
pip install -r requirements-dev.txt
pytest                                  # 12 test functions, 64 cases
pytest --cov                            # branch coverage
python tools/mutation.py                # mutation testing of the pure modules
```

No Discord token is needed: integration tests replace Discord with small fakes
(`tests/integration/fakes.py`). CI runs on every push (`.github/workflows/ci.yml`) under both
UTC and Europe/London. Requirements, test plan, results, evaluation and review are in `docs/`.
