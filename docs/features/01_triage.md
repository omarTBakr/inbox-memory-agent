# Triage and the reply guards

## What it does
Sorts every email into **ignore**, **notify** or **respond**, and says why.

## How it works
`triage_router` in `graph/baseline.py` gives the model the email, your three rules and up to three similar emails you
corrected before. The answer must fit a fixed schema (`Router`: reasoning, classification).

Two rules are enforced in code after the model has answered. They turn *respond* into *notify*:

- **Spam** is reported at most, never answered.
- **Mailing lists, no-reply addresses and automatic mail** are never answered (`emails.is_answerable`), recognised by headers
  such as `List-Unsubscribe`, `Auto-Submitted` and `Precedence`.

## Settings
The rules are in **Settings → Profile** and are the starting point; feedback refines them ([memory](02_memory.md)).
`EPISODIC_TOP_K` (3) and `EPISODIC_MIN_SCORE` (0.75) decide how many past emails are shown and how similar they must be.

## Tests
`tests/test_baseline.py`, `tests/test_replies.py`.

## Known limits
No accuracy figure: there is no labelled test set yet, only sample emails.

## Diagram
![Triage and the reply guards](../../software_engineering/6_sequence_diagram/uc01_process_new_email.png)
