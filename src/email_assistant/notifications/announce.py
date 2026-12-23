"""Tell the user about a handled email, from its feedback row (so an interrupted run can still do it)."""

from email_assistant import config_store
from email_assistant.feedback import store
from email_assistant.notifications.push import push
from email_assistant.notifications.schemas import NotifiedNotification, RespondedNotification
from email_assistant.notifications.summary import render
from email_assistant.notifications.telegram_bot import feedback_keyboard


def announce(item_id: str) -> list[dict]:
    """Push the row's notification to the user's channels; one result per channel."""
    cfg = config_store.section("notifications")
    item = store.get(item_id)
    # a reply waiting for approval is always shown, whatever the user chose to be told about
    if item["classification"] not in cfg.notify_on and item["reply_status"] != "waiting":
        return []
    model = RespondedNotification if item["classification"] == "respond" else NotifiedNotification
    text = render(model.model_validate(item["notification"]), item["reply_status"] or "simulated", item["meeting"])
    results = push(text, cfg, keyboard=feedback_keyboard(item))
    message_id = next((r["message_id"] for r in results if r["channel"] == "telegram" and r.get("message_id")), None)
    if message_id:
        store.update(item_id, telegram_message_id=message_id)
    return [{"text": text, **r} for r in results]
