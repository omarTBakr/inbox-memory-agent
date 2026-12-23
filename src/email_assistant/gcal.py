"""Google Calendar: when is the user free, and book a meeting they approved.

Free times are the working hours minus what the calendar says is busy. Only busy/free
intervals are read (never titles or guests), and an event is created only from
`book`, which runs after the user approved the reply that offers it.
"""

import re
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel

from email_assistant import config_store
from email_assistant.profile import Profile

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_DAY = r"(mon|tue|wed|thu|fri|sat|sun)[a-z]*"
_RULE = re.compile(rf"^\s*{_DAY}\s+(?:(all day)|(before|after)\s+(\d{{1,2}}:\d{{2}}))\s*$", re.IGNORECASE)

Interval = tuple[datetime, datetime]


class Meeting(BaseModel):
    """A meeting the agent proposed; it becomes an event only when the reply is approved."""

    subject: str
    start: datetime
    end: datetime
    timezone: str
    attendee: str = ""

    def label(self) -> str:
        return f"{self.start:%A %Y-%m-%d %H:%M}-{self.end:%H:%M} ({self.timezone})"


class CalendarError(RuntimeError):
    """The calendar can't be used right now (off, not connected, no permission, API error)."""


def user_zone(profile: Profile) -> ZoneInfo:
    try:
        return ZoneInfo(profile.user.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def now(profile: Profile) -> datetime:
    return datetime.now(user_zone(profile))


def resolve_day(text: str, today: date) -> date | None:
    """2026-12-29, "today", "tomorrow" or a weekday name (its next occurrence after today)."""
    text = text.strip().lower()
    if found := re.search(r"\d{4}-\d{2}-\d{2}", text):
        try:
            return date.fromisoformat(found.group())
        except ValueError:
            return None
    if text in ("today", "tomorrow"):
        return today + timedelta(days=text == "tomorrow")
    if found := re.fullmatch(rf"(?:next |this |on )?{_DAY}", text):
        ahead = (DAYS.index(found.group(1)) - today.weekday()) % 7
        return today + timedelta(days=ahead or 7)
    return None


def _at(day: date, hhmm: str, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.fromisoformat(hhmm.zfill(5)), zone)


def blocked(profile: Profile, day: date) -> list[Interval]:
    """`no_meetings` rules for a day: "Fri all day", "Mon before 11:00", "Sun after 15:00"."""
    zone, found = user_zone(profile), []
    for rule in profile.scheduling.no_meetings:
        match = _RULE.match(rule)
        if not match or DAYS.index(match.group(1).lower()) != day.weekday():
            continue
        start, end = _at(day, "00:00", zone), _at(day + timedelta(days=1), "00:00", zone)
        if match.group(3):
            limit = _at(day, match.group(4), zone)
            start, end = (start, limit) if match.group(3).lower() == "before" else (limit, end)
        found.append((start, end))
    return found


def _overlaps(a: Interval, b: Interval) -> bool:
    # compared in UTC: same-zone datetimes would ignore a clock change between them
    (a0, a1), (b0, b1) = ([t.astimezone(timezone.utc) for t in i] for i in (a, b))
    return a0 < b1 and b0 < a1


def fits(profile: Profile, start: datetime, minutes: int, busy: list[Interval], after: datetime) -> bool:
    """Can a meeting of `minutes` start at `start`: working hours, rules, busy times with the buffer around them."""
    hours, zone, day = profile.user.working_hours, user_zone(profile), start.date()
    end, buffer = start + timedelta(minutes=minutes), timedelta(minutes=profile.scheduling.buffer_minutes)
    return (
        day.weekday() in {DAYS.index(d[:3].lower()) for d in hours.days}
        and start > after and start >= _at(day, hours.start, zone) and end <= _at(day, hours.end, zone)
        and not any(_overlaps((start, end), b) for b in blocked(profile, day))
        and not any(_overlaps((start - buffer, end + buffer), b) for b in busy)
    )


def free_slots(profile: Profile, day: date, minutes: int, busy: list[Interval], after: datetime) -> list[datetime]:
    """Start times to offer on `day`: one meeting plus the buffer apart."""
    hours, zone = profile.user.working_hours, user_zone(profile)
    start, end, slots = _at(day, hours.start, zone), _at(day, hours.end, zone), []
    while start < end:
        if fits(profile, start, minutes, busy, after):
            slots.append(start)
        start += timedelta(minutes=minutes + profile.scheduling.buffer_minutes)
    return slots


# ---------- Google ----------

def _service():
    from googleapiclient.discovery import build

    from email_assistant.gmail.client import _credentials, has_calendar_access

    if not config_store.section("calendar").enabled:
        raise CalendarError("Google Calendar is switched off")
    if not has_calendar_access():
        raise CalendarError("Google Calendar permission is missing: press Reconnect Google in Setup > Gmail")
    return build("calendar", "v3", credentials=_credentials(), cache_discovery=False)


def busy(start: datetime, end: datetime) -> list[Interval]:
    calendar_id = config_store.section("calendar").calendar_id
    try:
        answer = _service().freebusy().query(body={
            "timeMin": start.isoformat(), "timeMax": end.isoformat(), "items": [{"id": calendar_id}],
        }).execute()["calendars"][calendar_id]
        if answer.get("errors"):
            raise CalendarError(f"Google Calendar: {answer['errors'][0].get('reason', 'error')}")
        return [(datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"])) for b in answer.get("busy", [])]
    except CalendarError:
        raise
    except Exception as e:  # never offer a time that could not be checked
        raise CalendarError(f"Google Calendar could not be read: {type(e).__name__}") from e


def busy_on(profile: Profile, day: date) -> list[Interval]:
    """Busy times of one of the user's days, from the real calendar."""
    zone = user_zone(profile)
    margin = timedelta(minutes=profile.scheduling.buffer_minutes)
    return busy(_at(day, "00:00", zone) - margin, _at(day + timedelta(days=1), "00:00", zone) + margin)


def still_free(meeting: Meeting) -> bool:
    return not any(_overlaps((meeting.start, meeting.end), b) for b in busy(meeting.start, meeting.end))


def book(meeting: Meeting) -> str:
    """Create the event and invite the other person; returns the event id."""
    body = {
        "summary": meeting.subject,
        "start": {"dateTime": meeting.start.isoformat(), "timeZone": meeting.timezone},
        "end": {"dateTime": meeting.end.isoformat(), "timeZone": meeting.timezone},
        "attendees": [{"email": meeting.attendee}] if meeting.attendee else [],
    }
    return _service().events().insert(
        calendarId=config_store.section("calendar").calendar_id, body=body, sendUpdates="all",
    ).execute()["id"]
