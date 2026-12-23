r"""Stage 04 graph: semantic + episodic + procedural memory, and push notifications.

    START -> triage_router --respond--> response_agent (ReAct, graph/react_agent.py) -> notify_user -> END
                          \--notify / ignore-------------------^

Triage rules and agent instructions come from procedural memory (rewritten by
`make teach` or 👍/👎 feedback). notify_user records every handled email for feedback,
pushes a validated notification with 👍/👎 to Telegram (respond / notify, per notify_on),
and queues ignored emails for the daily digest.
"""

import logging

from langchain_core.runnables import RunnableConfig
from langgraph.store.base import BaseStore

from email_assistant import config_store
from email_assistant.feedback import store as feedback_store
from email_assistant.gmail import replies
from email_assistant.graph.baseline import build_email_graph
from email_assistant.graph.common import State, trajectory
from email_assistant.graph.react_agent import build_react_agent, times_in
from email_assistant.memory import procedural
from email_assistant.memory.episodic import triage_examples
from email_assistant.memory.semantic import semantic_memory_tools
from email_assistant.notifications.announce import announce
from email_assistant.notifications.summary import build
from email_assistant.profile import Profile, load_profile
from email_assistant.tools.email_tools import email_tools, proposed_meeting
from email_assistant.tracing import score

log = logging.getLogger(__name__)


def build_graph(profile: Profile | None = None, store: BaseStore | None = None):
    profile = profile or load_profile()
    tools = email_tools(profile) + semantic_memory_tools(profile)
    tool_names = {t.name for t in tools}

    def notify_user(state: State, config: RunnableConfig) -> dict:
        """Record the run for feedback, save the reply in Gmail, then push a validated notification."""
        cfg = config_store.section("notifications")
        run = config.get("configurable", {})
        classification = state["classification"]
        if classification == "ignore" and not cfg.ignored_digest:
            return {"notifications": []}
        item_id = feedback_store.new_id()
        score(run.get("trace_id"), "triage_classification", classification, data_type="CATEGORICAL")
        record = {
            "stage": run.get("stage", "04_semantic_episodic_procedural"),
            "email_ref": run.get("email_ref", ""),
            "email": dict(state["email_input"]),
            "classification": classification,
            "reasoning": state["triage_reasoning"],
            "trajectory": procedural.compact_trajectory(trajectory(state)),
            "trace_id": run.get("trace_id"),
            "mlflow_run_id": run.get("mlflow_run_id"),
            "live": bool(run.get("live")),
        }
        if classification == "ignore":  # waits for the ignored-email digest
            feedback_store.create(item_id, **record)
            return {"notifications": [], "feedback_id": item_id}
        notification = build(state, item_id, record["email_ref"], tool_names)
        score(run.get("trace_id"), "notification_warnings", len(notification.warnings),
              comment="; ".join(notification.warnings) or None)
        record["notification"] = notification.model_dump(mode="json")
        # previews and sample emails stop here: only the watcher may change anything in Gmail
        written = getattr(notification, "replies", []) if record["live"] and state["email_input"].get("reply") else []
        if written:
            meeting = proposed_meeting(state.get("messages", []), profile, attendee=written[-1].to)
            if meeting and f"{meeting.start:%H:%M}" not in times_in(written[-1].content):
                meeting = None  # the reply went another way (e.g. a holding reply): nothing to book
            record |= {"reply": written[-1].model_dump(), "reply_status": "creating",
                       "meeting": meeting.model_dump(mode="json") if meeting else None}
        feedback_store.create(item_id, **record)
        if written:
            save_reply(item_id, notification.warnings)
        return {"notifications": announce(item_id), "feedback_id": item_id}

    return build_email_graph(
        profile,
        tools,
        name="semantic_episodic_procedural",
        store=store,
        examples=triage_examples,
        procedures=procedural.from_store(profile),
        notify=notify_user,
        response_agent=build_react_agent,
    )


def save_reply(item_id: str, warnings: list[str]) -> None:
    """Save (and in auto_send mode send) the reply; a Gmail problem is reported, not raised."""
    try:
        replies.deliver(item_id, config_store.section("gmail").approval_mode, warnings)
    except Exception as e:
        log.warning("Reply %s was not saved in Gmail: %s", item_id, e)
        if feedback_store.get(item_id)["reply_status"] == "creating":
            feedback_store.update(item_id, reply_status="failed")
