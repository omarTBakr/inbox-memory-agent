"""Email and calendar tools for the reply agent. None of them acts on the outside world.

- write_email records the reply. For real Gmail messages `gmail/replies.py` turns it into a
  draft, which is sent according to the approval mode.
- The calendar tools read real busy times for Gmail messages; a meeting is only proposed and
  is booked when the reply is approved.
Sample emails use free times made from the profile's working hours, so they work offline.
"""

from datetime import datetime, timedelta

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, tool

from email_assistant import gcal
from email_assistant.profile import Profile

# Notifications look for this tool's calls to report what was written
WRITE_EMAIL = "write_email"
SCHEDULE_MEETING = "schedule_meeting"
CHECK_CALENDAR = "check_calendar_availability"
PROPOSED = "Proposed"
NO_CALENDAR = ("No times are available: {reason}. Do not offer, accept or confirm any time; "
               "escalate so {name} can answer about the meeting.")


def _is_real(config: RunnableConfig | None) -> bool:
    return str(((config or {}).get("configurable") or {}).get("email_ref", "")).startswith("gmail:")


def _busy(profile: Profile, day, config: RunnableConfig | None) -> list[gcal.Interval]:
    return gcal.busy_on(profile, day) if _is_real(config) else []


def email_tools(profile: Profile) -> list[BaseTool]:
    default_minutes = profile.scheduling.default_meeting_minutes
    unknown_day = "Unknown day {day!r}: use a date like {today:%Y-%m-%d}."

    @tool(WRITE_EMAIL)
    def write_email(to: str, subject: str, content: str) -> str:
        """Write the reply email."""
        return f"Reply to {to} written, subject '{subject}'"

    @tool(SCHEDULE_MEETING)
    def schedule_meeting(subject: str, day: str, start_time: str, config: RunnableConfig,
                         duration_minutes: int = default_minutes) -> str:
        """Propose a meeting with the sender on a day (YYYY-MM-DD) at a start time (HH:MM):
        the time the sender asked for, or one returned by check_calendar_availability. Says if it is not free."""
        today = gcal.now(profile).date()
        date = gcal.resolve_day(day, today)
        if not date:
            return unknown_day.format(day=day, today=today)
        try:
            start = datetime.combine(date, datetime.strptime(start_time, "%H:%M").time(), gcal.user_zone(profile))
        except ValueError:
            return f"Unknown time {start_time!r}: use HH:MM."
        try:
            busy = _busy(profile, date, config)
        except gcal.CalendarError as e:
            return NO_CALENDAR.format(reason=e, name=profile.user.name)
        if not gcal.fits(profile, start, duration_minutes, busy, gcal.now(profile)):
            free = [f"{s:%H:%M}" for s in gcal.free_slots(profile, date, duration_minutes, busy, gcal.now(profile))]
            return f"Not possible: {start_time} is not free on {date}. Free start times: {', '.join(free) or 'none'}."
        return (f"{PROPOSED} '{subject}' on {date:%A} {date} {start_time}, {duration_minutes} minutes "
                f"({profile.user.timezone}). The time is free. Say it works or suggest it; the invitation follows the reply.")

    @tool(CHECK_CALENDAR)
    def check_calendar_availability(day: str, config: RunnableConfig, duration_minutes: int = default_minutes) -> str:
        """Free start times on a day, given as YYYY-MM-DD, for a meeting of duration_minutes."""
        today = gcal.now(profile).date()
        date = gcal.resolve_day(day, today)
        if not date:
            return unknown_day.format(day=day, today=today)
        try:
            busy = _busy(profile, date, config)
        except gcal.CalendarError as e:
            return NO_CALENDAR.format(reason=e, name=profile.user.name)
        free = [f"{s:%H:%M}" for s in gcal.free_slots(profile, date, duration_minutes, busy, gcal.now(profile))]
        if not free:
            days = ", ".join(profile.user.working_hours.days)
            return f"No free time on {date:%A} {date}. Working days: {days}. Try another day."
        return (f"Free start times on {date:%A} {date} for {duration_minutes} minutes "
                f"({profile.user.timezone}): {', '.join(free)}.")

    return [write_email, schedule_meeting, check_calendar_availability]


def proposed_meeting(messages: list, profile: Profile, attendee: str = "") -> gcal.Meeting | None:
    """The last meeting the agent successfully proposed in a run."""
    calls = {c["id"]: c["args"] for m in messages if isinstance(m, AIMessage) for c in m.tool_calls}
    for m in reversed(messages):
        if isinstance(m, ToolMessage) and m.name == SCHEDULE_MEETING and str(m.content).startswith(PROPOSED):
            args = calls[m.tool_call_id]
            day = gcal.resolve_day(args["day"], gcal.now(profile).date())
            start = datetime.combine(day, datetime.strptime(args["start_time"], "%H:%M").time(), gcal.user_zone(profile))
            minutes = int(args.get("duration_minutes") or profile.scheduling.default_meeting_minutes)
            return gcal.Meeting(subject=args["subject"], start=start, end=start + timedelta(minutes=minutes),
                                timezone=str(gcal.user_zone(profile)), attendee=attendee)
    return None


def calendar_results(messages: list) -> str:
    """What the calendar tools answered in a run."""
    return "\n".join(str(m.content) for m in messages
                     if isinstance(m, ToolMessage) and m.name in (SCHEDULE_MEETING, CHECK_CALENDAR))
