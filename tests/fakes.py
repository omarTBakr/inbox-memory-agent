"""In-memory stand-ins for the Gmail and Calendar APIs: same call shapes, nothing leaves the process."""

import base64
import itertools
from email import message_from_bytes
from types import SimpleNamespace

from googleapiclient.errors import HttpError


def http_error(status: int) -> HttpError:
    return HttpError(SimpleNamespace(status=status, reason="test"), b"")


class _Call:
    def __init__(self, fn):
        self.execute = fn


class FakeGmail:
    """Messages, drafts, labels and history of one mailbox."""

    def __init__(self):
        self.inbox: dict[str, dict] = {}
        self.draft_box: dict[str, dict] = {}
        self.sent: list[dict] = []
        self.label_names: dict[str, str] = {}
        self.fail_send: Exception | None = None
        self._history, self._ids = [], itertools.count(1)

    def receive(self, sender: str, subject: str, body: str, **headers) -> str:
        """A new email arrives; returns its id."""
        n = next(self._ids)
        values = {"From": sender, "To": "me@example.com", "Subject": subject, "Message-ID": f"<m{n}@mail>"} | {
            k.replace("_", "-"): v for k, v in headers.items()}
        self.inbox[f"m{n}"] = {
            "id": f"m{n}", "threadId": f"t{n}", "labelIds": ["INBOX", "UNREAD"],
            "payload": {"headers": [{"name": k, "value": v} for k, v in values.items()], "mimeType": "text/plain",
                        "body": {"data": base64.urlsafe_b64encode(body.encode()).decode()}},
        }
        self._history.append((n, f"m{n}"))
        return f"m{n}"

    # users().<resource>().<method>(...).execute()
    def users(self):
        return self

    def getProfile(self, userId):
        return _Call(lambda: {"historyId": str(self._history[-1][0] if self._history else 0)})

    def history(self):
        def list_(userId, startHistoryId, historyTypes, labelId, pageToken):
            added = [{"messagesAdded": [{"message": {"id": i, "labelIds": [labelId]}}]}
                     for n, i in self._history if n > startHistoryId and labelId in self.inbox[i]["labelIds"]]
            return _Call(lambda: {"history": added, "historyId": self.getProfile("me").execute()["historyId"]})
        return SimpleNamespace(list=list_)

    def messages(self):
        def modify(userId, id, body):
            def run():
                labels = self.inbox[id]["labelIds"]
                labels[:] = [l for l in labels if l not in body.get("removeLabelIds", [])] + body.get("addLabelIds", [])
            return _Call(run)
        return SimpleNamespace(
            get=lambda userId, id, format: _Call(lambda: self.inbox[id]),
            list=lambda userId, q, maxResults, includeSpamTrash: _Call(lambda: {"messages": [{"id": i} for i in self.inbox]}),
            modify=modify,
        )

    def labels(self):
        def create(userId, body):
            return _Call(lambda: {"id": self.label_names.setdefault(body["name"], f"L{len(self.label_names)}")})
        return SimpleNamespace(
            list=lambda userId: _Call(lambda: {"labels": [{"id": i, "name": n} for n, i in self.label_names.items()]}),
            create=create,
        )

    def drafts(self):
        def need(draft_id):
            if draft_id not in self.draft_box:
                raise http_error(404)
            return self.draft_box[draft_id]

        def create(userId, body):
            def run():
                key = f"d{next(self._ids)}"
                self.draft_box[key] = body["message"]
                return {"id": key}
            return _Call(run)

        def send(userId, body):
            def run():
                draft = need(body["id"])
                if self.fail_send:
                    raise self.fail_send
                self.sent.append(self.draft_box.pop(body["id"]))
                return draft
            return _Call(run)

        def get(userId, id, format):
            headers = parse(need(id)).items()
            return _Call(lambda: {"id": id, "message": {"payload": {"headers": [{"name": k, "value": v} for k, v in headers]}}})

        return SimpleNamespace(
            create=create, send=send, get=get,
            delete=lambda userId, id: _Call(lambda: (need(id), self.draft_box.pop(id))),
            list=lambda userId, maxResults, pageToken: _Call(
                lambda: {"drafts": [{"id": k, "message": {"threadId": m["threadId"]}} for k, m in self.draft_box.items()]}),
        )


def parse(message: dict):
    """The email inside a Gmail API message."""
    return message_from_bytes(base64.urlsafe_b64decode(message["raw"]))


class FakeCalendar:
    """Busy times and booked events of one calendar."""

    def __init__(self, busy: list[tuple[str, str]] = ()):
        self.busy = [{"start": a, "end": b} for a, b in busy]
        self.booked: list[dict] = []
        self.error: Exception | None = None

    def freebusy(self):
        def run(body):
            if self.error:
                raise self.error
            return {"calendars": {body["items"][0]["id"]: {"busy": self.busy}}}
        return SimpleNamespace(query=lambda body: _Call(lambda: run(body)))

    def events(self):
        def insert(calendarId, body, sendUpdates):
            def run():
                if self.error:
                    raise self.error
                self.booked.append(body)
                return {"id": f"e{len(self.booked)}"}
            return _Call(run)
        return SimpleNamespace(insert=insert)
