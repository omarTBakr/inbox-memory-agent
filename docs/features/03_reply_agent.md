# The reply agent

## What it does
Writes the reply for emails classified *respond*, or a short holding reply when the decision is yours.

## How it works
A ReAct agent built as its own graph (`graph/react_agent.py`):

| Step | What happens |
|---|---|
| gather_context | looks up what it knows about the sender and subject |
| think | states what is known and missing, and picks: use a tool, draft, or escalate |
| act | calls a tool: memory, calendar |
| draft_reply | writes the reply and lists its facts with their source |
| review | code checks first, then a second model call as critic; one revision by default |
| escalate | holding reply, and a note telling you why |
| send | records the reply; [Gmail](04_gmail_replies.md) saves it as a draft |

The code checks (`check_draft`) reject placeholders, internal notes, a wrong recipient, and times that appear neither in the
email nor in a tool result. The holding reply passes the same checks; if it fails, a fixed text is used.

## Settings
**Settings → Profile**: tone, signature, languages, and *Escalate when* (topics it must never decide).
`REACT_MAX_STEPS` (6), `REACT_MAX_REVISIONS` (1).

## Tests
`tests/test_react_agent.py`.

## Diagram
![The reply agent](../../software_engineering/6_sequence_diagram/uc03_reply_with_react_agent.png)
