# Terminal Channel

`ag_ui_kit.terminal` shows a chat with an AG-UI agent in a [Textual](https://textual.textualize.io/) app. `terminal.run` opens it from Python, and `ag-ui-kit run` from a shell. It needs the extra `terminal`, as [Installation](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/#install) shows. [Theme and Icons](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#theme-of-the-terminal) sets its colours.

______________________________________________________________________

## Open a Chat

`ag-ui-kit run` takes the address of the agent and needs no code:

```bash
ag-ui-kit run http://127.0.0.1:8000
```

| Option         | What it does                         |
| -------------- | ------------------------------------ |
| `--times`      | shows when each message was written  |
| `--no-notices` | switches off the [notices](#notices) |

The command shows text, tool calls and approvals. Cards, headers for the agent and all other options need `terminal.run`, which takes almost the same [options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/#terminal-chat) as `web.run`. [Ask](https://jaehyeon.me/ag-ui-kit/latest/cli/ask/index.md) sends one question from a script.

______________________________________________________________________

## Keys

| Key                | What it does                                                                                                                            |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------- |
| Enter              | sends the message, or presses the button in focus                                                                                       |
| Ctrl+J             | starts a new line in the message                                                                                                        |
| Up, Down           | in the first or the last line of the box, bring back [earlier messages](#messages-and-commands)                                         |
| F3                 | searches the earlier messages, and Enter puts the chosen one into the box                                                               |
| F4                 | opens the message in an editor                                                                                                          |
| F5                 | opens the [settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings), when the chat has them     |
| Tab, Shift+Tab     | moves to the next or the previous button, list or box                                                                                   |
| Enter, Space       | on a line with an arrow, opens the details of a tool call or what the agent thought                                                     |
| Space, Enter       | ticks a check box in a card                                                                                                             |
| Page Up, Page Down | scrolls the chat                                                                                                                        |
| Ctrl+N             | goes back to the newest message                                                                                                         |
| Ctrl+O             | goes to the newest answer, and then to the ones before it                                                                               |
| Ctrl+B             | goes to the newest message of the user, and then to the ones before it, where Enter opens it for a change                               |
| Ctrl+P             | [adds a file](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/index.md) to the message, when the chat takes files |
| Ctrl+L             | shows [the conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md), when the chat keeps them   |
| Ctrl+G             | shows [the agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md) to choose from, when there are several   |
| F12                | opens [the inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md), when the chat has it              |
| Escape             | stops the agent, cancels an open question, or goes back to the message box                                                              |
| Ctrl+R             | starts a failed run again                                                                                                               |
| Ctrl+T             | changes between the dark and the light theme                                                                                            |
| Ctrl+Q             | closes the chat                                                                                                                         |

On an answer, these keys work:

| Key    | What it does                                                                                                                                                                           |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| C      | copies the answer, or a block of code after Tab                                                                                                                                        |
| R      | takes the answer and all that followed it away, and asks again                                                                                                                         |
| +, -   | rates the answer, when the chat has [`on_rating`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#ratings). After -, a line takes a comment, and Enter sends it |
| B      | goes on from the answer in [a new conversation](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#continue-in-a-new-conversation), when the chat keeps them     |
| 1 to 9 | starts one of the `message_actions`                                                                                                                                                    |

The last line of the window names the keys that work at the moment. A narrow window leaves out those that do not fit. A mouse works too, in a terminal that supports it.

### Notices

When the agent finishes or asks something while another window is in front, the terminal rings, and the title of the window gets a dot. The dot goes when the user comes back. Until the chat closes, the title of the window is that of the chat.

The chat knows which window is in front only when the terminal reports it. In tmux, set `focus-events` to `on`, because the chat never rings without it. `notices=False` switches all of it off.

______________________________________________________________________

## Messages and Commands

**Earlier messages:** Up in the first line of the message box brings back the last message, and then the ones before it. Down goes the other way, back to the text that was in the box. F3 searches the messages of the conversation:

**Editor:** F4 opens the message in the program that the variable `VISUAL` or `EDITOR` names. The text is in the box once the file is saved and the editor closed. The agent works on meanwhile. An editor with a window of its own has to wait until the file is closed, such as `code --wait`. Without either variable, the chat says so. When the editor ends with an error, the text stays as it was.

**Change:** Ctrl+B and Enter open the last message of the user. The chat says that the messages below it are removed. They go when the user presses Enter, and the agent answers again from there. What a tool did in them is not undone. Escape leaves the message as it is.

**Queue:** the message box stays open while the agent answers. A message sent then waits above the box and goes out when the answer is complete. Ctrl+B goes to it, Enter puts it back into the box, and Delete removes it. After a run that failed or was stopped, the message is not sent and returns to the box.

**Commands:** a slash at the start of the message box lists the [`commands`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#commands-and-suggestions), with the same keys as in the web page.

______________________________________________________________________

## Agent Settings

F5 opens the card of [`settings`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings), in which the user chooses, for example, the model of the agent. The button Save checks the boxes and keeps the choice, and Escape closes the card without a change. The present choice stands at the lower border of the message box:

______________________________________________________________________

## Draw a Textual Widget

A component is a function that returns a Textual widget in place of a card. It suits what no [widget of a card](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) does, such as a clock that runs. Register the function in a `ComponentRegistry`, and pass the registry as `components`:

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

```
┃ When does the carrier come?

✓ Next pick up
╭─╮   ╷ ╷╭─╴
│ │ : ╰─┤╰─╮
╰─╯     ╵╶─╯

  Pack 1042 first.
```

The clock goes on without the agent, because a Textual widget can change itself.

- **Error in the function:** the card, or else the line of the tool call, takes the place of the widget.
- **Error in `compose` or `render` of the widget:** it ends the chat.

A picture in a card appears as its description and its address. A terminal that knows the graphics protocol of Kitty or Sixel draws it, when `media=Media(picture_hosts=["images.example.com"])` names its server or the card holds it as a `data:` address. A picture of more than 10 MB or 25 million pixels is not loaded.

______________________________________________________________________

## Embed the App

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

`ask` sends a text as the message of the user. F2 is free for a subclass. The keys of the [table above](#keys) belong to the chat.

______________________________________________________________________

## Runnable Example

`docs/snippets/terminal-channel/example.py` holds the clock. The suggestion gives the output above:

```bash
uv run --all-extras python docs/snippets/terminal-channel/example.py
```

`own_app.py` in the same folder holds the app with one more key.

______________________________________________________________________

## Full Files

example.py

```python
"""A Textual widget in place of a card."""

from math import ceil
from time import monotonic

from textual.widgets import Digits

from ag_ui_kit import ComponentRegistry, ScriptedAgent, terminal
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [[call_tool("next_pick_up", result={"minutes": 45}), say("Pack 1042 first.")]],
    repeat=True,
)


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


if __name__ == "__main__":
    terminal.run(
        agent,
        title="Shop Assistant",
        components=components,
        suggestions=["When does the carrier come?"],
    )
```

own_app.py

```python
"""A subclass of ChatApp with one more key, which asks for the late orders."""

from typing import ClassVar

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say
from ag_ui_kit.terminal import ChatApp

agent = ScriptedAgent([say("Orders 1041, 1042 and 1044 are late.")], repeat=True)


class ShopApp(ChatApp):
    """The chat, with F2 for the question that the staff asks most."""

    BINDINGS: ClassVar = [("f2", "ask_late", "Late orders")]

    def action_ask_late(self):
        """Send the question as the user's message."""
        self.ask("Which orders are late?")


if __name__ == "__main__":
    ShopApp(agent, title="Shop Assistant").run()
```
