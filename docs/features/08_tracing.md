# Tracing

## What it does
**Langfuse** records every model call with its prompt, answer, tokens, cost and time. One email is one trace, and your feedback is
attached to it as a score. The Inbox page links each email to its trace; the **Tracing** page shows the headline numbers.

**MLflow** records one run per stage execution, to compare the stages.

## Settings
`LANGFUSE_ENABLED`, `LANGFUSE_HOST` and the two keys; `MLFLOW_ENABLED`. Both can be off: the assistant works the same.

## More
[LANGFUSE.md](../LANGFUSE.md): the trace structure, the scores, which numbers to watch and what to do when one is bad.

Traces contain the text of your emails. Langfuse runs on your own machine by default; think before pointing it elsewhere.
