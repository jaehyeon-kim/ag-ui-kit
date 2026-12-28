# Web Channel

`ag_ui_kit.web` shows a chat in a [NiceGUI](https://nicegui.io/) page. This guide puts the Shop Assistant inside a page of the shop, and draws the orders of the day as a chart. It needs the extra `web`.

## Open a Chat

`web.run` serves a page with the chat and opens it in the browser, as [Getting Started](../getting-started.md#open-it-in-the-browser) shows. Its own settings are the address of the page and whether the browser opens:

| Option | Default | What it does |
|---|---|---|
| `host` | `"127.0.0.1"` | the address the page listens on; `"0.0.0.0"` lets other computers open it |
| `port` | `8080` | the port of the page |
| `show` | `True` | opens the page in the browser |

The page has no login. Put it behind one before other computers can open it, because every visitor can use the agent.

## Draw a Component

A card has twelve widgets, and none is a chart. In the web channel, a function can draw with NiceGUI in place of a card. Register it in a second registry, and pass it as `components`:

```python title="docs/snippets/web-channel/example.py:component"
components = ComponentRegistry()


@components.tool("orders_today")
def orders_today(result):
    """Draw the orders of each hour as bars."""
    hours = [f"{hour}:00" for hour in range(9, 9 + len(result))]
    ui.echart(
        {
            "xAxis": {"type": "category", "data": hours},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": result}],
        }
    )
```

The function draws where the card would be. It returns nothing.

## Put the Chat in Your Own Page

`web.chat` draws the chat where it is called, inside any NiceGUI page:

```python title="docs/snippets/web-channel/example.py:page"
@ui.page("/")
def page():
    """Put the chat below a heading of the application."""
    ui.label("Main Street Shop").classes("text-2xl")
    with ui.column().classes("w-full h-[600px]"):
        web.chat(
            agent,
            title="Shop Assistant",
            components=components,
            suggestions=["How many orders came today?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
```

It takes the same options as `web.run`, without the three of the table. The element around it needs a height, which the chat fills. `web.chat` returns the session, so another part of the page can send a message with `session.send`.

With `web.run`, a browser tab keeps its conversation when the page is loaded again. With `web.chat`, the conversation ends with the page.

![A page of the shop with the chat, and a bar chart of the orders of each hour](../assets/images/web-channel.png)

## Runnable Example

[`docs/snippets/web-channel/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/example.py) holds the page. Run it and press the suggestion to see the chart above:

```bash
uv run --all-extras python docs/snippets/web-channel/example.py
```
