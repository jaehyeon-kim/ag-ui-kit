# Terminal Channel

`ag_ui_kit.terminal` shows a chat in a [Textual](https://textual.textualize.io/) app. This guide opens the Shop Assistant without code, then draws the orders of the day with a Textual widget. It needs the extra `terminal`.

## Open a Chat Without Code

With an agent at an address, one command is enough:

```bash
ag-ui-kit run http://127.0.0.1:8000
```

The chat shows text, tool calls and approvals. Cards for results and state need the code of the next sections. For an agent that asks for a token, use `terminal.run` with `headers`, as [Connect an Agent](connect-an-agent.md) shows.

## Keys

| Key | What it does |
|---|---|
| Enter | sends the message, or presses the button in focus |
| Ctrl+J | starts a new line in the message |
| Tab | moves to the next button, list or box |
| Escape | stops the agent, or cancels an open question |
| Ctrl+Q | closes the chat |

A mouse works too, in a terminal that supports it.

## Draw a Textual Widget

The terminal draws every card. For a chart, a function can return a Textual widget in place of a card. Register it in a second registry, and pass it as `components`:

```python title="docs/snippets/terminal-channel/example.py:component"
components = ComponentRegistry()


@components.tool("orders_today")
def orders_today(result):
    """Draw the orders of each hour as bars."""
    chart = Sparkline(result)
    chart.styles.height = 4
    chart.styles.width = 40
    return chart
```

```python title="docs/snippets/terminal-channel/example.py:run"
if __name__ == "__main__":
    terminal.run(
        agent,
        title="Shop Assistant",
        components=components,
        suggestions=["How many orders came today?"],
    )
```

```text
 How many orders came today?

orders_today: done
                         ▁▁▁▁▁█████
           ▂▂▂▂          ██████████
     ▁▁▁▁▁▁████▅▅▅▅▅     ███████████████
▁▁▁▁▁███████████████▄▄▄▄▄███████████████

The peak was at 3 pm.
```

A picture in a card appears as its description and its address, because many terminals cannot draw pictures.

## Use the App in Your Own Program

`terminal.ChatApp` is the Textual app that `terminal.run` starts, with the same options. A subclass can add key bindings and styles:

```python title="docs/snippets/terminal-channel/own_app.py:app"
class ShopApp(ChatApp):
    """The chat, with F2 for the question that the staff asks most."""

    BINDINGS: ClassVar = [("f2", "ask_late", "Late orders")]

    def action_ask_late(self):
        """Send the question as the user's message."""
        self.ask("Which orders are late?")


if __name__ == "__main__":
    ShopApp(agent, title="Shop Assistant").run()
```

## Runnable Example

[`docs/snippets/terminal-channel/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/terminal-channel/example.py) holds the chart. Run it and press the suggestion to see the output above:

```bash
uv run --all-extras python docs/snippets/terminal-channel/example.py
```
