"""Tests of the scripts that keep a page of the agent apart, run in Node with a small stand-in page.

They need `node` and are skipped without it. How a browser puts the elements on the screen is
not tested here.
"""

import json
import shutil
import subprocess
from importlib.resources import files
from typing import Any

import pytest

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="needs Node.js")

FOLDER = files("ag_ui_kit.web")

# A question with one button, whose place and whose clock a test sets
QUESTION = """
let now = 0;
const frames = [];
const listeners = {};
globalThis.window = { addEventListener() {} };
globalThis.performance = { now: () => now };
globalThis.requestAnimationFrame = (next) => frames.push(next);
globalThis.MutationObserver = class { observe() {} };
globalThis.document = { body: {}, addEventListener: (name, hear) => (listeners[name] = hear) };
globalThis.CustomEvent = class { constructor(name, { detail }) { this.detail = detail; } };
SCRIPT
const agk = window.agk;
const place = { dispatchEvent() {} };
const words = { scrollHeight: 100, clientHeight: 160 };
const classes = new Set();
const app = {
  querySelector: (name) => (name === ".agk-app-place" ? place : words),
  classList: { toggle: (name, on) => (on ? classes.add(name) : classes.delete(name)) },
};
const makeButton = () => ({
  isConnected: true,
  ariaDisabled: null,
  y: 100,
  closest(name) { return name === ".agk-app" ? app : this; },
  getBoundingClientRect() { return { x: 0, y: this.y }; },
});
const button = makeButton();
const frame = { style: { height: "" } };
const entry = { place, frame, page: { tallest: 800 }, waiting: new Map() };
agk.pages.set("window", entry);
agk.hearPages();
const wait = (time) => {
  for (const end = now + time; now < end; ) {
    now += 10;
    frames.splice(0).forEach((next) => next());
  }
};
const press = ({ detail = 1, name = "click", target = button } = {}) => {
  let isStopped = false;
  listeners[name]({
    target,
    detail,
    preventDefault() { isStopped = true; },
    stopImmediatePropagation() {},
  });
  return !isStopped;
};
const resize = (height) =>
  agk.hearPage(entry, { method: "ui/notifications/size-changed", params: { height } });
"""

# The document between the chat and a page, and what it passes on
FRAME = """
let hear;
const passed = [];
const view = { setAttribute() {}, addEventListener() {}, remove() {}, contentWindow: {} };
globalThis.location = { origin: "http://chat" };
globalThis.self = { origin: "null" };
globalThis.window = globalThis;
globalThis.parent = { postMessage: (message) => passed.push(message) };
globalThis.document = { createElement: () => view, body: { append() {} } };
globalThis.addEventListener = (_, listener) => (hear = listener);
SCRIPT
const open = { method: "ui/notifications/sandbox-resource-ready", params: { html: "" } };
hear({ data: open, source: parent, origin: "http://chat" });
passed.length = 0;
const say = (params) => {
  hear({ data: { jsonrpc: "2.0", id: 1, method: "ui/message", params }, source: view.contentWindow });
  return passed.splice(0).length === 1;
};
const nested = (depth) => (depth ? [nested(depth - 1)] : "x");
"""


def _run(stage: str, script: str, test: str) -> Any:
    """Run a script and return what `print` got at the end."""
    code = stage.replace("SCRIPT", script) + f"\nconsole.log(JSON.stringify({test}));"
    assert NODE is not None
    done = subprocess.run(
        [NODE, "--input-type=module", "-"],
        input=code,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _ask(steps: str) -> Any:
    script = (FOLDER / "chat.js").read_text(encoding="utf-8")
    return _run(QUESTION, script, f"(() => {{ {steps} }})()")


def _send(value: str) -> Any:
    page = (FOLDER / "frame.html").read_text(encoding="utf-8")
    script = page.partition("<script>")[2].partition("</script>")[0]
    return _run(FRAME, script, value)


def test_the_button_waits_for_a_second() -> None:
    """The user can read the question first, and the button shows that it waits."""
    found = _ask(
        """agk.askUser(button);
        const seen = [button.ariaDisabled];
        wait(900);
        seen.push(button.ariaDisabled);
        wait(200);
        return [...seen, button.ariaDisabled, press()];"""
    )
    assert found == ["true", "true", "false", True]


@pytest.mark.parametrize("pause", [120, 250, 400, 900])
def test_quick_clicks_never_agree(pause: int) -> None:
    """Each early press starts the second again."""
    found = _ask(
        f"""agk.askUser(button);
        const seen = [];
        for (let n = 0; n < 40; n += 1) {{ wait({pause}); seen.push(press()); }}
        wait(1100);
        return [seen.some(Boolean), press()];"""
    )
    assert found == [False, True]


def test_a_question_that_moves_waits_again() -> None:
    """A page could otherwise put the button below the pointer."""
    found = _ask(
        """agk.askUser(button);
        wait(1500);
        button.y = 300;
        wait(20);
        const seen = [button.ariaDisabled, press()];
        wait(1100);
        return [...seen, press()];"""
    )
    assert found == ["true", False, True]


def test_a_key_waits_only_for_the_question() -> None:
    """It goes to the button that has the focus, so a movement does not matter."""
    found = _ask(
        """agk.askUser(button);
        const seen = [press({ detail: 0 })];
        wait(1100);
        button.y = 300;
        wait(20);
        return [...seen, press({ detail: 0 })];"""
    )
    assert found == [False, True]


def test_the_middle_button_of_a_mouse_waits_too() -> None:
    """It opens a link in a new tab."""
    assert _ask('return press({ name: "auxclick" });') is False


def test_a_question_that_nobody_announced_waits_too() -> None:
    """The first press then starts the second."""
    found = _ask("const first = press(); wait(1100); return [first, press()];")
    assert found == [False, True]


def test_the_frame_keeps_its_height_below_a_question() -> None:
    """The height that the page asked for comes after the answer."""
    found = _ask(
        """resize(300);
        const seen = [frame.style.height];
        agk.askUser(button);
        resize(50);
        wait(100);
        seen.push(frame.style.height);
        button.isConnected = false;
        wait(20);
        return [...seen, frame.style.height];"""
    )
    assert found == ["300px", "300px", "50px"]


def test_the_next_question_holds_the_height_too() -> None:
    """The first one ends after the second one has come."""
    found = _ask(
        """agk.askUser(button);
        const next = makeButton();
        button.isConnected = false;
        agk.askUser(next);
        resize(50);
        wait(100);
        const seen = [frame.style.height, press({ target: next })];
        next.isConnected = false;
        wait(20);
        return [...seen, frame.style.height];"""
    )
    assert found == ["", False, "50px"]


def test_a_long_question_says_that_there_is_more() -> None:
    """A text that is higher than its box would otherwise look complete."""
    found = _ask(
        """agk.askUser(button);
        const seen = [classes.has("agk-app-long")];
        words.scrollHeight = 500;
        wait(20);
        return [...seen, classes.has("agk-app-long")];"""
    )
    assert found == [False, True]


@pytest.mark.parametrize(
    ("value", "is_passed"),
    [
        ('{ text: "a\\ud83d\\ude00b" }', True),
        ("{ list: nested(40) }", True),
        ("{ list: nested(60) }", False),
        ("{ list: nested(2000) }", False),
        ('{ text: "a\\ud800b" }', False),
        ('{ text: ["\\udc00"] }', False),
        ('{ "\\ud800": 1 }', False),
        ('{ text: "\\\\ud800" }', True),
    ],
)
def test_the_frame_passes_on_only_what_the_server_can_read(
    value: str, is_passed: bool
) -> None:
    """The server otherwise fails, and one place for a request of the page stays taken."""
    assert _send(f"say({value})") is is_passed


# A microphone that hears one piece, and a server with an answer of its own
VOICE = """
globalThis.window = globalThis;
window.isSecureContext = true;
window.addEventListener = window.removeEventListener = () => {};
globalThis.document = { addEventListener() {}, removeEventListener() {} };
globalThis.CustomEvent = class { constructor(name, { detail }) { this.detail = detail; } };
const mediaDevices = { getUserMedia: async () => ({ getTracks: () => [] }) };
Object.defineProperty(globalThis, "navigator", { value: { mediaDevices } });
globalThis.MediaRecorder = class {
  static isTypeSupported() { return true; }
  mimeType = "audio/webm";
  start() {}
  stop() { this.ondataavailable({ data: "x" }); this.onstop(); }
};
SCRIPT
const record = async (status) => {
  globalThis.fetch = async () => ({ status });
  const states = [];
  const button = { getClientRects: () => [1] };
  const line = { dispatchEvent: (event) => states.push(event.detail) };
  await window.agk.record(button, line, "/x", 120);
  await window.agk.record(button, line, "/x", 120);
  await new Promise((done) => setTimeout(done, 10));
  return states.at(-1);
};
"""


@pytest.mark.parametrize(
    ("status", "state"),
    [
        (202, "sending"),
        (409, "sending"),
        (401, "lost"),
        (404, "lost"),
        (413, "lost"),
        (502, "lost"),
    ],
)
def test_a_recording_that_did_not_arrive_is_lost(status: int, state: str) -> None:
    """A server in front of the chat may refuse it, and the chat would wait for ever."""
    script = (FOLDER / "chat.js").read_text(encoding="utf-8")
    assert _run(VOICE, script, f"await record({status})") == state


def test_a_late_answer_does_not_reach_the_next_page() -> None:
    """A page that is loaded again asks before the call of the first one has ended."""
    found = _ask(
        """const got = [];
        const keys = [];
        place.dispatchEvent = ({ detail }) => keys.push(detail.key);
        const open = () => {
          agk.pages.clear();
          const contentWindow = { postMessage: ({ result }) => got.push(result) };
          const page = { frame: { contentWindow }, place, page: {}, waiting: new Map() };
          agk.pages.set(contentWindow, { ...page, last: 0 });
          return agk.pages.get(contentWindow);
        };
        for (const id of [1, 2]) agk.hearPage(open(), { id, method: "tools/call" });
        agk.answerPage(place, keys[0], "old", null);
        agk.answerPage(place, keys[1], "new", null);
        return got;"""
    )
    assert found == ["new"]
