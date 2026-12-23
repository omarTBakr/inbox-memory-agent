# Architecture

![The whole system, from setup to feedback](../software_engineering/5_system_sequence_diagram/system_sequence_diagram.png)

## One email, start to finish

1. The **watcher** asks Gmail what is new since the last check, and saves the found emails and the new position together.
2. The **triage router** reads your rules and the most similar corrected emails, then answers ignore, notify or respond.
3. For *respond*, the **reply agent** searches its memory, checks the calendar, writes a draft and reviews it.
4. **notify_user** records the run, saves the reply as a Gmail draft and tells you on Telegram.
5. You send, discard or correct. Corrections go into memory and change the next decision.

## Built in four stages

Each stage is a complete graph that adds one thing, so its effect can be compared. Gmail uses the last one.

| Stage | Adds | Graph |
|---|---|---|
| 01 | triage and a reply agent with tools | [graph](graphs/01_baseline.md) |
| 02 | semantic memory: facts | [graph](graphs/02_semantic_memory.md) |
| 03 | episodic memory: labelled examples | [graph](graphs/03_semantic_episodic.md) |
| 04 | procedural memory: rules rewritten from feedback, notifications | [graph](graphs/04_semantic_episodic_procedural.md) |

## Services

| Service | Used for | Port |
|---|---|---|
| App (FastAPI + built React app) | API, web app, watcher, Telegram listener | 8000 |
| PostgreSQL + pgvector | long-term memory, settings, encrypted secrets, email queue, feedback | 5433 |
| Ollama (on the host) | chat model and embeddings | 11434 |
| Langfuse (optional) | traces, scores, prompt versions | 3000 |
| MLflow (optional) | one run per stage execution | 5000 |

## Configuration

| Source | Read by | Holds |
|---|---|---|
| The web app (saved in Postgres, every version kept; secrets encrypted) | `config_store` | profile, notifications, Gmail, calendar, models |
| `.env` (template `.env.example`) | `settings.get_settings()` | infrastructure, and defaults until a section is saved in the app |
| `config/user_profile.yml` | `profile.load_profile()` | default profile and triage rules |
| `prompts/*.yml` | `prompts.get_prompt()` | every text sent to a model ([how prompts work](../prompts/README.md)) |

## Folders

```
src/email_assistant/
  graph/          triage, reply agent, the four stages
  memory/         semantic, episodic and procedural memory on Postgres
  gmail/          Google login, reading, watcher, drafts and sending
  gcal.py         free times and booking
  notifications/  Telegram messages, buttons and listener
  feedback/       handled emails, ratings and what they change
  api/            FastAPI routes
ui/               React app
prompts/          one file per prompt
config/           default profile, choices, setup guide
data/             sample emails
demo/             the demo video and the script that records it
```

## API

All under `/api`; the full list with schemas is at `/docs` on the running app.

| Route | Does |
|---|---|
| `GET /feedback` | handled emails with decision, steps, reply and feedback |
| `POST /feedback/{id}` | rate, correct the label, explain, not spam |
| `POST /feedback/{id}/reply` | `send` or `discard` the waiting reply |
| `GET`, `DELETE /memory/{kind}` | browse, search and forget |
| `GET`, `PUT /config/{section}` | settings, with version history |
| `/gmail/*`, `/notifications/*`, `/models/*`, `/runs/*`, `/health` | connect, test and run |
