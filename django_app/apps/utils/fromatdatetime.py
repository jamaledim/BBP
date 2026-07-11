from datetime import datetime
from django.utils.dateformat import format as django_format
from dateutil.parser import parse

def ordinal(n):
    """Returns the ordinal suffix for a given day."""
    return f"{n}{'th' if 11<=n%100<=13 else {1:'st',2:'nd',3:'rd'}.get(n%10, 'th')}"

def format_unix_timestamp(ts):
    dt = datetime.fromtimestamp(int(ts)/ 1000) 
    day = ordinal(dt.day)
    weekday = dt.strftime("%A").title()
    month = dt.strftime("%B")
    return dt.strftime(f"{weekday}, {month} {day} %Y, %-I:%M%p").replace(':00pm', 'PM').replace(':00am', 'AM')

def format_datetime_string(dt_str):
    """Formats an ISO 8601 datetime string into the desired format with capitalization."""
    dt_object = parse(dt_str)
    day = django_format(dt_object, 'jS')
    weekday = dt_object.strftime("%A")
    month = dt_object.strftime("%B")
    return dt_object.strftime(f"{weekday}, {month} {day} %Y, %-I:%M%p").replace(':00pm', 'PM').replace(':00am', 'AM')

def get_year_month(dt_str):
    dt_object = parse(dt_str)
    month = dt_object.strftime("%B")
    return dt_object.strftime(f"{month}, %Y")


def format_relative_datetime(target_date: datetime) -> str:
    now = datetime.now()
    today = now.date()
    target_day = target_date.date()
    time_str = target_date.strftime("%H:%M")

    # Difference in days
    delta_days = (target_day - today).days

    if delta_days == 0:
        return f"Today at {time_str}"
    elif delta_days == 1:
        return f"Tomorrow at {time_str}"
    elif delta_days == -1:
        return f"Yesterday at {time_str}"
    elif 2 <= delta_days <= 6:
        weekday = target_date.strftime("%A")
        return f"{weekday} at {time_str}"
    elif -6 <= delta_days <= -2:
        weekday = target_date.strftime("%A")
        return f"Last {weekday} at {time_str}"
    elif 7 <= delta_days <= 13:
        weekday = target_date.strftime("%A")
        return f"Next week {weekday} at {time_str}"
    elif -13 <= delta_days <= -7:
        weekday = target_date.strftime("%A")
        return f"Last week {weekday} at {time_str}"
    else:
        return target_date.strftime("%b %d at %H:%M") 

from django.utils.timezone import make_aware, now
from datetime import timedelta

def is_24_past(isodatestr: str) -> bool:
    
    dt = make_aware(datetime.fromisoformat(isodatestr))

    # Compare with current time
    if now() >= dt + timedelta(hours=24):
        return True
    else:
        return False