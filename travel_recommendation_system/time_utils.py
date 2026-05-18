from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from zoneinfo import ZoneInfoNotFoundError


try:
    BEIJING_TZ = ZoneInfo("Asia/Shanghai")
except ZoneInfoNotFoundError:
    BEIJING_TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")


def beijing_now():
    """Return a naive datetime whose displayed value is Beijing time."""
    return datetime.now(BEIJING_TZ).replace(tzinfo=None)


def format_beijing_time(value, fmt="%Y-%m-%d %H:%M"):
    if not value:
        return ""
    if value.tzinfo is not None:
        value = value.astimezone(BEIJING_TZ)
    return value.strftime(fmt)
