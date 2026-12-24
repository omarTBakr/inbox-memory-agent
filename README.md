<p align="center">
  <img src="docs/assets/icon.svg" alt="Inbox Memory Agent icon" width="128" height="128">
</p>

<h1 align="center">Inbox Memory Agent</h1>

<p align="center">
  An email assistant with long-term memory, built on LangGraph
</p>

<div align="center">

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/omarrbakr/)[![Gmail](https://img.shields.io/badge/Email-EA4335?style=for-the-badge&logo=gmail&logoColor=white)](mailto:bakro0298@gmail.com)[![LeetCode](https://img.shields.io/badge/LeetCode-FFA116?style=for-the-badge&logo=leetcode&logoColor=black)](https://leetcode.com/u/omar_bakr/)[![Portfolio](https://img.shields.io/badge/Portfolio-333333?style=for-the-badge&logo=googlechrome&logoColor=white)](https://omartbakr.github.io/)

</div>

It reads new Gmail messages, decides what deserves your attention, and writes replies you approve with one tap.
When you correct it, it remembers: the next similar email is handled the way you wanted. It runs on a local model.

## Demo

[![Demo: an email is triaged, answered after a calendar check, sent, and a correction changes the next decision](demo/walkthrough.gif)](https://omartbakr.github.io/demos/inbox-memory-agent.mp4)

[Watch the video](https://omartbakr.github.io/demos/inbox-memory-agent.mp4) (50 seconds). The model, memory and pipeline are the
real ones; the emails are invented, and Gmail and Calendar are stand-ins so no real mailbox is shown.
The waits for the model are cut. [How it is recorded](demo/README.md).

## What it does

- **Triage.** Every email becomes *ignore*, *notify* or *respond*, with the reason.
- **Replies you approve.** Saved as a Gmail draft in the same conversation. **Send** or **Discard** it in Telegram or the web app.
- **Calendar.** It offers only times you are free, and books the meeting when you send the reply.
- **Three kinds of memory.** Facts about people and projects, corrected emails as examples, and rules rewritten from your feedback.
- **Leaves decisions to you.** Money, legal and other topics you list get a short holding reply and a note to you.
- **Tracing.** Every model call, its cost and your feedback in Langfuse.

## How it works

```mermaid
flowchart LR
    G[Gmail watcher] --> T{Triage}
    T -->|ignore| D[Daily digest]
    T -->|notify| N[Telegram / web app]
    T -->|respond| R[Reply agent<br/>think, use tools, draft, review]
    R <--> C[(Calendar)]
    R --> P[Gmail draft] --> N
    N -->|Send| S[Sent + meeting booked]
    N -->|correction| M[(Memory<br/>facts, examples, rules)]
    M --> T
    M --> R
```

The graph is built with **LangGraph**, the memory with **LangMem** on **PostgreSQL + pgvector**, the API with **FastAPI**
and the web app with **React**. Models run on **Ollama** by default; any OpenAI-compatible API works too.
More in [docs/architecture.md](docs/architecture.md).

## Quick start

Needs Docker, Python 3.12, Node and [Ollama](https://ollama.com).

```bash
make setup                   # .env with generated passwords, virtual environment, dependencies
make up                      # Postgres, Langfuse, MLflow
make pull-models             # the local chat and embedding models
make check-env db-init       # check the settings, create the tables
make ui-install app          # build the web app, serve everything on http://localhost:8000
```

The setup wizard then walks through your profile, Telegram, Gmail and the calendar:
[step-by-step guide](docs/SETUP_GUIDE.md) or [setup video](https://omartbakr.github.io/demos/inbox-memory-agent-setup.mp4) (2 minutes). No Gmail yet? **Setup → Review** runs the sample emails.
On Linux there is also an [AppImage](docs/APPIMAGE.md).

## Documentation

| | |
|---|---|
| [docs/](docs/README.md) | architecture and one page per feature |
| [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md) | Telegram bot, Google client, calendar, models, troubleshooting |
| [docs/LANGFUSE.md](docs/LANGFUSE.md) | what is traced, which numbers to watch |
| [software_engineering/](software_engineering/README.md) | user stories, use case, class and sequence diagrams |

## Limits

- Triage quality has not been measured on a labelled test set; the sample emails are checks, not a benchmark.
- One mailbox and one user per installation.
- Gmail access uses your own Google client in testing mode, so Google asks you to reconnect about every 7 days.
- A meeting is booked at the suggested time, even if you change the time in the draft.
