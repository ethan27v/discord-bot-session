import datetime as dt
FORMATS = ["%H:%M", "%I:%M%p", "%I%p"]
DATE_FORMAT = "%d/%m/%Y"

def parse(date,time):
    date = date.strip()
    tidied = time.strip().upper().replace(" ","")

    for i in FORMATS:
        try:
            return dt.datetime.strptime(f"{date} {tidied}", f"{DATE_FORMAT} {i}")
        except ValueError:
            continue
    raise ValueError(f"Couldn't find a matching format. Use dd/mm/yyyy and 20:00, 8pm or 8:30pm")