import sqlite3
import datetime as dt
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "Session db" / "session.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)   # a fresh clone has no db folder
con = sqlite3.connect(DB_PATH)
cur = con.cursor()

cur.execute('''  
    CREATE TABLE IF NOT EXISTS session(
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        game        TEXT NOT NULL,
        starts_at   INTEGER NOT NULL,
        channel_id  INTEGER NOT NULL,
        creator_id  INTEGER NOT NULL,
        message_id  INTEGER,
        reminded    INTEGER NOT NULL DEFAULT 0
    )
''')
con.commit()

columns = [c[1] for c in cur.execute("PRAGMA table_info(session)")]
if "message_id" not in columns:
    cur.execute("ALTER TABLE session ADD COLUMN message_id INTEGER")
    con.commit()
if "reminded" not in columns:
    cur.execute("ALTER TABLE session ADD COLUMN reminded INTEGER NOT NULL DEFAULT 0")
    con.commit()

cur.execute('''
    CREATE TABLE IF NOT EXISTS attending(
        session_id  INTEGER NOT NULL,
        user_id     INTEGER NOT NULL,
        PRIMARY KEY (session_id, user_id)
    )
''')
con.commit()

cur.execute('''
    CREATE TABLE IF NOT EXISTS sotd(
        posted      TEXT PRIMARY KEY,
        track_id    TEXT NOT NULL)
''')
con.commit()

def add_sotd(posted, track_id):
    cur.execute(
        "INSERT OR IGNORE INTO sotd (posted, track_id) VALUES (?, ?)",
        (posted, track_id)
    )
    claimed = cur.rowcount == 1
    con.commit()
    return claimed


def add_session(game, starts_at, channel_id, creator_id):
    cur.execute(
        "INSERT INTO session (game, starts_at, channel_id, creator_id) VALUES (?,?,?,?)",
        (game, starts_at, channel_id, creator_id)
    )
    session_id = cur.lastrowid
    con.commit()
    return session_id

def set_message_id(session_id, message_id):
    cur.execute(
        "UPDATE session SET message_id = ? WHERE id = ?",
        (message_id, session_id)
    )
    con.commit()

def attending(session_id, user_id):
    cur.execute(
        "INSERT OR IGNORE INTO attending (session_id, user_id) VALUES (?, ?)",
        (session_id, user_id)
    )
    con.commit()

def leave(session_id, user_id):
    cur.execute(
        "DELETE FROM attending WHERE session_id = ? AND user_id = ?",
        (session_id, user_id)
    )
    con.commit()

def is_attending(session_id, user_id):
    return cur.execute(
        "SELECT 1 FROM attending WHERE session_id = ? AND user_id = ?",
        (session_id, user_id)
    ).fetchone() is not None

def attendees(session_id):
    rows = cur.execute(
        "SELECT user_id FROM attending WHERE session_id = ? ORDER BY rowid",
        (session_id,)
    ).fetchall()
    return [r[0] for r in rows]

def get_session(session_id):
    return cur.execute(
        "SELECT * FROM session WHERE id = ?",
        (session_id,)
    ).fetchone()

def due_for_reminder(lead):
    """Sessions starting within `lead` seconds that haven't been reminded yet."""
    now = int(dt.datetime.now().timestamp())
    return cur.execute(
        "SELECT id, game, starts_at, channel_id FROM session "
        "WHERE reminded = 0 AND starts_at > ? AND starts_at <= ?",
        (now, now + lead)
    ).fetchall()

def mark_reminded(session_id):
    cur.execute(
        "UPDATE session SET reminded = 1 WHERE id = ?",
        (session_id,)
    )
    con.commit()

def upcoming():
    now = int(dt.datetime.now().timestamp())
    return cur.execute(
        "SELECT * FROM session WHERE starts_at > ? ORDER BY starts_at",
    (now,)
).fetchall()

