# Tests and development

## Tests
```bash
make up db-init     # the API tests need Postgres
make test
```
The tests use no model and no Google account: Gmail and Calendar are stand-ins (`tests/fakes.py`) and the model's answers are fixed.
They cover the three approval modes, a double tap, threading, mailing lists, a crash and retry, busy times and time zones.

## With uv
```bash
uv sync --extra dev
uv run pytest -q
uv run uvicorn email_assistant.api.main:app --port 8000
```

On an NTFS or exFAT drive, links inside a virtual environment don't work from Linux. Copy instead:
`export UV_PROJECT_ENVIRONMENT=.venv-uv UV_LINK_MODE=copy`. For the same reason run the UI tools through node, for example
`node node_modules/vite/bin/vite.js build`.

## Useful commands
`make help` lists all. The most used:

| Command | Does |
|---|---|
| `make stage-local N=4` | run one stage on the sample emails |
| `make graph` | draw the graphs into `docs/graphs/` |
| `make docs` | rebuild `SETUP_GUIDE.md` from `config/guides.yml` |
| `make worker` | run the watcher without the web app |
| `software_engineering/render.sh` | redraw the UML |

## Demo
[demo/README.md](../../demo/README.md) starts the app with an invented mailbox. It is also the quickest way to try the UI.
