# Gmail: watcher, drafts, approval

## What it does
Handles new mail as it arrives and saves each reply as a draft in the same conversation.

| Approval mode | What happens |
|---|---|
| `approve` (default) | draft saved; sent when you tap **Send** in Telegram or on the Inbox page |
| `draft_only` | draft saved; you send it from Gmail |
| `auto_send` | sent directly; waits for approval if any check raised a warning |

## How it works
- **Watcher** (`gmail/watcher.py`): asks Gmail for changes since the last position. The found emails and the new position are saved
  in one transaction, so a crash loses nothing. A lock lets only one watcher work on a mailbox.
- **Right conversation** (`gmail/replies.py`): thread id, `In-Reply-To` and `References` come from the original email. So does the
  recipient (`Reply-To`, else `From`): the model cannot choose who gets the mail.
- **Sent once**: Send first claims the reply in the database (`waiting` → `sending`). A second tap finds nothing to claim.
- **No second draft**: each draft carries the id of its email, and an interrupted run looks for it before creating one.
- **No clear answer from Gmail** while sending: the status becomes *check your Sent folder* and it is not sent again.
- Samples and previews never change anything in Gmail; only the watcher does.

## Settings
**Settings → Gmail**: approval mode, watcher on/off, search query, Spam, check interval, label for handled emails.

## Tests
`tests/test_replies.py`, with a stand-in for the Gmail API (`tests/fakes.py`).

## Known limits
Attachments are not read. Google asks you to reconnect about every 7 days while your client is in testing mode.

## Diagram
![Gmail: watcher, drafts, approval](../../software_engineering/6_sequence_diagram/uc20_approve_reply.png)
