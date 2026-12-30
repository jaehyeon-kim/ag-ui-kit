"""Tests of the scripts that keep a page of the agent apart, run in Node with a small stand-in page.

They need `node` and are skipped without it. How a browser puts the elements on the screen is
not tested here.
"""

import ast
import json
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from ag_ui_kit.web.elements import ON_ESCAPE, ON_SHORT_ENTER, focus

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


# An app in the chat, whose dialog, focus and clicks a test sets
FULL = """
const got = [];
const names = new Set();
const dialog = {
  open: true, offsetHeight: 300, parentElement: { style: {} }, log: [],
  classList: {
    contains: (name) => names.has(name),
    toggle: (name, on) => (on ? names.add(name) : names.delete(name)),
  },
  setAttribute(name) { if (name === "open") this.open = true; },
  close() { this.open = false; },
  showModal() { this.open = true; this.log.push("modal"); },
};
const box = { closest: () => dialog, dispatchEvent() {} };
const contentWindow = { postMessage: (message) => got.push(message) };
const inner = { contentWindow, style: {}, clientWidth: 600, clientHeight: 700 };
const show = (page = {}) => {
  const all = { fullScreen: true, isApp: true, hasResult: true, tallest: 800, ...page };
  const app = {
    place: box, frame: inner, isReady: true, waiting: new Map(),
    page: { connectsTo: [], loadsFrom: [], arguments: {}, result: {}, ...all },
  };
  agk.pages.clear();
  agk.pages.set(contentWindow, app);
  return app;
};
const use = (active, element) => {
  Object.defineProperty(globalThis, "navigator", {
    value: { userActivation: { isActive: active }, language: "en" }, configurable: true,
  });
  document.activeElement = element;
};
const ask = (app, mode) => {
  agk.hearPage(app, { id: 1, method: "ui/request-display-mode", params: { mode } });
  return got.at(-1).result.mode;
};
globalThis.getComputedStyle = () => ({ getPropertyValue: () => "" });
"""


def _full(steps: str) -> Any:
    return _ask(FULL + steps)


@pytest.mark.parametrize(
    ("active", "element", "page", "mode", "shown"),
    [
        ("true", "inner", "{}", "fullscreen", "fullscreen"),
        ("false", "inner", "{}", "fullscreen", "inline"),
        ("true", "document.body", "{}", "fullscreen", "inline"),
        ("true", "inner", "{}", "pip", "inline"),
        ("true", "inner", "{ fullScreen: false }", "fullscreen", "inline"),
        ("true", "inner", '{ modes: ["inline"] }', "fullscreen", "inline"),
    ],
)
def test_a_page_fills_the_window_only_after_a_click_in_it(
    active: str, element: str, page: str, mode: str, shown: str
) -> None:
    """A click in the chat, the setting and the modes of the page each stop it."""
    steps = f"use({active}, {element}); return ask(show({page}), {mode!r});"
    assert _full(steps) == shown


def test_a_page_leaves_the_full_screen() -> None:
    """By a request, by the Escape key in the page and in the chat, and when it is closed."""
    found = _full(
        """use(true, inner);
        const seen = [];
        const app = show();
        const leaves = [
          () => ask(app, "inline"),
          () => agk.hearPage(app, { method: "ui/notifications/ag-ui-kit-escape" }),
          () => agk.fillWindow(app, false),
        ];
        for (const leave of leaves) {
          ask(app, "fullscreen");
          const isFull = names.has("agk-app-full");
          leave();
          seen.push([isFull, names.has("agk-app-full"), dialog.open]);
        }
        return [seen, dialog.log.length, dialog.parentElement.style.minHeight];"""
    )
    assert found == [[[True, False, True]] * 3, 3, ""]


def test_an_app_learns_its_mode_and_what_the_chat_offers() -> None:
    found = _full(
        """use(true, inner);
        const app = show({ stateLimit: 100, state: { tab: 2 }, hasContext: true });
        const params = { appCapabilities: { availableDisplayModes: ["fullscreen"] } };
        agk.hearPage(app, { id: 1, method: "ui/initialize", params });
        const { hostContext, hostCapabilities } = got.at(-1).result;
        const offers = names.has("agk-app-fills");
        ask(app, "fullscreen");
        const change = got.find((m) => m.method?.endsWith("host-context-changed"));
        return [hostContext, Object.keys(hostCapabilities), offers, change.params];"""
    )
    context, offered, has_button, change = found
    assert context["availableDisplayModes"] == ["inline", "fullscreen"]
    assert context["displayMode"] == "inline"
    assert context["viewState"] == {"tab": 2}
    assert {"downloadFile", "updateModelContext", "viewState"} <= set(offered)
    assert has_button
    assert change["displayMode"] == "fullscreen"
    assert change["containerDimensions"] == {"width": 600, "height": 700}
    assert "viewState" not in change


def test_what_is_off_is_not_offered() -> None:
    found = _full(
        """const app = show({ stateLimit: 0 });
        use(false, null);
        agk.hearPage(app, { id: 1, method: "ui/initialize" });
        const offered = got.at(-1).result;
        for (const method of ["ui/update-model-context", "ui/set-view-state"]) {
          agk.hearPage(app, { id: 2, method, params: {} });
        }
        return [offered, got.slice(-2).map(({ error }) => error.code)];"""
    )
    assert not {"updateModelContext", "viewState"} & set(found[0]["hostCapabilities"])
    assert "viewState" not in found[0]["hostContext"]
    assert found[1] == [-32601, -32601]


def test_a_state_is_measured_as_the_draft_says() -> None:
    """65,536 bytes as UTF-8 pass, and one more does not."""
    found = _full(
        """const app = show({ stateLimit: 65536 });
        const sent = [];
        box.dispatchEvent = ({ detail }) => sent.push(detail.method);
        const empty = JSON.stringify({ a: "" }).length;
        for (const more of [0, 1]) {
          const state = { a: "x".repeat(65536 - empty - 2 + more) + "\u00e9" };
          agk.hearPage(app, { id: 1, method: "ui/set-view-state", params: { state } });
        }
        return [sent.length, got.at(-1).error.code];"""
    )
    assert found == [1, -32602]


@pytest.mark.parametrize("answers", [True, False])
def test_a_page_is_told_before_it_goes(answers: bool) -> None:
    """The chat waits for its answer, and not for long when there is none."""
    script = (FOLDER / "chat.js").read_text(encoding="utf-8")
    test = f"""await (async () => {{
        window.addEventListener = (name, hear) => {{ window[`on_${{name}}`] = hear; }};
        window.agk.hearsPages = false;
        agk.hearPages();
        {FULL}
        const app = show();
        const start = Date.now();
        const isGone = agk.closePage(box, 0.2);
        const {{ id, method }} = got.at(-1);
        const data = {{ jsonrpc: "2.0", id, result: {{}} }};
        if ({json.dumps(answers)}) {{
          window.on_message({{ source: contentWindow, origin: "null", data }});
        }}
        await isGone;
        return [method, Date.now() - start < 150];
    }})()"""
    assert _run(QUESTION, script, test) == ["ui/resource-teardown", answers]


@pytest.mark.parametrize(
    ("reason", "method"), [("stopped", "tool-cancelled"), ("", "tool-result")]
)
@pytest.mark.parametrize("is_early", [True, False])
def test_an_app_without_a_result_learns_how_the_call_ended(
    reason: str, method: str, is_early: bool
) -> None:
    """Also when the run ends before the page listens, and only once."""
    end = f"agk.endCall(box, {reason!r});"
    found = _full(
        f"""const app = show({{ hasResult: false }});
        app.isReady = false;
        {end if is_early else ""}
        agk.hearPage(app, {{ method: "ui/notifications/initialized" }});
        {"" if is_early else end}
        return got.map(({{ method }}) => method.split("/").at(-1));"""
    )
    assert found == ["tool-input", method]


def test_the_frame_passes_the_escape_key_on() -> None:
    """A page that uses the key itself keeps it."""
    page = (FOLDER / "frame.html").read_text(encoding="utf-8")
    script = page.partition("<script>")[2].partition("</script>")[0]
    found = _run(
        FRAME,
        script,
        """await (async () => {
          const own = view.srcdoc.match(/^<script>(.*?)<.script>/s)[1];
          const sent = [];
          for (const defaultPrevented of [false, true]) {
            parent.postMessage = ({ method }) => sent.push(method);
            (0, eval)(own);
            hear({ key: "Escape", defaultPrevented });
            hear({ key: "a", defaultPrevented });
            await new Promise((resolve) => setTimeout(resolve, 5));
          }
          return sent;
        })()""",
    )
    assert found == ["ui/notifications/ag-ui-kit-escape"]


@pytest.mark.parametrize(
    ("event", "is_sent"),
    [
        ("{}", True),
        ("{ isComposing: true }", False),
        ("{ keyCode: 229 }", False),
    ],
)
def test_enter_in_a_short_box(event: str, is_sent: bool) -> None:
    """The Enter that ends a word of an input method sends nothing."""
    test = f"""(() => {{
      let sent = 0;
      globalThis.emit = () => sent++;
      ({ON_SHORT_ENTER})({{ preventDefault() {{}}, ...{event} }});
      return sent === 1;
    }})()"""
    assert _run("SCRIPT", "", test) == is_sent


@pytest.mark.parametrize(
    ("event", "closes"),
    [
        ("{}", True),
        ("{ isComposing: true }", False),
        ('{ inside: \'[role="combobox"][aria-expanded="true"]\' }', False),
        ("{ inside: '.agk-app-full' }", False),
    ],
)
def test_escape_closes_only_the_innermost(event: str, closes: bool) -> None:
    """An open list and a page in full screen use the key themselves."""
    test = f"""(() => {{
      let sent = 0;
      globalThis.emit = () => sent++;
      const {{ inside, ...event }} = {event};
      const closest = (names) => (inside && names.split(", ").includes(inside) ? {{}} : null);
      ({ON_ESCAPE})({{ ...event, target: {{ closest }} }});
      return sent === 1;
    }})()"""
    assert _run("SCRIPT", "", test) == closes


@pytest.mark.parametrize(
    ("heard", "ago", "is_marked"),
    [("mine", 100, False), ("mine", 5000, True), ("other", 100, True)],
)
def test_a_tab_heard_that_another_one_was_in_front(
    heard: str, ago: int, is_marked: bool
) -> None:
    """The message of that tab can come before the answer reaches this one."""
    script = (FOLDER / "chat.js").read_text(encoding="utf-8")
    test = f"""await (async () => {{
      let hear;
      globalThis.BroadcastChannel = class {{
        addEventListener(_, listener) {{ hear = listener; }}
        postMessage() {{}}
      }};
      document.hidden = true;
      let isMarked = false;
      agk.markTab = () => {{ isMarked = true; }};
      agk.hearTabs();
      const now = Date.now;
      Date.now = () => now() - {ago};
      hear({{ data: {heard!r} }});
      Date.now = now;
      await agk.notice(place, {{ title: "", text: "", conversation: "mine" }});
      return isMarked;
    }})()"""
    assert _run(QUESTION, script, test) == is_marked


def test_every_escape_leaves_an_input_method_and_an_open_list_alone() -> None:
    """Escape gives up a word of an input method, and must not close what is around it."""
    heard = []
    for path in Path(str(FOLDER)).rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and str(node.args[0].value).startswith("keydown.escape")
            ):
                heard.append(path.name)
                handlers = [k.value for k in node.keywords if k.arg == "js_handler"]
                assert handlers, f"{path.name}:{node.lineno}"
                assert ast.unparse(handlers[0]).endswith("ON_ESCAPE")
    assert len(heard) >= 8


FOCUS = """
let now = 0;
const heard = new Set();
const box = { focus() { document.activeElement = box; }, querySelector: () => null };
globalThis.performance = { now: () => now };
globalThis.requestAnimationFrame = (next) => next();
globalThis.getHtmlElement = () => box;
globalThis.document = {
  activeElement: ACTIVE,
  addEventListener: (_, hear) => heard.add(hear),
  removeEventListener: (_, hear) => heard.delete(hear),
};
SCRIPT
const press = (time, key = "Enter", repeat = false) => {
  let isStopped = false;
  now = time;
  const stop = () => (isStopped = true);
  [...heard].forEach((hear) => hear({ key, repeat, preventDefault: stop, stopImmediatePropagation: stop }));
  return !isStopped;
};
"""


@pytest.mark.parametrize(
    ("active", "keys", "passes"),
    [
        ("null", "[press(20), press(300), press(700), press(710)]", [0, 0, 1, 1]),
        # A key that is held down
        ("null", "[press(20), press(600, 'Enter', true), press(700)]", [0, 0, 1]),
        # Who types a word there means the Enter behind it
        ("null", "[press(20, 'a'), press(40)]", [1, 1]),
        # The box had the focus already
        ("box", "[press(20)]", [1]),
    ],
)
def test_a_second_enter_does_not_reach_the_next_element(
    active: str, keys: str, passes: list[int]
) -> None:
    scripts: list[str] = []
    client = SimpleNamespace(run_javascript=scripts.append)
    focus(SimpleNamespace(id=1, client=client))  # type: ignore[arg-type]
    got = _run(FOCUS.replace("ACTIVE", active), scripts[0], keys)
    assert got == [bool(one) for one in passes]
