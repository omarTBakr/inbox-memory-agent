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

## Setup video

[Watch it](https://omartbakr.github.io/demos/inbox-memory-agent-setup.mp4) (2 minutes): a Google Cloud project, the Gmail and Calendar APIs, the client file, then a Telegram bot.

| Google | Telegram |
| --- | --- |
| ![Google setup](setup-google.gif) | ![Telegram setup](setup-telegram.gif) |

It is made from still pictures. Addresses, keys, names and chats were painted over and blurred in `record/setup/*.png` before anything
was saved here; the originals are not kept. The project and the bot in the video were made for it and deleted.

```bash
python demo/record/setup_video.py    # needs ffmpeg and Pillow; reads record/setup_scenes.yml, writes setup.mp4 and the two GIFs
```
