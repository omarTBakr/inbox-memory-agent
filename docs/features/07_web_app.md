# Web app

## What it does

| Page | |
|---|---|
| **Inbox** | every handled email: its text, the agent's steps, the reply with Send / Discard, and the feedback |
| **Memory** | facts, labelled examples and rules; search, forget, compare versions |
| **Tracing** | headline numbers from Langfuse and the Langfuse pages themselves |
| **Setup** | the wizard: system, profile, Telegram, Gmail, calendar, models, a test run |
| **Settings** | the same sections, with the history of every saved version |

![The Inbox page](../assets/inbox.png)

## How it works
React and Mantine in `ui/`, served by the API once built. Forms are generated from the models in `config_models.py`, so a new setting
needs no UI code. Leaving a form with unsaved changes asks first. Light and dark follow the system, or the button in the header.

## Run it
```bash
make app       # build and serve on :8000
make ui-dev    # development server on :5173, next to `make api`
```
