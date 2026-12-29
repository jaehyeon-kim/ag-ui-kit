# Pages of the Agent

This guide shows the page of an MCP server inside the chat, where a customer follows a parcel. [Interfaces Made by the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md) is for forms and tables that the chat draws with its own widgets.

## Show a Page

A tool of an MCP server can bring a page along, as [MCP Apps](https://github.com/modelcontextprotocol/ext-apps) describes it. The chat opens none until you pass `Apps`:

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

`terminal.run` takes `apps` as well. A terminal cannot show a page, so it shows the title and the text of the page. It never opens the page in a browser, where nothing would keep it apart.

`request` fetches the page, and calls the tools for the button Refresh. It gets an `AppRequest` with the `method`, the `params` and the `server_id`, so that one function can serve several servers. `Client` comes from the package `mcp`.

## Where a Page Comes From

| The agent                                                                                                                      | What it needs                                           |
| ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------- |
| names the page of an MCP server                                                                                                | `Apps(request=...)`                                     |
| uses the [middleware for MCP Apps](https://github.com/ag-ui-protocol/ag-ui/tree/main/middlewares/mcp-apps-middleware) of AG-UI | `Apps()`, because the agent passes the requests on      |
| sends an activity of the type `html`, with `title`, `html` and `text`                                                          | `Apps()`                                                |
| does none of these                                                                                                             | `Apps(tool=True)`, which offers it the tool `show_html` |

The middleware is written in TypeScript. In Python, the tool of the agent names the page itself, in an activity of the type `mcp-apps`:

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

The server gives the tool and the page the same address:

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

With `tool=True`, the model writes the whole page. The description of the tool is part of each request. HTML of the agent gets the colours and the fonts of the chat, in the light and the dark mode.

## What a Page May Do

A page is code that nobody has checked. Each one runs in a frame of its own, without access to the chat, its cookies or its storage. It gets more only where you or the user agree:

| The page wants to                       | What happens                                                        |
| --------------------------------------- | ------------------------------------------------------------------- |
| load from a server or send to one       | blocked, except for `allowed_servers`                               |
| call a tool of its MCP server           | refused, except for `allowed_tools`, and at most four calls at once |
| send a message for the user             | the chat shows the text, and the user presses Send or Cancel        |
| open a link                             | the chat shows the address, and the user presses Open or Cancel     |
| go to another address                   | blocked                                                             |
| send more than 200 messages in a second | the chat closes the page                                            |

Send and Open work only after the question has stood still for one second, so that a page cannot put a button below a click that the user has already begun. The agent gets the text as the user sees it: signs that nobody sees are removed, and empty lines too. After three refusals, a page can ask nothing more in this chat, also when the user loads it again. An MCP app reaches only the servers that it names itself and that you allow, as in `Apps(allowed_servers=["https://tiles.example.com"])`. `https://*.example.com` allows every server below that name.

Every server in the list can receive what the page knows, such as the result of the tool. A tool in `allowed_tools` runs without a question, so name only tools that read.

## Limits

- **Browsers:** Chrome 152 and later refuse every connection to a server that you do not allow. Other browsers do not know that rule ([`Connection-Allowlist`](https://developer.chrome.com/blog/connection-allowlist-announcement)), and a hostile page may still send data out there over WebRTC or by a link that loads ahead. Show only pages of servers that you trust when your users have other browsers.
- **Storage:** a page keeps nothing. An app that needs cookies, `localStorage`, a camera, a microphone or a frame of another site does not work.
- **MCP Apps:** a page stays inside the chat, without a full screen. It cannot read other resources of its server, and cannot change what the model knows without a message. The chat does not tell a page before it removes it (`ui/resource-teardown`), so an app must not wait for that notice.
- **Writing:** a page that calls `document.write` after it has loaded is closed, because the chat cannot tell this from another address. Change the elements of the page instead.
- **Size:** a page has at most 4 million characters. A page higher than 800 pixels scrolls.
- **Terminal:** give each page a text that is enough by itself, because the terminal shows nothing else of it.

## Runnable Example

[`example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.3.0/docs/snippets/agent-pages/example.py) in `docs/snippets/agent-pages` holds the chat with a scripted agent. [`agent.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.3.0/docs/snippets/agent-pages/agent.py) is the same agent with Pydantic AI, `server.py` is the MCP server of both, and `docs/snippets/agent-pages/track.html` is the page:

```bash
uv run --all-extras python docs/snippets/agent-pages/example.py
```
