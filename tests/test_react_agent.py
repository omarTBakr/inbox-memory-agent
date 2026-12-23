import pytest
from pydantic import ValidationError

from email_assistant.emails import load_sample_emails
from email_assistant.graph.react_agent import Draft, times_in, check_draft, thought_model
from email_assistant.profile import load_profile

EMAIL = next(s for s in load_sample_emails() if s.id == "meeting-request").email
PROFILE = load_profile()
SIGNATURE = PROFILE.writing_style.signature.strip().splitlines()[-1]


def _draft(**overrides):
    base = {"to": "tom.jones@company.com", "subject": "Re: sync", "language": PROFILE.user.languages[0],
            "body": f"Hi Tom,\n\nTuesday works.\n\n{SIGNATURE}"}
    return Draft(**(base | overrides))


def test_clean_draft_passes():
    assert check_draft(_draft(), EMAIL, PROFILE, observations="") == []


def test_unknown_recipient_and_non_address_are_caught():
    assert any("does not appear" in i for i in check_draft(_draft(to="ceo@else.com"), EMAIL, PROFILE, ""))
    assert any("not an email address" in i for i in check_draft(_draft(to="Tom"), EMAIL, PROFILE, ""))


def test_missing_signature_and_placeholders_are_caught():
    issues = check_draft(_draft(body="Hi Tom, see [LINK] and TODO."), EMAIL, PROFILE, "")
    assert any("signature" in i for i in issues) and any("placeholder" in i for i in issues)


def testtimes_in_must_come_from_calendar_or_email():
    body = f"Hi Tom, how about 3:30 pm on Tuesday?\n\n{SIGNATURE}"
    assert any("Times" in i for i in check_draft(_draft(body=body), EMAIL, PROFILE, observations=""))
    assert check_draft(_draft(body=body), EMAIL, PROFILE, observations="Available start times: 15:30") == []
    assert times_in("2:00 PM, 14:30 and 9am") == {"14:00", "14:30", "09:00"}


def test_reply_language_must_be_allowed():
    assert any("language" in i for i in check_draft(_draft(language="xx"), EMAIL, PROFILE, ""))


def test_thought_only_accepts_real_tools():
    Thought = thought_model(["search_memory", "check_calendar_availability"])
    base = {"known": "k", "missing": [], "reason": "r", "tool_input": {}}
    ok = Thought(**base | {"next": "use_tool", "tool": "search_memory", "tool_input": {"query": "Tom"}})
    assert ok.tool == "search_memory"
    with pytest.raises(ValidationError):
        Thought(**base | {"next": "use_tool", "tool": "write_email"})
    assert Thought(**base | {"next": "use_tool", "tool": "none"}).next == "draft"
    assert set(Thought.model_json_schema()["required"]) >= {"next", "tool", "tool_input"}


def test_internal_notes_must_not_reach_the_recipient():
    body = f"Hi Tom, Tuesday works (Source: Known context).\n\n{SIGNATURE}"
    assert any("internal notes" in i for i in check_draft(_draft(body=body), EMAIL, PROFILE, ""))


def test_a_meeting_is_proposed_only_in_a_free_slot():
    from email_assistant import gcal
    from email_assistant.tools.email_tools import email_tools

    schedule = next(t for t in email_tools(PROFILE) if t.name == "schedule_meeting")
    day = gcal.resolve_day("Tuesday", gcal.now(PROFILE).date())
    args = {"subject": "Sync", "duration_minutes": 30, "day": "Tuesday"}
    assert schedule.invoke(args | {"start_time": "09:00"}).startswith(f"Proposed 'Sync' on Tuesday {day} 09:00")
    assert schedule.invoke(args | {"start_time": "14:05"}).startswith("Proposed")  # the sender's own time
    assert schedule.invoke(args | {"start_time": "2pm"}).startswith("Unknown time")
    assert schedule.invoke(args | {"start_time": "03:00"}).startswith("Not possible")
    assert "config" not in schedule.args
