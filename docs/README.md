# Documentation

- **[architecture.md](architecture.md)**: the parts, one email from arrival to answer, configuration, folders, API.
- **[SETUP_GUIDE.md](SETUP_GUIDE.md)**: every setup step with troubleshooting (generated from `config/guides.yml`).
- **[LANGFUSE.md](LANGFUSE.md)**: tracing in depth. **[APPIMAGE.md](APPIMAGE.md)**: the single-file Linux app.
- **[software_engineering/](../software_engineering/README.md)**: user stories and UML.

## Features

| # | Feature | Page | Diagram |
|---|---|---|---|
| 1 | Triage and the reply guards | [01_triage](features/01_triage.md) | [new email](../software_engineering/6_sequence_diagram/uc01_process_new_email.png) |
| 2 | Memory: facts, examples, rules | [02_memory](features/02_memory.md) | [correct a label](../software_engineering/6_sequence_diagram/uc06_correct_label.png), [teach](../software_engineering/6_sequence_diagram/uc07_teach_procedural.png) |
| 3 | The reply agent | [03_reply_agent](features/03_reply_agent.md) | [ReAct agent](../software_engineering/6_sequence_diagram/uc03_reply_with_react_agent.png) |
| 4 | Gmail: watcher, drafts, approval | [04_gmail_replies](features/04_gmail_replies.md) | [approve a reply](../software_engineering/6_sequence_diagram/uc20_approve_reply.png) |
| 5 | Google Calendar | [05_calendar](features/05_calendar.md) | [book a meeting](../software_engineering/6_sequence_diagram/uc21_book_meeting.png) |
| 6 | Telegram and feedback | [06_telegram_and_feedback](features/06_telegram_and_feedback.md) | [thumbs](../software_engineering/6_sequence_diagram/uc05_thumbs_feedback.png), [digest](../software_engineering/6_sequence_diagram/uc12_ignored_digest.png) |
| 7 | Web app | [07_web_app](features/07_web_app.md) | [setup wizard](../software_engineering/6_sequence_diagram/uc14_setup_wizard_save.png) |
| 8 | Tracing with Langfuse, runs with MLflow | [08_tracing](features/08_tracing.md) | |
| 9 | Tests and development | [09_tests_and_development](features/09_tests_and_development.md) | |
