# Demo

![Demo](walkthrough.gif)

What is real: the model (local), the memory, the graph, the database and the web app. Every decision and reply is what the model
answered while recording. What is not: the emails are invented, and Gmail and Google Calendar are stand-ins
(`tests/fakes.py`), so nothing is sent and no real mailbox is shown. The waits for the model are cut out.

## Try it or record it again

```bash
createdb demo                                                    # any empty Postgres database with pgvector
DATABASE_URL=postgresql://... python demo/record/serve.py        # http://localhost:8010, a new empty memory each start
curl -X POST localhost:8010/api/demo/meeting                     # one of the emails in record/emails.yml arrives

python demo/record/walkthrough.py                                # needs Playwright and Chrome
python demo/record/render.py                                     # needs ffmpeg; writes walkthrough.mp4 and .gif
```
