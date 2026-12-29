# Terminal Channel

`ag_ui_kit.terminal` shows a chat in a [Textual](https://textual.textualize.io/) app. This guide opens the Shop Assistant without code, counts down to the carrier with a Textual widget, and gives the chat the colours of the shop. It needs the extra `terminal`.

## Open a Chat Without Code

With an agent at an address, one command is enough:

```bash
ag-ui-kit run http://127.0.0.1:8000
```

The chat shows text, tool calls and approvals. Cards for results and state need the code of the next sections. For an agent that asks for a token, use `terminal.run` with `headers`, as [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/index.md) shows.

## Keys

| Key                | What it does                                                                                                                   |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------ |
| Enter              | sends the message, or presses the button in focus                                                                              |
| Ctrl+J             | starts a new line in the message                                                                                               |
| Tab, Shift+Tab     | moves to the next or the previous button, list or box                                                                          |
| Enter, Space       | on a line with an arrow, opens the details of a tool call or what the agent thought                                            |
| Page Up, Page Down | scrolls the chat                                                                                                               |
| Ctrl+N             | goes back to the newest message                                                                                                |
| Ctrl+O             | goes to the newest answer, and then to the ones before it                                                                      |
| Ctrl+B             | goes to your newest message, and then to the ones before it, where Enter opens it for a change                                 |
| Ctrl+P             | [adds a file](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/index.md) to the message, when the chat takes files      |
| Ctrl+L             | shows [the conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md), when the chat keeps them        |
| Ctrl+G             | shows [the agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/index.md) to choose from, when there are several |
| Space, Enter       | ticks a check box in a card                                                                                                    |
| F12                | opens [the inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/index.md), when the chat has it                    |
| Escape             | stops the agent, cancels an open question, or goes back to the message box                                                     |
| Ctrl+R             | starts a failed run again                                                                                                      |
| Ctrl+T             | changes between the dark and the light theme                                                                                   |
| Ctrl+Q             | closes the chat                                                                                                                |

On an answer, these keys work:

| Key    | What it does                                                   |
| ------ | -------------------------------------------------------------- |
| C      | copies the answer, or a block of code after Tab                |
| R      | takes the answer and all that followed it away, and asks again |
| +, -   | rates the answer, when the chat has `on_rating`                |
| 1 to 9 | starts one of your `message_actions`                           |

The last line of the window names the keys that work at the moment. A narrow window leaves out those that do not fit. A mouse works too, in a terminal that supports it.

## Messages and Commands

Ctrl+B and Enter open your last message for a change. The chat says that the messages below it are removed. They go once you press Enter, and the agent answers again from there. What a tool did in them is not undone. Escape leaves the message as it is.

The message box stays open while the agent answers. A message sent then stands above the box, and goes out when the answer is complete. Until then, Ctrl+B goes to it. Enter puts it back into the box, and Delete removes it. After a run that failed or was stopped, the message is not sent and returns to the box.

A slash at the start of the message box lists the [commands of your application](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#commands-and-suggestions), with the same keys as in the web page.

## Draw a Textual Widget

The terminal draws every card, also its [charts](https://jaehyeon.me/ag-ui-kit/latest/widgets/charts/index.md). For what no widget of a card does, such as a clock that runs, a function can return a Textual widget in place of a card. Register it in a second registry, and pass it as `components`:

```python
class Countdown(Digits):
    """A clock that runs backwards, in hours and minutes."""

    def __init__(self, minutes):
        self.end = monotonic() + minutes * 60
        super().__init__(self.left())

    def on_mount(self):
        """Look at the time every second."""
        self.set_interval(1, lambda: self.update(self.left()))

    def left(self):
        """Return the time that is left."""
        minutes = max(0, ceil((self.end - monotonic()) / 60))
        return f"{minutes // 60}:{minutes % 60:02}"


components = ComponentRegistry()


@components.tool("next_pick_up")
def next_pick_up(result):
    """Count down to the carrier."""
    return Countdown(result["minutes"])
```

```python
if __name__ == "__main__":
    terminal.run(
        agent,
        title="Shop Assistant",
        components=components,
        suggestions=["When does the carrier come?"],
    )
```

```text
┃ When does the carrier come?

✓ Next pick up
╭─╮   ╷ ╷╭─╴
│ │ : ╰─┤╰─╮
╰─╯     ╵╶─╯

  Pack 1042 first.
```

The clock goes on without the agent, because a Textual widget can change itself. An error in the function is caught, and the card, or else the line of the tool call, takes the widget's place. An error in the `compose` or `render` of the widget itself ends the chat.

A picture in a card appears as its description and its address. A terminal that knows the graphics protocol of Kitty or Sixel draws it, when `media=Media(picture_hosts=["images.example.com"])` names its server or the card holds it as a `data:` address. A picture of more than 10 MB or 25 million pixels is not loaded.

## Your Own Style

`theme` takes a [theme of Textual](https://textual.textualize.io/guide/design/), which is `Theme` in `textual.theme`, or a dark and a light one that Ctrl+T switches between. Only `name` and `primary` are needed, and the other colours come from ag-ui-kit. `labels` holds the words of the chat, and `parts` draws a part of it:

```python
themes = [
    Theme(name="shop-dark", primary="#0f766e", accent="#5eead4"),
    Theme(name="shop-light", primary="#0f766e", background="#faf8f3", dark=False),
]
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    return Static("    An assistant answers, and it can be wrong.")


if __name__ == "__main__":
    terminal.run(
        agent,
        title="Main Street Shop",
        theme=themes,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
```

- **`theme`** refuses a value that is not a colour, and says which one. A coloured text that would be hard to read is shown in a darker or lighter shade. In a terminal with 16 colours, the chat uses the terminal's own.
- **`parts`** holds functions of the session that return a Textual widget. `title` takes the place of the line at the top, `welcome` that of the greeting, and `footer` stands below the message box.

`labels`, `message_actions`, `on_rating` and `on_error` are the same in both channels. [Answers and Texts](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#answers-and-texts) shows them.

## Use the App in Your Own Program

`terminal.ChatApp` is the Textual app that `terminal.run` starts, with the same options. A subclass can add key bindings and styles:

```python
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

[`docs/snippets/terminal-channel/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/terminal-channel/example.py) holds the clock, and [`docs/snippets/terminal-channel/own_style.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/terminal-channel/own_style.py) the chat of the shop. [`docs/snippets/terminal-channel/own_app.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/terminal-channel/own_app.py) holds the app with a key of its own. Run the first one and press the suggestion to see the output above:

```bash
uv run --all-extras python docs/snippets/terminal-channel/example.py
```
