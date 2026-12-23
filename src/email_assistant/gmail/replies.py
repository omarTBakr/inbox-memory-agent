"""Replies in Gmail: save as a draft in the right thread, then send or discard it.

    creating -> waiting (approve) --Send--> sending -> sent
             |                    --Discard--> discarding -> discarded
             -> draft (draft_only)
             -> sending -> sent (auto_send, only without warnings)

Every reply starts as a draft, so what is sent is exactly what can be read in Gmail (including
your own edits). Who receives it comes from the email's headers, never from the model. Each
step is claimed in one database update, so a double tap or two processes can't send twice.
"""

import base64
import logging
from email.message import EmailMessage

from googleapiclient.errors import HttpError

from email_assistant import config_store, gcal
from email_assistant.emails import Email, reply_address
from email_assistant.feedback import store
from email_assistant.gmail.client import get_service
from email_assistant.prompts import get_prompt

log = logging.getLogger(__name__)

# marks our own drafts, so a retry finds the one it already made
ITEM_HEADER = "X-Inbox-Memory-Agent"


def status_text(status: str) -> str:
    return get_prompt("notifications/reply_status").config[status]


def _one_line(text: str) -> str:
    return " ".join(text.split())


def reply_subject(subject: str) -> str:
    # Gmail only keeps a reply in the thread when the subject matches
    subject = _one_line(subject)
    return subject if subject.lower().startswith("re:") else f"Re: {subject}"


def build_message(email: Email, body: str, item_id: str) -> dict:
    """The Gmail API message for a reply to `email`."""
    meta = email["reply"]
    message = EmailMessage()
    message["To"] = reply_address(email)
    message["Subject"] = reply_subject(email["subject"])
    if meta["message_id"]:
        message["In-Reply-To"] = _one_line(meta["message_id"])
        message["References"] = _one_line(f"{meta['references']} {meta['message_id']}")
    message[ITEM_HEADER] = item_id
    message.set_content(body)
    return {"raw": base64.urlsafe_b64encode(message.as_bytes()).decode(), "threadId": meta["thread_id"]}


def _find_draft(gmail, thread_id: str, item_id: str) -> str | None:
    """The draft an interrupted run already made for this item."""
    page = None
    while True:
        listed = gmail.users().drafts().list(userId="me", maxResults=100, pageToken=page).execute()
        for draft in listed.get("drafts", []):
            if draft["message"].get("threadId") != thread_id:
                continue
            full = gmail.users().drafts().get(userId="me", id=draft["id"], format="metadata").execute()
            headers = {h["name"].lower(): h["value"] for h in full["message"]["payload"].get("headers", [])}
            if headers.get(ITEM_HEADER.lower()) == item_id:
                return draft["id"]
        page = listed.get("nextPageToken")
        if not page:
            return None


def deliver(item_id: str, mode: str, warnings: list[str], gmail=None) -> str:
    """Save the item's reply as a draft and, in auto_send mode without warnings, send it. Returns its status."""
    item = store.get(item_id)
    email, reply = item["email"], item["reply"]
    gmail = gmail or get_service()
    draft_id = _find_draft(gmail, email["reply"]["thread_id"], item_id)
    if not draft_id:
        message = build_message(email, reply["content"], item_id)
        draft_id = gmail.users().drafts().create(userId="me", body={"message": message}).execute()["id"]
    status = "draft" if mode == "draft_only" else "waiting"
    store.update(item_id, draft_id=draft_id, reply_status=status)
    if mode == "auto_send" and not warnings:
        send(item_id, gmail)
        return store.get(item_id)["reply_status"]
    return status


def send(item_id: str, gmail=None) -> str:
    """Send a waiting reply once, then book its meeting. Returns what happened, for the user."""
    item = store.claim_reply(item_id, "waiting", "sending")
    if not item:
        return status_text((store.get(item_id) or {}).get("reply_status") or "none")
    meeting = gcal.Meeting.model_validate(item["meeting"]) if item["meeting"] else None
    try:
        if meeting and not gcal.still_free(meeting):
            store.update(item_id, reply_status="waiting")
            return status_text("taken")
        gmail = gmail or get_service()
    except Exception as e:  # nothing was sent yet: the user can try again
        store.update(item_id, reply_status="waiting")
        return f"{status_text('not_sent')} {e}"
    try:
        gmail.users().drafts().send(userId="me", body={"id": item["draft_id"]}).execute()
    except HttpError as e:
        gone = e.resp.status == 404  # deleted, or already sent from Gmail
        definite = 400 <= e.resp.status < 500
        status = "gone" if gone else "waiting" if definite else "unknown"
        store.update(item_id, reply_status=status)
        return status_text("gone" if gone else "not_sent" if definite else "unknown")
    except Exception as e:  # no answer from Gmail: it may have been sent, so never retry
        log.warning("Reply %s: no answer from Gmail: %s", item_id, e)
        store.update(item_id, reply_status="unknown")
        return status_text("unknown")
    store.update(item_id, reply_status="sent")
    if not meeting:
        return status_text("sent")
    try:
        store.update(item_id, event_id=gcal.book(meeting))
        return f"{status_text('sent')} {status_text('booked')}"
    except Exception as e:
        log.warning("Meeting for %s was not booked: %s", item_id, e)
        return f"{status_text('sent')} {status_text('not_booked')}"


def discard(item_id: str, gmail=None) -> str:
    """Delete the draft of a waiting reply; nothing is sent."""
    item = store.claim_reply(item_id, "waiting", "discarding")
    if not item:
        return status_text((store.get(item_id) or {}).get("reply_status") or "none")
    try:
        (gmail or get_service()).users().drafts().delete(userId="me", id=item["draft_id"]).execute()
    except HttpError as e:
        if e.resp.status != 404:
            store.update(item_id, reply_status="waiting")
            return status_text("not_discarded")
    except Exception:
        store.update(item_id, reply_status="waiting")
        return status_text("not_discarded")
    store.update(item_id, reply_status="discarded")
    return status_text("discarded")


def add_processed_label(gmail, message_id: str) -> None:
    """Label a handled email (created on first use); a failure never fails the run."""
    name = config_store.section("gmail").processed_label.strip()
    if not name:
        return
    try:
        labels = gmail.users().labels()
        found = next((l["id"] for l in labels.list(userId="me").execute().get("labels", []) if l["name"] == name), None)
        found = found or labels.create(userId="me", body={"name": name}).execute()["id"]
        gmail.users().messages().modify(userId="me", id=message_id, body={"addLabelIds": [found]}).execute()
    except Exception as e:
        log.warning("Could not label %s: %s", message_id, e)
