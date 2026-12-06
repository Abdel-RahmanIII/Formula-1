"""Look at the real chat view in a real browser: types questions into the running app and saves screenshots.

    python eval/screenshot_ui.py                              # default questions, 1440x900 and 1280x720
    python eval/screenshot_ui.py --sizes 1920x1080 1024x768 --out /tmp/shots
    python eval/screenshot_ui.py --question "Who won the 2019 German Grand Prix?"

Needs the app running (streamlit run app/streamlit_app.py), Google Chrome, and `pip install websocket-client`.
Chrome runs headless on its own profile; nothing of yours is touched. Per question and size it saves
  <n>_<size>_chat.png    the page as the user sees it after both models answered
  <n>_<size>_trace.png   the retrieval trace scrolled to the subgraph (if the answer has one)
and prints what it found on the page (model labels, any clipped text), so a quick run is also a check.
Needs the real models (the questions are actually asked), so it uses a little of the Groq free tier.
"""
import argparse
import base64
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEFAULT_QUESTIONS = [
    "Compare Sebastian Vettel and Mark Webber at Red Bull",          # head-to-head: subgraph
    "How many podiums did Charles Leclerc get in 2022?",             # value only: "not a graph result"
    "Which driver gained the most places from the grid at Monza in 2021?",   # grid gains: subgraph
]


class Browser:
    def __init__(self, port: int):
        self.profile = tempfile.mkdtemp(prefix="f1-shot-")
        self.proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port}", "--hide-scrollbars",
                                      f"--user-data-dir={self.profile}", "--no-first-run", "--disable-gpu", "about:blank"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1))
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:   # noqa: BLE001
                time.sleep(0.2)
        else:
            raise RuntimeError("Chrome did not start")
        self.ws = websocket.create_connection(page["webSocketDebuggerUrl"], max_size=None)
        self.n = 0

    def send(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get("id") == self.n:
                if "error" in message:
                    raise RuntimeError(message["error"])
                return message.get("result", {})

    def js(self, expression: str):
        result = self.send("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        return result.get("result", {}).get("value")

    def wait(self, expression: str, seconds: float = 60, step: float = 0.5) -> bool:
        end = time.time() + seconds
        while time.time() < end:
            if self.js(expression):
                return True
            time.sleep(step)
        return False

    def shot(self, path: Path) -> None:
        data = self.send("Page.captureScreenshot", format="png")["data"]
        path.write_bytes(base64.b64decode(data))

    def close(self) -> None:
        try:
            self.ws.close()
        finally:
            self.proc.terminate()
            shutil.rmtree(self.profile, ignore_errors=True)


def ask(browser: Browser, question: str) -> bool:
    """Type the question, then wait until its bubble is on the page and the app has stopped running for a while."""
    marker = question[:40].replace("'", "\\'")
    before = browser.js(f"document.body.innerText.split('{marker}').length - 1") or 0
    browser.js("document.querySelector('textarea[data-testid=\"stChatInputTextArea\"]').focus()")
    browser.send("Input.insertText", text=question)
    for kind in ("keyDown", "keyUp"):
        browser.send("Input.dispatchKeyEvent", type=kind, key="Enter", code="Enter", windowsVirtualKeyCode=13, text="\r")
    if not browser.wait(f"document.body.innerText.split('{marker}').length - 1 > {before}", 30):
        return False
    quiet_since = None                 # the app is done when no "running" widget has shown for 3 seconds in a row
    end = time.time() + 120
    while time.time() < end:
        running = browser.js("!!document.querySelector('[data-testid=\"stStatusWidget\"]')")
        quiet_since = None if running else (quiet_since or time.time())
        if quiet_since and time.time() - quiet_since >= 3:
            return True
        time.sleep(0.5)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8599")
    parser.add_argument("--sizes", nargs="+", default=["1440x900", "1280x720"])
    parser.add_argument("--question", action="append", help="repeat for several (default: 3 sample questions)")
    parser.add_argument("--out", type=Path, default=Path("eval/results/screenshots"))
    parser.add_argument("--port", type=int, default=9333)
    args = parser.parse_args()
    questions = args.question or DEFAULT_QUESTIONS
    args.out.mkdir(parents=True, exist_ok=True)

    browser = Browser(args.port)
    try:
        for size in args.sizes:
            width, height = map(int, size.split("x"))
            browser.send("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
            browser.send("Page.navigate", url=args.url)
            if not browser.wait("!!document.querySelector('textarea[data-testid=\"stChatInputTextArea\"]')", 60):
                print(f"{size}: the chat box never appeared (is the app running at {args.url}?)")
                continue
            time.sleep(1.5)
            browser.shot(args.out / f"0_{size}_start.png")
            for i, question in enumerate(questions, 1):
                done = ask(browser, question)
                time.sleep(2.0)                              # let the trace and the thread finish drawing
                browser.shot(args.out / f"{i}_{size}_chat.png")
                found = browser.js("""(() => {
                    const t = document.body.innerText;
                    const clipped = [...document.querySelectorAll('.pw-cardhead span')].filter(e => e.scrollWidth > e.clientWidth + 1)
                                    .map(e => e.innerText);
                    const sub = t.match(/subgraph · \\d+ nodes · \\d+ edges/i);   // shown in capitals by CSS
                    const el = [...document.querySelectorAll('*')].find(e => e.children.length === 0 && /subgraph/i.test(e.textContent));
                    if (el) el.scrollIntoView({block: 'start'});
                    return {models: (t.match(/(openai|qwen)\\/[\\w.-]+ \\((groq|ollama)\\)|qwen2\\.5:3b \\(ollama\\)/g) || []),
                            subgraph: sub ? sub[0] : (t.includes('not a graph result') ? 'value only' : 'none'),
                            clipped, horizontalScroll: document.documentElement.scrollWidth > window.innerWidth + 1,
                            pageScrolls: document.documentElement.scrollHeight > window.innerHeight + 1};})()""")
                time.sleep(1.5)                              # the drawing loads in an iframe
                browser.shot(args.out / f"{i}_{size}_trace.png")
                print(f"{size} | {'answered' if done else 'TIMED OUT'} | {question[:55]:<55} | models {found['models']} | "
                      f"subgraph: {found['subgraph']} | clipped header text: {found['clipped'] or 'none'} | "
                      f"page scrolls: {found['pageScrolls']} | sideways scroll: {found['horizontalScroll']}")
                time.sleep(6)                                # Groq free tier pacing
        print(f"\nScreenshots in {args.out}/")
    finally:
        browser.close()


if __name__ == "__main__":
    main()
