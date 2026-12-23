"""Record the demo: a scripted browser on the demo server (serve.py), waits marked to be cut.

    python demo/record/walkthrough.py            # writes out/walkthrough.webm and out/timeline.json
    python demo/record/render.py                 # writes ../walkthrough.mp4 and ../walkthrough.gif

Needs `pip install playwright` and Google Chrome. Every decision and reply shown is what the
model answered during the recording; if one differs from the story, the script stops.
"""

import json
import re
import shutil
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

OUT = Path(__file__).parent / "out"
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8010"
SIZE = {"width": 1280, "height": 800}
CAPTION = """(text) => {
  let bar = document.getElementById("demo-caption") ?? document.body.appendChild(document.createElement("div"));
  bar.id = "demo-caption"; bar.textContent = text;
  bar.style.cssText = "position:fixed;left:50%;bottom:20px;transform:translateX(-50%);z-index:9999;max-width:88vw;"
    + "padding:12px 24px;border-radius:12px;background:rgba(17,20,34,.94);color:#fff;font:600 20px/1.4 system-ui,sans-serif;"
    + "box-shadow:0 6px 24px rgba(0,0,0,.3);pointer-events:none;text-align:center";
}"""


def call(method: str, path: str):
    request = urllib.request.Request(f"{BASE}/api{path}", method=method)
    return json.load(urllib.request.urlopen(request, timeout=120))


class Demo:
    def __init__(self, page):
        self.page, self.started, self.segments = page, time.monotonic(), []

    def now(self) -> float:
        return round(time.monotonic() - self.started, 2)

    def say(self, text: str, seconds: float = 2.5) -> None:
        self.page.evaluate(CAPTION, text)
        self.page.wait_for_timeout(int(seconds * 1000))

    @contextmanager
    def waiting(self):
        """The model is working: this part is cut from the video."""
        start = self.now()
        yield
        self.segments.append({"kind": "wait", "start": start, "end": self.now()})

    def receive(self, name: str, decision: str) -> dict:
        """An email arrives; returns how it was handled."""
        with self.waiting():
            call("POST", f"/demo/{name}")
            item = call("GET", "/feedback?limit=1")[0]
            if item["classification"] != decision:
                sys.exit(f"{name}: expected {decision}, the model said {item['classification']} ({item['reasoning']})")
            self.page.reload()
            row = self.page.get_by_role("button", name=re.compile(re.escape(item["email"]["subject"]))).first
            row.click()
            expect(self.page.get_by_role("heading", name=item["email"]["subject"])).to_be_visible()
        return item

    def show(self, locator, seconds: float = 2.5) -> None:
        locator.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
        self.page.wait_for_timeout(int(seconds * 1000))


def story(d: Demo) -> None:
    page = d.page
    page.goto(f"{BASE}/inbox")
    page.get_by_text("No emails handled yet").wait_for()
    d.say("An email assistant that remembers, and learns from you", 3)

    d.receive("newsletter", "ignore")
    d.say("A newsletter arrives: ignored, with the reason", 3.5)

    item = d.receive("meeting", "respond")
    if not item["meeting"]:
        sys.exit("the reply proposed no meeting")
    d.say("Tom asks for a meeting", 3)
    d.show(page.get_by_text("Checked a meeting time"), 0.8)
    d.say("The agent checks the calendar before it answers", 3.5)
    send = page.get_by_role("button", name="Send", exact=True)
    d.show(send, 0.8)
    d.say("The reply waits for you, here or in Telegram", 4)
    send.hover()
    page.wait_for_timeout(500)
    send.click()
    expect(page.get_by_text("reply sent").last).to_be_visible(timeout=20000)
    d.say("One click sends it and books the meeting", 4)

    item = d.receive("invoice", "respond")
    if not item["notification"]["escalation"]:
        sys.exit("the invoice was not left to the owner")
    d.say("An invoice needs an approval", 2.5)
    d.show(page.get_by_text("Left the decision to you"), 0.8)
    d.say("The agent leaves that to you, with a short holding reply", 4)

    d.receive("build_1", "notify")
    d.say("A nightly build report: you were notified", 3)
    ignore = page.get_by_role("button", name="ignore", exact=True)
    d.show(ignore, 0.8)
    d.say("You don't need these. Correct it once", 2)
    ignore.click()
    expect(page.get_by_text("Learned from this email:")).to_be_visible(timeout=30000)
    d.say("The correction becomes an example in its memory", 3.5)

    d.receive("build_2", "ignore")
    d.say("The next build report is ignored on its own", 4.5)

    page.get_by_role("link", name="Memory").click()
    page.get_by_role("tab", name="Labelled examples").click()
    page.wait_for_timeout(800)
    d.say("Everything it learned is visible, and can be deleted", 4)


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        context = browser.new_context(viewport=SIZE, record_video_dir=OUT, record_video_size=SIZE, color_scheme="light")
        page = context.new_page()
        demo = Demo(page)
        story(demo)
        duration = demo.now()
        context.close()
        Path(page.video.path()).rename(OUT / "walkthrough.webm")
        browser.close()
    (OUT / "timeline.json").write_text(json.dumps({"duration": duration, "segments": demo.segments}, indent=1))
    print(f"Recorded {duration:.0f} s")


if __name__ == "__main__":
    main()
