import datetime as dt
from zoneinfo import ZoneInfo

FORMATS = ["%H:%M", "%I:%M%p", "%I%p"]
DATE_FORMAT = "%d/%m/%Y"
LONDON = ZoneInfo("Europe/London")   # sessions are always UK time, whatever the host's zone

def parse(date,time):
    """Read dd/mm/yyyy and a time as UK local time. Returns a timezone-aware datetime."""
    date = date.strip()
    tidied = time.strip().upper().replace(" ","")

    for i in FORMATS:
        try:
            naive = dt.datetime.strptime(f"{date} {tidied}", f"{DATE_FORMAT} {i}")
        except ValueError:
            continue
        when = naive.replace(tzinfo=LONDON)          # fold=0: in the autumn overlap, the first 01:xx
        round_trip = when.astimezone(dt.timezone.utc).astimezone(LONDON)
        if round_trip.replace(tzinfo=None) != naive:  # spring gap: this wall time never happens
            raise ValueError(f"{tidied} on {date} doesn't exist in the UK (the clocks go forward). Pick another time.")
        return when
    raise ValueError("Couldn't find a matching format. Use dd/mm/yyyy and 20:00, 8pm or 8:30pm")
