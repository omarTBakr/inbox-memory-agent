from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fakes import FakeCalendar
from langchain_core.messages import AIMessage, ToolMessage

from email_assistant import gcal
from email_assistant.profile import load_profile
from email_assistant.tools.email_tools import email_tools, proposed_meeting

REAL = {"configurable": {"email_ref": "gmail:m1"}}


@pytest.fixture
def profile():
    p = load_profile().model_copy(deep=True)
    p.user.timezone, p.user.working_hours.days = "Africa/Cairo", ["Sun", "Mon", "Tue", "Wed", "Thu"]
    p.user.working_hours.start, p.user.working_hours.end = "09:00", "12:00"
    p.scheduling.default_meeting_minutes, p.scheduling.buffer_minutes = 30, 10
    return p


@pytest.fixture
def calendar(monkeypatch):
    fake = FakeCalendar()
    monkeypatch.setattr(gcal, "_service", lambda: fake)
    return fake


def _slots(profile, day, busy=(), minutes=30, after=None):
    zone = gcal.user_zone(profile)
    taken = [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in busy]
    after = after or datetime(2020, 1, 1, tzinfo=zone)
    return [f"{s:%H:%M}" for s in gcal.free_slots(profile, day, minutes, taken, after)]


def test_days_become_dates():
    tuesday = date(2026, 12, 29)
    assert gcal.resolve_day("2026-12-29", tuesday) == tuesday
    assert gcal.resolve_day("tomorrow", tuesday) == date(2026, 12, 30)
    assert gcal.resolve_day("next Tuesday", tuesday) == date(2027, 1, 5)
    assert gcal.resolve_day("Thu", tuesday) == date(2026, 12, 31)
    assert gcal.resolve_day("soon", tuesday) is None and gcal.resolve_day("2026-13-45", tuesday) is None


def test_busy_times_are_never_offered_in_any_time_zone(profile):
    day = date(2026, 12, 29)
    assert _slots(profile, day) == ["09:00", "09:40", "10:20", "11:00"]
    # 08:00-09:00 UTC is 10:00-11:00 in Cairo; the 10-minute buffer also removes 09:40 and 11:00
    assert _slots(profile, day, [("2026-12-29T08:00:00+00:00", "2026-12-29T09:00:00+00:00")]) == ["09:00"]


def test_days_off_rules_and_past_times(profile):
    assert _slots(profile, date(2027, 1, 1)) == []  # a Friday
    profile.scheduling.no_meetings = ["Tue before 10:00", "Wed all day"]
    assert _slots(profile, date(2026, 12, 29)) == ["10:20", "11:00"]
    assert _slots(profile, date(2026, 12, 30)) == []
    noon = datetime(2026, 12, 28, 10, 30, tzinfo=ZoneInfo("Africa/Cairo"))
    assert _slots(profile, date(2026, 12, 28), after=noon) == ["11:00"]


def test_overlap_is_right_across_a_clock_change():
    zone = ZoneInfo("Europe/Berlin")  # 2026-10-25: 03:00 summer time becomes 02:00 winter time
    first, second = (datetime(2026, 10, 25, 2, 30, tzinfo=zone, fold=f) for f in (0, 1))
    quarter = timedelta(minutes=15)
    a, b = ((t.astimezone(ZoneInfo("UTC")), t.astimezone(ZoneInfo("UTC")) + quarter) for t in (first, second))
    assert not gcal._overlaps(a, b)


def test_real_emails_use_the_real_calendar(profile, calendar):
    day = gcal.resolve_day("Tuesday", gcal.now(profile).date())
    calendar.busy = [{"start": f"{day}T09:00:00+02:00", "end": f"{day}T10:00:00+02:00"}]
    check = next(t for t in email_tools(profile) if t.name == "check_calendar_availability")
    assert "09:00" in check.invoke({"day": "Tuesday"})  # a sample email: made from the working hours
    answer = check.invoke({"day": "Tuesday"}, REAL)
    assert "09:00" not in answer and "09:40" not in answer and "10:20" in answer


def test_no_times_when_the_calendar_cannot_be_read(profile, calendar):
    calendar.error = TimeoutError()
    for tool in email_tools(profile)[1:]:
        args = {"day": "Tuesday", "subject": "Sync", "start_time": "09:00"}
        answer = tool.invoke({k: v for k, v in args.items() if k in tool.args}, REAL)
        assert answer.startswith("No times are available") and "escalate" in answer


def test_only_a_successful_proposal_becomes_a_meeting(profile):
    def run(content):
        args = {"subject": "Sync", "day": "2026-12-29", "start_time": "10:20", "duration_minutes": 45}
        return [AIMessage(content="", tool_calls=[{"name": "schedule_meeting", "args": args, "id": "1"}]),
                ToolMessage(content=content, tool_call_id="1", name="schedule_meeting")]

    assert proposed_meeting(run("Not possible: 10:20 is not free"), profile) is None
    meeting = proposed_meeting(run("Proposed 'Sync' on ..."), profile, "tom@x.com")
    assert meeting.start.isoformat() == "2026-12-29T10:20:00+02:00" and f"{meeting.end:%H:%M}" == "11:05"
    assert meeting.attendee == "tom@x.com"
