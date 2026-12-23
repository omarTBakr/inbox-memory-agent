# Memory

## What it does

| Memory | Holds | Written when | Used by |
|---|---|---|---|
| **Semantic** | facts about people, projects, preferences | the reply agent saves one | reply agent |
| **Episodic** | emails with the label they should get | you confirm or correct a decision | triage, as examples |
| **Procedural** | triage rules and reply instructions | you explain in words what was wrong | triage and reply agent |

## How it works
All three live in the LangGraph store on PostgreSQL, separated per user. Facts and emails are embedded and searched by meaning
with pgvector. Only the email is embedded, not its label, so similarity is about content.

Written feedback takes two model calls (`memory/procedural.py`): one picks which rules the feedback is about, one rewrites
them. Each rewrite is a new version, with the feedback that caused it; **Reset to profile** goes back to your own text.

## Use it
The **Memory** page: browse, search and forget. From the terminal:

```bash
make memory-list KIND=episodic
make feedback EMAIL=newsletter LABEL=ignore
make teach EMAIL=meeting-request FEEDBACK="Always propose two time options"
make procedures
```

## Tests
`tests/test_procedural.py`, `tests/test_api.py`.
