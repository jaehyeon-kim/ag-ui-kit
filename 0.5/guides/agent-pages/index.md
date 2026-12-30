# Agent Pages

An agent page is a whole HTML page that the chat shows in a frame of its own. It is either an [MCP app](https://github.com/modelcontextprotocol/ext-apps), the page that an MCP server gives to a tool, or HTML that the agent writes. The option `apps` turns the pages on. The web draws them, and the terminal shows their title and their text. For forms and tables that the chat draws with its widgets, see [Agent Interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md).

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

`ui/set-view-state` keeps an object of at most 65,536 bytes. With [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md), it is saved with the conversation, and the page gets it back as `hostContext.viewState` when it is shown again. `null` removes it.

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

[`docs/snippets/agent-pages/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/agent-pages/example.py) holds the chat with a scripted agent. [`agent.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/agent-pages/agent.py) is the same agent with Pydantic AI, `server.py` is the MCP server of both, and `docs/snippets/agent-pages/track.html` is the page. [`packing.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/agent-pages/packing.py) opens the page with the four requests:

```bash
uv run --all-extras python docs/snippets/agent-pages/example.py
uv run --all-extras python docs/snippets/agent-pages/packing.py
```
