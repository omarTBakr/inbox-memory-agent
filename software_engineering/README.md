# Software Engineering Docs

UML for the Inbox Memory Agent, in PlantUML, based on the code in `src/email_assistant/`.

| Folder | Contents |
|---|---|
| [1_use_case_diagram/](1_use_case_diagram/use_case_diagram.png) | Actors, external systems and use cases |
| [2_use_cases/](2_use_cases/use_cases.md) | User stories UC01–UC21 (story, priority, sprint) |
| [3_class_diagram/](3_class_diagram/) | One class diagram per subsystem: graph and agents, memory, Gmail and calendar, notifications and feedback, config and API |
| [4_system_class_diagram/](4_system_class_diagram/system_class_diagram.png) | The whole system on one class diagram |
| [5_system_sequence_diagram/](5_system_sequence_diagram/system_sequence_diagram.png) | End to end: setup → new email → reply → approval → feedback → memory |
| [6_sequence_diagram/](6_sequence_diagram/) | One sequence diagram per key use case (`ucNN_*.puml`); start with [approving a reply](6_sequence_diagram/uc20_approve_reply.png) and [booking a meeting](6_sequence_diagram/uc21_book_meeting.png) |

## Rendering
Every `.puml` has its rendered `.png` next to it. After editing a diagram:
```bash
software_engineering/render.sh                                            # all
software_engineering/render.sh 6_sequence_diagram/uc20_approve_reply.puml  # one
```
It needs Java and Graphviz; the PlantUML jar is pinned, checked and kept in `.tools/` (gitignored).
