# Agent Pages

An agent page is a whole HTML page that the chat shows in a frame of its own. It is either an [MCP app](https://github.com/modelcontextprotocol/ext-apps), the page that an MCP server gives to a tool, or HTML that the agent writes. The option `apps` turns the pages on. The web draws them, and the terminal shows their title and their text. For forms and tables that the chat draws with its widgets, see [Agent Interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md).

______________________________________________________________________

## Turn On Pages

`web.run` and `terminal.run` take an `Apps` as `apps`. The example passes the requests on to an MCP server with the `Client` of the package `mcp`:

```python
async def ask(request):
    """Pass a request of the chat on to the MCP server."""
    async with Client(server) as client:
        if request.method == "tools/call":
            return await client.call_tool(**request.params)
        return await client.read_resource(**request.params)


apps = Apps(request=ask, allowed_tools=["track_parcel"])

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        apps=apps,
    )
```

| Option of `Apps`  | Default | What it does                                                                                                                                                                                                                                                                                                                                                     |
| ----------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `request`         | `None`  | A function, sync or async, that asks the MCP server. It takes an `AppRequest` with `method`, `params`, `server_id` and `server_hash`, and returns the result as MCP describes it. Without it, the chat asks the agent. A function that is not async runs in a thread, so it cannot use the NiceGUI page. An answer that takes longer than 60 seconds is an error |
| `tool`            | `False` | Offers the agent the tool `show_html`, with which a model writes a page. Its description is part of each request                                                                                                                                                                                                                                                 |
| `allowed_servers` | `()`    | The servers that a page may load from and send to, such as `https://tiles.example.com` or `https://*.example.com`. An MCP app reaches those of them that it names itself                                                                                                                                                                                         |
| `allowed_tools`   | `()`    | The tools of its MCP server that an app may call without a question to the user                                                                                                                                                                                                                                                                                  |
| `full_screen`     | `True`  | Whether a page may fill the window                                                                                                                                                                                                                                                                                                                               |
| `context_servers` | `()`    | The MCP servers whose apps may add a text for the agent to each run, named as in `serverId`                                                                                                                                                                                                                                                                      |

A list that is given as one text raises a `TypeError`, and a server with a path a `ValueError`. A page that cannot be loaded shows the reason in its place.

______________________________________________________________________

## Sources of a Page

| Agent                                                                                                                                                          | What it needs                                      |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| names the page of an MCP server in an activity `mcp-apps`                                                                                                      | `Apps(request=...)`                                |
| uses the [middleware for MCP Apps](https://github.com/ag-ui-protocol/ag-ui/tree/main/middlewares/mcp-apps-middleware) of AG-UI, which is written in TypeScript | `Apps()`, because the agent passes the requests on |
| sends an activity `html`, with `title`, `html` and `text`                                                                                                      | `Apps()`                                           |
| does none of these                                                                                                                                             | `Apps(tool=True)`                                  |

In Python, a tool of the agent calls the MCP server and names the page in an activity:

```python
@agent.tool_plain
async def track_parcel(order: int):
    """Show where the parcel of an order is."""
    arguments = {"order": order}
    async with Client(server) as client:
        result = await client.call_tool("track_parcel", arguments)
    page = ActivitySnapshotEvent(
        message_id=str(uuid4()),
        activity_type="mcp-apps",
        content={
            "resourceUri": PAGE,
            "serverId": "parcels",
            "toolInput": arguments,
            "result": result.model_dump(mode="json", by_alias=True, exclude_none=True),
        },
    )
    return ToolReturn(result.structured_content, metadata=[page])
```

The MCP server gives the tool and the page the same address:

```python
@server.tool(meta={"ui": {"resourceUri": PAGE}})
def track_parcel(order: int) -> dict[str, int | str]:
    """Say where the parcel of an order is."""
    asked.append(order)
    step = min(len(asked) + 1, len(PLACES))
    return {"step": step, "place": PLACES[step - 1]}


@server.resource(PAGE, mime_type="text/html;profile=mcp-app")
def page() -> str:
    """The page that shows a parcel."""
    return Path(__file__).with_name("track.html").read_text(encoding="utf-8")
```

HTML of the agent gets the colours and the fonts of the chat, in the light and the dark mode. An MCP app gets them as CSS variables of the protocol.

______________________________________________________________________

## Requests of an MCP App

An app talks to the chat with the JSON-RPC messages of MCP Apps. This page of the example uses four of them:

```html
// The agent gets this text with each message of the user
const tellAgent = () => {
  const text = `Packed: ${packed.join(", ") || "nothing"}`;
  return ask("ui/update-model-context", { content: [{ type: "text", text }] });
};
// The chat keeps the state, and gives it back in `hostContext.viewState`
const keepState = () => ask("ui/set-view-state", { state: { packed } });
// The user is asked before the file is saved
const saveFile = () => {
  const text = articles.map((name) => `${name},${packed.includes(name)}`).join("\n");
  const resource = { uri: "file:///packing.csv", mimeType: "text/csv", text };
  return ask("ui/download-file", { contents: [{ type: "resource", resource }] });
};
// Works only after a click in the page
const fillWindow = () => ask("ui/request-display-mode", { mode: "fullscreen" });
```

```python
options = {
    "title": "Shop Assistant",
    "apps": Apps(request=read, context_servers=["packing"]),
    "suggestions": ["Pack order 1042.", "What is packed?"],
}
```

### Full Screen

`ui/request-display-mode` with `fullscreen` lets the page fill the window of the browser. The bar of the page has a button "Full screen" for the same. It works only after the user has clicked or typed in the page, so a page never starts in full screen. Escape and the button "Leave full screen" end it. `Apps(full_screen=False)` turns it off.

### Text for the Agent

`ui/update-model-context` gives the agent a text, such as what the user has picked. The chat sends it as an entry of the AG-UI `context` with each run, while the page is shown. The user sees the text below the page, and stops it with "Do not send it". The page is then told no for as long as the conversation is open. When the agent changes the page, the text goes until the page sends it again.

The server of the app has to be in `context_servers`, because the text reaches the model without a question. It has at most 4,000 characters, a new one replaces the last one, and it is not saved with the conversation. Pydantic AI does not pass `context` to the model by itself. The endpoint finds it in `run_input.context` of the `AGUIAdapter`, and can add it to the instructions.

### State of the Page

`ui/set-view-state` keeps an object of at most 65,536 bytes. With [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md), it is saved with the conversation, and the page gets it back as `hostContext.viewState` when it is shown again. `null` removes it.

Before the chat removes a page, it sends `ui/resource-teardown` and waits up to half a second, in which the page can still save. A closed browser tab gives no such notice, so a page has to save after each change.

### Files

`ui/download-file` offers the user up to five files, or the address of one on the web. The chat shows the names and the sizes, and saves nothing before the user agrees.

`ui/set-view-state` and `ui/download-file` come from the draft of MCP Apps and may change with it. `hostCapabilities` tells a page what the chat offers: `updateModelContext`, `viewState` and `downloadFile`.

______________________________________________________________________

## Security

A page is code that nobody has checked. Each one runs in a frame of its own, without access to the chat, its cookies or its storage:

| The page wants to                          | What happens                                                        |
| ------------------------------------------ | ------------------------------------------------------------------- |
| load from a server or send to one          | blocked, except for `allowed_servers`                               |
| call a tool of its MCP server              | refused, except for `allowed_tools`, and at most four calls at once |
| send a message for the user (`ui/message`) | the chat shows the text, and the user presses Send or Cancel        |
| open a link (`ui/open-link`)               | the chat shows the address, and the user presses Open or Cancel     |
| save a file                                | the chat shows the name, and the user presses Save or Cancel        |
| go to another address                      | blocked                                                             |
| send more than 200 messages in a second    | the chat closes the page                                            |

- **Questions:** Send, Open and Save work only after the question has stood still for one second, so a page cannot put a button below a click that has already begun. After three refusals, a page can ask nothing more in this chat, also when it is loaded again.
- **Hidden text:** signs that nobody sees are removed from a message and from the text for the agent.
- **Allowed servers:** each of them can receive what the page knows, such as the result of the tool.
- **Allowed tools:** they run without a question, so the list should hold only tools that read.
- **Browsers:** Chrome 152 and later refuse every connection to a server that is not allowed. Other browsers do not know that rule ([`Connection-Allowlist`](https://developer.chrome.com/blog/connection-allowlist-announcement)), and a hostile page may still send data out there over WebRTC or by a link that loads ahead. For users with other browsers, show only pages of trusted servers.

______________________________________________________________________

## Limits

- **Storage:** cookies, `localStorage`, a camera, a microphone and a frame of another site do not work in a page.
- **Resources:** an app cannot read other resources of its server.
- **Writing:** a page that calls `document.write` after it has loaded is closed, because the chat cannot tell this from another address. Changing the elements of the page works.
- **Size:** a page has at most 4 million characters. One higher than 800 pixels scrolls.
- **Terminal:** it shows the title and the text of the page, and never opens the page in a browser, where nothing would keep it apart. The text has to be enough by itself.

______________________________________________________________________

## Runnable Example

`docs/snippets/agent-pages/example.py` holds the chat with a scripted agent. `agent.py` is the same agent with Pydantic AI, `server.py` is the MCP server of both, and `docs/snippets/agent-pages/track.html` is the page. `packing.py` opens the page with the four requests:

```bash
uv run --all-extras python docs/snippets/agent-pages/example.py
uv run --all-extras python docs/snippets/agent-pages/packing.py
```

______________________________________________________________________

## Full Files

example.py

```python
"""Shows the page of an MCP server in the chat of a shop."""

import sys
from pathlib import Path

from mcp import Client

from ag_ui_kit import Apps, ScriptedAgent, web
from ag_ui_kit.client.scripted import say, show_activity

sys.path.insert(0, str(Path(__file__).parent))
from server import PAGE, server

parcel = show_activity(
    "mcp-apps",
    {
        "resourceUri": PAGE,
        "serverId": "parcels",
        "toolInput": {"order": 1042},
        "result": {
            "content": [{"type": "text", "text": "At the warehouse"}],
            "structuredContent": {"step": 1, "place": "At the warehouse"},
        },
    },
)
agent = ScriptedAgent(
    [
        [parcel, say("Here is the parcel of order 1042.")],
        say("The carrier brings order 1042 on **Saturday**."),
    ],
    repeat=True,
    delay=0.05,
)


async def ask(request):
    """Pass a request of the chat on to the MCP server."""
    async with Client(server) as client:
        if request.method == "tools/call":
            return await client.call_tool(**request.params)
        return await client.read_resource(**request.params)


apps = Apps(request=ask, allowed_tools=["track_parcel"])

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        apps=apps,
    )
```

server.py

```python
"""An MCP server with a tool that has a page of its own."""

from pathlib import Path

from mcp.server.mcpserver import MCPServer

PAGE = "ui://parcels/track.html"
PLACES = ["At the warehouse", "In a van near Porto", "At the depot in Lisbon"]
asked = []

server = MCPServer("parcels")


@server.tool(meta={"ui": {"resourceUri": PAGE}})
def track_parcel(order: int) -> dict[str, int | str]:
    """Say where the parcel of an order is."""
    asked.append(order)
    step = min(len(asked) + 1, len(PLACES))
    return {"step": step, "place": PLACES[step - 1]}


@server.resource(PAGE, mime_type="text/html;profile=mcp-app")
def page() -> str:
    """The page that shows a parcel."""
    return Path(__file__).with_name("track.html").read_text(encoding="utf-8")
```

track.html

```html
<!doctype html>
<html lang="en">
  <title>Track a parcel</title>
  <style>
    body {
      margin: 0;
      padding: 16px;
      color: var(--color-text-primary);
      font: 15px/1.5 var(--font-sans, sans-serif);
    }
    ol {
      display: flex;
      margin: 0 0 16px;
      padding: 0;
      list-style: none;
    }
    li {
      flex: 1;
      padding-top: 8px;
      border-top: 4px solid var(--color-border-primary, #ddd);
      color: var(--color-text-secondary);
    }
    li.done {
      border-color: var(--color-text-info, blue);
      color: inherit;
    }
    p {
      margin: 0 0 12px;
    }
    button {
      padding: 6px 14px;
      border: 1px solid var(--color-border-secondary, #888);
      border-radius: var(--border-radius-md, 8px);
      background: none;
      color: inherit;
      font: inherit;
    }
  </style>
  <p id="place" role="status">Waiting for the parcel</p>
  <ol id="steps"></ol>
  <button id="refresh">Refresh</button>
  <button id="saturday">Deliver on Saturday</button>
  <script>
    // MCP Apps speaks JSON-RPC: a message with an id is a request, and one without is a notice
    const open = new Map();
    let last = 0;
    const send = (message) => parent.postMessage({ jsonrpc: "2.0", ...message }, "*");
    const ask = (method, params) =>
      new Promise((resolve, reject) => {
        const id = (last += 1);
        open.set(id, { resolve, reject });
        send({ id, method, params });
      });

    let order;
    const show = ({ step, place }) => {
      document.getElementById("place").textContent = place;
      const names = ["Packed", "On its way", "In your city", "Delivered"];
      const items = names.map((name, number) => {
        const item = document.createElement("li");
        item.textContent = name;
        item.className = number < step ? "done" : "";
        return item;
      });
      document.getElementById("steps").replaceChildren(...items);
    };
    const wear = ({ theme, styles }) => {
      const { style } = document.documentElement;
      if (theme) style.colorScheme = theme;
      for (const [name, value] of Object.entries(styles?.variables ?? {})) {
        style.setProperty(name, value);
      }
    };

    addEventListener("message", ({ source, data }) => {
      if (source !== parent) return;
      if (open.has(data.id)) {
        const { resolve, reject } = open.get(data.id);
        open.delete(data.id);
        return data.error ? reject(data.error) : resolve(data.result);
      }
      if (data.method === "ui/notifications/tool-input") order = data.params.arguments.order;
      if (data.method === "ui/notifications/tool-result") show(data.params.structuredContent);
      if (data.method === "ui/notifications/host-context-changed") wear(data.params);
    });

    document.getElementById("refresh").addEventListener("click", async () => {
      const result = await ask("tools/call", { name: "track_parcel", arguments: { order } });
      show(result.structuredContent);
    });
    document.getElementById("saturday").addEventListener("click", () => {
      const text = `Deliver order ${order} on Saturday.`;
      ask("ui/message", { role: "user", content: [{ type: "text", text }] }).catch(() => {});
    });

    const root = document.documentElement;
    new ResizeObserver(() => {
      const { width, height } = root.getBoundingClientRect();
      send({ method: "ui/notifications/size-changed", params: { width, height } });
    }).observe(root);

    ask("ui/initialize", {
      protocolVersion: "2026-01-26",
      appInfo: { name: "track", version: "1.0.0" },
      appCapabilities: {},
    }).then((host) => {
      wear(host.hostContext);
      send({ method: "ui/notifications/initialized" });
    });
  </script>
</html>
```

agent.py

```python
"""A Pydantic AI agent that shows the page of an MCP server, at http://127.0.0.1:8000."""

import sys
from pathlib import Path
from uuid import uuid4

import uvicorn
from ag_ui.core import ActivitySnapshotEvent
from mcp import Client
from pydantic_ai import Agent, ToolReturn
from pydantic_ai.models.function import DeltaToolCall, FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.routing import Route

sys.path.insert(0, str(Path(__file__).parent))
from server import PAGE, server


async def answer(messages, info):
    """Call the tool first, and then answer, as a model would."""
    if any(part.part_kind == "tool-return" for part in messages[-1].parts):
        yield "Here is the parcel of order 1042."
    else:
        yield {0: DeltaToolCall(name="track_parcel", json_args='{"order": 1042}')}


agent = Agent(FunctionModel(stream_function=answer))


@agent.tool_plain
async def track_parcel(order: int):
    """Show where the parcel of an order is."""
    arguments = {"order": order}
    async with Client(server) as client:
        result = await client.call_tool("track_parcel", arguments)
    page = ActivitySnapshotEvent(
        message_id=str(uuid4()),
        activity_type="mcp-apps",
        content={
            "resourceUri": PAGE,
            "serverId": "parcels",
            "toolInput": arguments,
            "result": result.model_dump(mode="json", by_alias=True, exclude_none=True),
        },
    )
    return ToolReturn(result.structured_content, metadata=[page])


async def run(request):
    """Answer a run of AG-UI."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

packing.html

```html
<!doctype html>
<html lang="en">
  <title>Pack an order</title>
  <style>
    body {
      margin: 0;
      padding: 16px;
      color: var(--color-text-primary);
      font: 15px/1.5 var(--font-sans, sans-serif);
    }
    label {
      display: block;
      padding: 6px 0;
    }
    button {
      margin: 12px 8px 0 0;
      padding: 6px 14px;
      border: 1px solid var(--color-border-secondary, #888);
      border-radius: var(--border-radius-md, 8px);
      background: none;
      color: inherit;
      font: inherit;
    }
  </style>
  <div id="articles"></div>
  <button id="save">Save as file</button>
  <button id="large">Large view</button>
  <script>
    const open = new Map();
    let last = 0;
    const send = (message) => parent.postMessage({ jsonrpc: "2.0", ...message }, "*");
    const ask = (method, params) =>
      new Promise((resolve, reject) => {
        const id = (last += 1);
        open.set(id, { resolve, reject });
        send({ id, method, params });
      });

    let articles = [];
    let packed = [];
    let host = {};
    // The agent gets this text with each message of the user
    const tellAgent = () => {
      const text = `Packed: ${packed.join(", ") || "nothing"}`;
      return ask("ui/update-model-context", { content: [{ type: "text", text }] });
    };
    // The chat keeps the state, and gives it back in `hostContext.viewState`
    const keepState = () => ask("ui/set-view-state", { state: { packed } });
    // The user is asked before the file is saved
    const saveFile = () => {
      const text = articles.map((name) => `${name},${packed.includes(name)}`).join("\n");
      const resource = { uri: "file:///packing.csv", mimeType: "text/csv", text };
      return ask("ui/download-file", { contents: [{ type: "resource", resource }] });
    };
    // Works only after a click in the page
    const fillWindow = () => ask("ui/request-display-mode", { mode: "fullscreen" });

    const wear = ({ theme, styles }) => {
      const { style } = document.documentElement;
      if (theme) style.colorScheme = theme;
      for (const [name, value] of Object.entries(styles?.variables ?? {})) {
        style.setProperty(name, value);
      }
    };
    const draw = () => {
      const lines = articles.map((name) => {
        const line = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = packed.includes(name);
        box.addEventListener("change", () => {
          packed = box.checked ? [...packed, name] : packed.filter((one) => one !== name);
          if (host.updateModelContext) tellAgent().catch(() => {});
          if (host.viewState) keepState().catch(() => {});
        });
        line.append(box, ` ${name}`);
        return line;
      });
      document.getElementById("articles").replaceChildren(...lines);
    };
    document.getElementById("save").addEventListener("click", () => saveFile().catch(() => {}));
    document.getElementById("large").addEventListener("click", () => fillWindow());

    addEventListener("message", ({ source, data }) => {
      if (source !== parent) return;
      if (open.has(data.id)) {
        const { resolve, reject } = open.get(data.id);
        open.delete(data.id);
        return data.error ? reject(data.error) : resolve(data.result);
      }
      if (data.method === "ui/notifications/tool-result") {
        articles = data.params.structuredContent.articles;
        draw();
      }
      if (data.method === "ui/notifications/host-context-changed") wear(data.params);
      // The page is about to go. The state is kept already, so it answers at once
      if (data.method === "ui/resource-teardown") send({ id: data.id, result: {} });
    });

    const root = document.documentElement;
    new ResizeObserver(() => {
      const { width, height } = root.getBoundingClientRect();
      send({ method: "ui/notifications/size-changed", params: { width, height } });
    }).observe(root);

    ask("ui/initialize", {
      protocolVersion: "2026-01-26",
      appInfo: { name: "packing", version: "1.0.0" },
      appCapabilities: { availableDisplayModes: ["inline", "fullscreen"] },
    }).then(({ hostCapabilities, hostContext }) => {
      host = hostCapabilities;
      packed = hostContext.viewState?.packed ?? [];
      if (packed.length && host.updateModelContext) tellAgent().catch(() => {});
      wear(hostContext);
      send({ method: "ui/notifications/initialized" });
    });
  </script>
</html>
```

packing.py

```python
"""An MCP app that tells the agent what is packed, keeps its state and saves a file."""

from pathlib import Path

from ag_ui_kit import Apps, ScriptedAgent, web
from ag_ui_kit.client.scripted import say, show_activity

PAGE = "ui://packing/order.html"
ARTICLES = ["Wool scarf", "Tea cup", "Candle"]


def read(request):
    """Return the page, in place of an MCP server."""
    page = Path(__file__).with_name("packing.html").read_text(encoding="utf-8")
    kind = "text/html;profile=mcp-app"
    return {"contents": [{"uri": PAGE, "mimeType": kind, "text": page}]}


def answer(run_input):
    """Show the page, or repeat what it says is packed."""
    if "packed" in run_input.messages[-1].content:
        notes = [entry.value for entry in run_input.context]
        return say(notes[0] if notes else "The page does not tell me.")
    result = {
        "content": [{"type": "text", "text": ", ".join(ARTICLES)}],
        "structuredContent": {"articles": ARTICLES},
    }
    app = {"resourceUri": PAGE, "serverId": "packing", "result": result}
    return [show_activity("mcp-apps", app), say("These articles are in order 1042.")]


# Scripted agent for the example. Pass the URL of an AG-UI endpoint in its place.
agent = ScriptedAgent([answer], repeat=True)

options = {
    "title": "Shop Assistant",
    "apps": Apps(request=read, context_servers=["packing"]),
    "suggestions": ["Pack order 1042.", "What is packed?"],
}

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, **options)
```
