# Telegram and feedback

## What it does
Tells you what was done, and turns your answer into memory.

| You do | It learns |
|---|---|
| **Send** / **Discard** | nothing; it decides the waiting reply |
| 👍 | this decision was right: kept as an example |
| *ignore / notify / respond* | the right label: kept as an example |
| 👎, then a reply in words | rules or reply instructions are rewritten |
| **📥 Not spam** | the email moves to your Inbox and is remembered as worth reporting |

Ignored emails come once a day in a digest with the same buttons, so a wrong *ignore* is not lost.

## How it works
The listener (`notifications/telegram_bot.py`) runs inside the app and accepts only your chat id. Telegram and the Inbox page call the
same functions in `feedback/apply.py`. The text of every message is a template in `prompts/notifications/`.

## Settings
**Settings → Notifications**: channel, chat id, which decisions to report, digest time. *Dry run* prints instead of sending.

## Tests
`tests/test_telegram_keyboards.py`, `tests/test_spam.py`.
