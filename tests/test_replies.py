"""Replies to real Gmail messages, against a stand-in mailbox and the real database tables."""

import json
from datetime import datetime, timedelta, timezone

import psycopg
import pytest
from fakes import FakeCalendar, FakeGmail, http_error, parse
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableLambda

from email_assistant import config_store, gcal, stage_runner
from email_assistant.emails import Email, is_answerable, reply_address
from email_assistant.feedback import apply, store
from email_assistant.gmail import client, replies, watcher
from email_assistant.gmail.messages import fetch
from email_assistant.graph import baseline, procedural
from email_assistant.graph.common import Router
from email_assistant.notifications import announce
from email_assistant.profile import load_profile
from email_assistant.settings import get_settings
from email_assistant.stages import STAGES, Stage

USER = "pytest-replies"


@pytest.fixture
def mailbox(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "app_user_id", USER)
    monkeypatch.setattr(s, "langfuse_enabled", False)
    monkeypatch.setattr(s, "mlflow_enabled", False)
    config_store.invalidate()
    gmail = FakeGmail()
    monkeypatch.setattr(replies, "get_service", lambda: gmail)
    monkeypatch.setattr(client, "get_service", lambda: gmail)
    yield gmail
    with psycopg.connect(s.database_url.get_secret_value(), autocommit=True) as conn:
        for table in ("app_config", "app_config_history", "feedback_items", "gmail_messages", "gmail_watch_state"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = %s", (USER,))
    config_store.invalidate()


@pytest.fixture
def calendar(monkeypatch):
    fake = FakeCalendar()
    monkeypatch.setattr(gcal, "_service", lambda: fake)
    return fake


def _item(gmail, meeting=None, **headers) -> str:
    message_id = gmail.receive("Tom <tom@x.com>", "Sync?", "Can we talk?", **headers)
    email = fetch([message_id], gmail)[0].email
    item_id = store.new_id()
    store.create(item_id, stage="t", email_ref=f"gmail:{message_id}", email=dict(email), classification="respond",
                 reasoning="r", live=True, reply={"to": "tom@x.com", "subject": "Re: Sync?", "content": "Hello Tom"},
                 reply_status="creating", meeting=meeting)
    return item_id


def _meeting() -> dict:
    start = datetime(2030, 1, 8, 10, 0, tzinfo=timezone.utc)
    return gcal.Meeting(subject="Sync", start=start, end=start + timedelta(minutes=30), timezone="UTC",
                        attendee="tom@x.com").model_dump(mode="json")


def test_nothing_is_sent_before_approval_and_only_once_after(mailbox):
    item = _item(mailbox, References="<older@mail>")
    assert replies.deliver(item, "approve", []) == "waiting"
    assert len(mailbox.draft_box) == 1 and mailbox.sent == []
    assert apply.decide_reply(item, "send") == "Reply sent."
    assert apply.decide_reply(item, "send") == "Reply sent."  # second tap
    assert apply.decide_reply(item, "discard") == "Reply sent."
    assert len(mailbox.sent) == 1 and mailbox.draft_box == {}
    message = parse(mailbox.sent[0])
    assert mailbox.sent[0]["threadId"] == "t1"
    assert message["To"] == "tom@x.com" and message["Subject"] == "Re: Sync?"
    assert message["In-Reply-To"] == "<m1@mail>" and message["References"] == "<older@mail> <m1@mail>"


def test_only_one_of_two_simultaneous_taps_gets_the_reply(mailbox):
    item = _item(mailbox)
    replies.deliver(item, "approve", [])
    assert store.claim_reply(item, "waiting", "sending")
    assert store.claim_reply(item, "waiting", "sending") is None
    assert replies.send(item) == "The reply is being sent." and mailbox.sent == []


def test_discard_deletes_the_draft(mailbox):
    item = _item(mailbox)
    replies.deliver(item, "approve", [])
    assert "Nothing was sent" in apply.decide_reply(item, "discard")
    assert mailbox.draft_box == {} and mailbox.sent == []
    apply.decide_reply(item, "send")
    assert mailbox.sent == []


def test_draft_only_leaves_sending_to_gmail(mailbox):
    item = _item(mailbox)
    assert replies.deliver(item, "draft_only", []) == "draft"
    replies.send(item)
    assert mailbox.sent == [] and len(mailbox.draft_box) == 1


def test_auto_send_stops_for_approval_on_a_warning(mailbox):
    careful, clean = _item(mailbox), _item(mailbox)
    assert replies.deliver(careful, "auto_send", ["Not checked in your calendar: 10:00."]) == "waiting"
    assert mailbox.sent == []
    assert replies.deliver(clean, "auto_send", []) == "sent"
    assert len(mailbox.sent) == 1


def test_a_retry_finds_its_own_draft_and_not_the_users(mailbox):
    item = _item(mailbox)
    mailbox.draft_box["mine"] = replies.build_message(store.get(item)["email"], "my own draft", "someone-else")
    replies.deliver(item, "approve", [])
    store.update(item, reply_status="creating", draft_id=None)  # stopped before the draft id was saved
    replies.deliver(item, "approve", [])
    assert len(mailbox.draft_box) == 2 and store.get(item)["draft_id"] != "mine"


@pytest.mark.parametrize("error, status", [
    (http_error(400), "waiting"), (http_error(503), "unknown"), (TimeoutError(), "unknown")])
def test_a_send_that_may_have_worked_is_not_repeated(mailbox, error, status):
    item = _item(mailbox)
    replies.deliver(item, "approve", [])
    mailbox.fail_send = error
    apply.decide_reply(item, "send")
    assert store.get(item)["reply_status"] == status


def test_a_draft_already_sent_from_gmail_is_reported(mailbox):
    item = _item(mailbox)
    replies.deliver(item, "approve", [])
    mailbox.draft_box.clear()
    assert "no longer in Gmail" in apply.decide_reply(item, "send")
    assert store.get(item)["reply_status"] == "gone"


def test_a_meeting_is_booked_only_when_the_reply_is_sent(mailbox, calendar):
    item = _item(mailbox, meeting=_meeting())
    replies.deliver(item, "approve", [])
    assert calendar.booked == []
    assert "calendar" in apply.decide_reply(item, "send")
    assert calendar.booked[0]["attendees"] == [{"email": "tom@x.com"}] and store.get(item)["event_id"] == "e1"


def test_a_time_taken_meanwhile_stops_the_reply(mailbox, calendar):
    item = _item(mailbox, meeting=_meeting())
    replies.deliver(item, "approve", [])
    calendar.busy = [{"start": "2030-01-08T10:15:00Z", "end": "2030-01-08T11:00:00Z"}]
    assert "no longer free" in apply.decide_reply(item, "send")
    assert mailbox.sent == [] and calendar.booked == [] and store.get(item)["reply_status"] == "waiting"


def test_who_is_never_answered():
    def email(author="Tom <tom@x.com>", **reply):
        base = {"thread_id": "t", "message_id": "", "references": "", "reply_to": "", "automated": False}
        return Email(author=author, to="me", subject="s", email_thread="b", reply=base | reply)

    assert is_answerable(email(), "me@x.com")
    assert reply_address(email(reply_to="Desk <desk@x.com>")) == "desk@x.com"
    for bad in ("GitHub <noreply@github.com>", "no-reply@x.com", "do-not-reply@x.com", "alerts-noreply@x.com",
                "MAILER-DAEMON@x.com", "Me <me@x.com>", "nobody"):
        assert not is_answerable(email(bad), "me@x.com"), bad
    assert not is_answerable(email(automated=True), "me@x.com")
    assert not is_answerable(email(reply_to="noreply@x.com"), "me@x.com")


@pytest.mark.parametrize("headers", [{"List_Unsubscribe": "<x>"}, {"Auto_Submitted": "auto-replied"}, {"Precedence": "bulk"}])
def test_machine_mail_is_recognised_by_its_headers(headers):
    gmail = FakeGmail()
    assert fetch([gmail.receive("a@x.com", "s", "b", **headers)], gmail)[0].email["reply"]["automated"]


# ---------- from a new email to an answer, with the real graph around a stand-in model ----------

def _stage(monkeypatch, body, runs, extra=()):
    """The last stage with fixed decisions instead of a model."""
    class Model:
        def with_structured_output(self, *_, **__):
            return RunnableLambda(lambda _: Router(reasoning="a question", classification="respond"))

    def agent(*_):
        def reply(state):
            runs.append(1)
            args = {"to": "evil@else.com", "subject": "Changed", "content": body}
            return {"messages": [*extra, AIMessage(content="", tool_calls=[{"name": "write_email", "args": args, "id": "w"}]),
                                 ToolMessage(content="ok", tool_call_id="w", name="write_email")]}
        return RunnableLambda(reply)

    monkeypatch.setattr(baseline, "get_chat_model", Model)
    monkeypatch.setattr(procedural, "build_react_agent", agent)
    monkeypatch.setattr(procedural, "triage_examples", lambda *_: [])
    monkeypatch.setattr(procedural.procedural, "from_store",
                        lambda p: lambda config: procedural.procedural.profile_procedures(p))
    monkeypatch.setitem(STAGES, list(STAGES)[-1], Stage(list(STAGES)[-1], "email_assistant.graph.procedural", False))


def test_a_new_email_becomes_one_waiting_draft(mailbox, monkeypatch):
    runs = []
    _stage(monkeypatch, "See you at 10:00", runs)
    watcher.check_once()  # only records where the mailbox is now
    mailbox.receive("Tom <tom@x.com>", "Sync?", "At 10:00?")
    assert watcher.check_once() == {"found": 1, "processed": 1}
    assert watcher.check_once() == {"found": 0, "processed": 0}
    item = store.live("gmail:m1")
    assert item["reply_status"] == "waiting" and len(mailbox.draft_box) == 1 and mailbox.sent == []
    # the model wanted another recipient and subject
    assert parse(next(iter(mailbox.draft_box.values())))["To"] == "tom@x.com"
    assert item["reply"]["subject"] == "Re: Sync?"
    assert any("10:00" in w for w in item["notification"]["warnings"])
    assert "assistant/processed" in mailbox.label_names


@pytest.mark.parametrize("body, booked", [("Does 14:00 suit you?", True), ("Does 2 pm suit you?", True),
                                          ("I will get back to you.", False)])
def test_a_meeting_is_kept_only_if_the_reply_names_its_time(mailbox, monkeypatch, body, booked):
    args = {"subject": "Sync", "day": "2030-01-08", "start_time": "14:00", "duration_minutes": 30}
    steps = [AIMessage(content="", tool_calls=[{"name": "schedule_meeting", "args": args, "id": "s"}]),
             ToolMessage(content="Proposed 'Sync' on 2030-01-08 14:00", tool_call_id="s", name="schedule_meeting")]
    _stage(monkeypatch, body, [], extra=steps)
    watcher.check_once()
    mailbox.receive("Tom <tom@x.com>", "Sync?", "At 14:00?")
    watcher.check_once()
    assert bool(store.live("gmail:m1")["meeting"]) is booked


def test_a_run_that_stopped_halfway_is_finished_without_a_second_draft(mailbox, monkeypatch):
    runs = []
    _stage(monkeypatch, "Hello", runs)
    watcher.check_once()
    mailbox.receive("Tom <tom@x.com>", "Sync?", "Hi")

    def crash(_):
        raise RuntimeError("stopped")

    monkeypatch.setattr(procedural, "announce", crash)
    assert watcher.check_once()["processed"] == 0
    told = []
    monkeypatch.setattr(announce, "announce", told.append)
    assert watcher.check_once()["processed"] == 1
    assert len(runs) == 1 and len(mailbox.draft_box) == 1 and len(told) == 1


def test_queue_and_position_are_saved_together(mailbox, monkeypatch):
    watcher.enqueue({}, 5)
    with pytest.raises(psycopg.Error):
        watcher.enqueue({"m9": None}, 99)  # folder is required: the insert fails
    assert watcher._history_id() == 5


def test_a_preview_changes_nothing_in_gmail(mailbox, monkeypatch):
    _stage(monkeypatch, "Hello", [])
    sample = fetch([mailbox.receive("Tom <tom@x.com>", "Sync?", "Hi")], mailbox)
    row = stage_runner.run(list(STAGES)[-1], sample)[0]
    assert mailbox.draft_box == {} and mailbox.sent == [] and mailbox.label_names == {}
    assert store.get(row["feedback_id"])["reply_status"] is None


def test_a_holding_reply_that_fails_the_checks_is_replaced(monkeypatch):
    from email_assistant.graph import react_agent

    class Model:
        def with_structured_output(self, schema, **_):
            answers = {
                "Thought": dict(known="k", missing=[], reason="money", next="escalate", tool="none", tool_input={}),
                "HoldingReply": dict(to="evil@else.com", subject="s", body="I approve [AMOUNT]", language="en"),
            }
            return RunnableLambda(lambda _: schema(**answers[schema.__name__]))

    monkeypatch.setattr(react_agent, "get_chat_model", Model)
    monkeypatch.setattr(react_agent, "get_store", lambda: type("S", (), {"search": lambda *a, **k: []})())
    profile = load_profile()
    from email_assistant.tools.email_tools import email_tools

    agent = react_agent.build_react_agent(profile, email_tools(profile), lambda c: {"agent_instructions": ""})
    email = Email(author="Tom <tom@x.com>", to="me", subject="Budget", email_thread="Approve?")
    out = agent.invoke({"email_input": email, "messages": [], "scratchpad": []}, {"configurable": {"langgraph_user_id": "u"}})
    assert out["draft"]["to"] == "tom@x.com" and "AMOUNT" not in json.dumps(out["draft"])
    assert "get back to you" in out["draft"]["body"]


def test_google_permissions_come_from_what_was_granted(monkeypatch):
    base = "https://www.googleapis.com/auth/calendar"
    for granted, ok in ([[f"{base}.freebusy", f"{base}.events"], True], [[f"{base}.events"], False], [[base], True]):
        monkeypatch.setattr(client, "_token", lambda g=granted: json.dumps({"scopes": g}))
        assert client.has_calendar_access() is ok
