
import datetime as dt
import time
import pytest
import timeparse

UTC = dt.timezone.utc

# Test 1 (R2): All accepted formats
@pytest.mark.parametrize("date, clock, hour, minute",[
    ("01/01/2026", "12:00", 12, 0),
    ("01/07/2026", "00:00", 0, 0),
    ("01/07/2026", "23:59", 23, 59),
    ("01/07/2026", "8:30pm", 20, 30),
    ("01/07/2026", "12:15am", 0, 15),
    ("01/07/2026", "8pm", 20, 0),
    ("01/07/2026", "12pm", 12, 0),
    ("01/07/2026", "8 PM", 20, 0),
    ("01/07/2026", "20:5", 20, 5),
    ("1/7/2026", "20:00", 20, 0),
    ("29/02/2028", "20:00", 20, 0),
])
def test_accept_valid_formats(date, clock, hour, minute):
    when = timeparse.parse(date, clock)
    assert (when.hour, when.minute) == (hour, minute)

# Test 2 (R1): Reject invalid formats
@pytest.mark.parametrize("date, clock", [
    ("29/02/2027", "20:00"),
    ("31/04/2026", "20:00"),
    ("01/13/2026", "20:00"),
    ("2026/07/01", "20:00"),
    ("01-07-2026", "20:00"),
    ("01/07/2026", "24:00"),
    ("01/07/2026", "13pm"),
    ("01/07/2026", "8"),
    ("01/07/2026", "eight"),
    ("01/07/2026", ""),
])
def test_reject_invalid_formats(date, clock):
    with pytest.raises(ValueError, match=r"dd/mm/yyyy"):
        timeparse.parse(date, clock)

# Test 3 (R3): Store value as UK time regardless of host timezone
def epoch(*args):
    return int(dt.datetime(*args, tzinfo=UTC).timestamp())

@pytest.mark.parametrize("host_tz", ["UTC", "Europe/London"])
@pytest.mark.parametrize("date, clock, expected", [
    ("01/07/2026", "20:00", 1782932400),
    ("01/12/2026", "20:00", epoch(2026, 12, 1, 20)),
    ("30/03/2026", "9am", epoch(2026, 3, 30, 8)),
    ("25/10/2026", "01:30", epoch(2026, 10, 25, 0, 30)),
    ("29/03/2026", "01:30", ValueError),
])
def test_uk_time(host_tz, date, clock, expected, monkeypatch):
    monkeypatch.setenv("TZ", host_tz)
    if hasattr(time, "tzset"):
        time.tzset()

    try:
        if expected is ValueError:
            with pytest.raises(ValueError, match =r"doesn't exist"):
                timeparse.parse(date, clock)
        else:
            assert int(timeparse.parse(date, clock).timestamp()) == expected
    finally:
        monkeypatch.undo()
        if hasattr(time, "tzset"):
            time.tzset()