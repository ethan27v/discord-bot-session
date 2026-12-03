import pytest
import table

NOW = 1_800_000_000
LEAD = 600

# Test 4 (R11): User input cannot change SQL statements
@pytest.mark.parametrize("text", [
    "x') DROP TABLE session; --",
    "RObert'); DELETE FROM attending; --",
    "' OR '1'='1",
    "\"; UPDATE session SET reminded = 1; --",
])
def test_sql_injection(text):
    other = table.add_session("Safe", NOW + 7200, 10, 20)
    table.attending(other, 1)

    sid = table.add_session(text, NOW + 3600, 10, 20)

    assert table.get_session(sid)[1] == text
    assert table.attendees(other) == [1]
    assert table.get_session(other)[6] == 0

    names = {
        r[0] for r in table.cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    assert {"session", "attending", "sotd"} <= names

# Test 5 (R8): Sessions due a reminder near 10-min window
@pytest.mark.parametrize("starts_in, already_reminded, due", [
    (0, False, False),
    (1, False, True),
    (LEAD, False, True),
    (LEAD + 1, False, False),
    (60, True, False),
])
def test_due_reminder(starts_in, already_reminded, due):
    sid = table.add_session("Test", NOW + starts_in, 10, 20)
    if already_reminded:
        table.mark_reminded(sid)

    assert (sid in [r[0] for r in table.due_for_reminder(LEAD, now=NOW)]) == due