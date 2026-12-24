from types import SimpleNamespace

from email_assistant.api.routers import runs
from email_assistant.gmail import messages


def test_an_empty_gmail_search_names_the_filter_to_change(monkeypatch):
    monkeypatch.setattr(messages, "recent", lambda count, query: [])
    monkeypatch.setattr(runs.config_store, "section", lambda name: SimpleNamespace(query="from:ann@example.org"))
    monkeypatch.setitem(runs._jobs, "job", {"status": "running"})

    runs._work("job", "any stage", gmail_count=5)

    job = runs._jobs["job"]
    assert job["status"] == "error"
    assert job["error"] == "No emails match your Gmail filter “from:ann@example.org”. Change Query in Settings → Gmail."
