# Chat

The parts of a chat stand around the cards: the window, the message box, and the entries of an answer, such as a tool call. The options of `web.run` and `terminal.run` turn them on. For the parts inside a card, see [Widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md).

Each example defines an `agent` and its `options`, for `web.run(agent, **options)` or `terminal.run(agent, **options)`. The files in [`docs/snippets/chat-components`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.6.0/docs/snippets/chat-components) take the channel to open:

```bash
uv run --all-extras python docs/snippets/chat-components/approval.py web
uv run --all-extras python docs/snippets/chat-components/approval.py terminal
```

______________________________________________________________________

## Window

### Page

`web.run` fills a web page with the chat, and `terminal.run` the terminal. [Options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/index.md) lists all arguments.

```python
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Orders **1041** and **1042** are late. The carrier has both parcels.")],
    repeat=True,
)
options = {"title": "Shop Assistant", "suggestions": ["Which orders are late?"]}
```

On the web, Tab goes through the buttons and Enter sends the message. In the terminal, the last line names the keys that work at the moment.

### Side Panel and Pop-Up Button

`web.chat` puts the chat into an existing NiceGUI page. `layout` sets its place: `"inline"`, the default, draws it where the call stands, and the two others open it with a button in the corner. A side panel fits a chat that stays open beside the work, and a pop-up a short question.

With `"sidebar"`, the chat takes the right side of the window:

```python
@ui.page("/")
def side_panel():
    """Open the chat at the side of the window."""
    shop()
    web.chat(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        layout="sidebar",
    )
```

With `"popup"`, it opens above the button. `is_open=True` opens it from the start:

```python
@ui.page("/popup")
def pop_up():
    """Open the chat above the button, and have it open from the start."""
    shop()
    web.chat(
        agent,
        title="Shop Assistant",
        suggestions=["Where is order 1042?"],
        layout="popup",
        is_open=True,
    )
```

Escape closes both, and the focus goes back to the button. The terminal has no panel, because the chat is the whole screen. [Embed the App](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/#embed-the-app) shows the chat inside another Textual program.

### Conversation List

`conversations` takes a `ConversationStore`, which keeps the messages in a file. The chat lists the conversations, with the pinned and then the latest ones first. The user can search them, save one as a file, and leave one while the agent works in it. [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md) describes the store, and separate lists for several users.

```python
from ag_ui_kit import ConversationStore, ScriptedAgent
from ag_ui_kit.client.scripted import say


def answer(run_input):
    """Answer from the last message, as an agent does."""
    if "late" in run_input.messages[-1].content:
        return say("Orders **1041** and **1042** are late.")
    return say("The wool scarf sold best this week, 38 times.")


agent = ScriptedAgent([answer], repeat=True)
options = {
    "title": "Shop Assistant",
    "conversations": ConversationStore("conversations.db"),
    "suggestions": ["Which orders are late?", "What sold best this week?"],
}
```

On a narrow window, a button in the title bar opens the list. The three dots of an entry open its menu. In the terminal, Ctrl+L shows the list in place of the chat, the arrow keys choose, Enter opens a conversation, N starts a new one, and the slash searches.

### Agent Chooser

A mapping of names to agents in place of one agent adds a list to the title bar. Each agent has a separate conversation. [Several Agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md) covers headers for each agent, and agents that give work to others.

```python
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = {
    "Shop Assistant": ScriptedAgent([say("Order 1042 is late.")], repeat=True),
    "Warehouse": ScriptedAgent([say("Shelf 4 is empty.")], repeat=True),
}
options = {"suggestions": ["What needs my attention?"]}
```

On the web, the arrow keys move through the open list and Enter chooses. In the terminal, Ctrl+G opens the list.

### Inspector

`inspector=True` adds a panel with the events that the agent sent, its tools and the shared state. It is for the development of an agent, because it shows everything that the agent sends. [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md) describes the panel.

```python
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say

agent = ScriptedAgent(
    [
        [
            call_tool("list_orders", {"status": "late"}, result=[1041, 1042]),
            say("Orders **1041** and **1042** are late."),
        ]
    ],
    repeat=True,
)
options = {
    "title": "Shop Assistant",
    "suggestions": ["Which orders are late?"],
    "inspector": True,
}
```

On the web, a button in the title bar opens it. In the terminal, F12 opens it and Escape goes back to the chat.

______________________________________________________________________

## Message Box

`settings` takes a `Card` with lists and boxes, such as one for the model. A button beside the message box opens it, and F5 in the terminal. [Agent Settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings) shows how the agent reads the values.

### Welcome Screen and Suggestions

An empty chat shows a greeting. `Labels` holds the greeting and the line below it, and `suggestions` offers messages that one click sends. A function in `parts` draws another greeting, see [Theme and Icons](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#draw-a-part).

A list gives the same suggestions in every empty chat. A function of the session runs again after each answer, so it can offer the next question:

```python
from ag_ui_kit import Labels, ScriptedAgent
from ag_ui_kit.client.scripted import say


def suggest(session):
    """Offer two questions at the start, and another one after an answer."""
    if session.messages:
        return ["Where are the parcels?"]
    return ["Which orders are late?", "What sold best this week?"]


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "labels": Labels(
        welcome="Welcome to the shop",
        hint="Ask about orders, parcels and returns.",
    ),
    "suggestions": suggest,
}
```

In both channels, Tab or Shift+Tab goes to a suggestion and Enter sends it.

### Attachments

`attachments` lets a message take files. `Attachments` names the types, the size and the number of the files that the agent can read. [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/index.md) shows what the agent gets.

```python
from ag_ui_kit import Attachments, ScriptedAgent
from ag_ui_kit.client.scripted import say

agent = ScriptedAgent(
    [say("Thank you for the photo. A new parcel leaves today.")], repeat=True
)
options = {
    "title": "Shop Assistant",
    "attachments": Attachments(types=["image/*"], max_size=2_000_000, max_count=3),
}
```

On the web, the user presses the button Add files, drops a file on the message box or pastes one. In the terminal, Ctrl+P asks for the path of a file.

### Command Menu

`commands` takes a list of `Command`, which a slash at the start of the message box opens. A command calls a Python function, and a text that it returns is sent as a message. [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#commands-and-suggestions) lists what a command can return.

```python
from ag_ui_kit import Command, ScriptedAgent
from ag_ui_kit.client.scripted import say


def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "commands": [
        Command("late", "Ask for the late orders of a shop", late),
        Command("new", "Start a new conversation", new),
    ],
}
```

The keys are the same in both channels: the arrow keys choose, Enter or Tab writes the command into the box, and Escape closes the list.

### Voice

`voice` takes a `web.Voice`. Its `transcribe` adds a microphone to the message box, and `read_aloud` a button below each answer that reads it aloud. Each works without the other. [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#speak-and-listen) says where the sound goes.

```python
from ag_ui_kit import ScriptedAgent, web
from ag_ui_kit.client.scripted import say


async def transcribe(recording):
    """Turn speech into text. A real one gives recording.data to a speech model."""
    return "Which orders are late?"


agent = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)
options = {
    "title": "Shop Assistant",
    "voice": web.Voice(transcribe=transcribe, read_aloud=True),
}
```

Enter on the microphone starts and finishes a recording, and Escape discards it. The terminal has no microphone and does not read aloud, so `terminal.run` does not take this option.

______________________________________________________________________

## Answer

`on_rating` adds the buttons Good answer and Bad answer, and a bad rating can have a comment. [Ratings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#ratings) shows the function behind them.

`show_usage=True` adds a line with the [tokens](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage) of the answer, and `times=True` the time of each message.

### Reasoning

The thoughts of an agent before its answer are one line, which opens. The line needs no option, and appears when the agent sends the reasoning events of AG-UI.

```python
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import say, think

agent = ScriptedAgent(
    [
        [
            think("Order 1042 left on Monday. The carrier needs two days."),
            say("Order **1042** should have arrived on Wednesday."),
        ]
    ],
    repeat=True,
)
options = {"title": "Shop Assistant", "suggestions": ["Is order 1042 late?"]}
```

In both channels, Tab goes to the line and Enter opens or closes it.

### Tool Calls

A tool call is one line with the name of the tool and its status. It opens to the arguments and the result. A [card function](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) for the tool turns the result into a card below the line, and `cards` takes the registry with these functions.

```python
from ag_ui_kit import Card, ComponentRegistry, ScriptedAgent, Table
from ag_ui_kit.client.scripted import call_tool, say

cards = ComponentRegistry()


@cards.tool("list_orders")
def list_orders(result):
    """Draw the orders as a table."""
    return Card(widgets=[Table.from_records(result)])


orders = [{"order": 1041, "days late": 2}, {"order": 1042, "days late": 5}]
agent = ScriptedAgent(
    [
        [
            call_tool("read_calendar", {"week": 27}, result="no holidays"),
            call_tool("list_orders", {"status": "late"}, result=orders),
            say("Order **1042** has waited longest."),
        ]
    ],
    repeat=True,
)
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Which orders are late?"],
}
```

In both channels, Tab goes to the line of a call and Enter opens it. A call with a card has no line to open in the terminal.

A call that the agent marks as failed has the word "failed" and no card. On the web, the line opens to the reason, and the terminal shows the reason below it. [Failed Tool Calls](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#failed-tool-calls) lists the marks:

```python
from ag_ui_kit import Card, ComponentRegistry, ScriptedAgent, Table
from ag_ui_kit.client.scripted import call_tool, say

cards = ComponentRegistry()


@cards.tool("list_orders")
def list_orders(result):
    """Draw the orders as a table. A failed call does not reach this function."""
    return Card(widgets=[Table.from_records(result)])


agent = ScriptedAgent(
    [
        [
            call_tool(
                "list_orders",
                {"status": "late"},
                result="",
                error="The order service does not answer.",
            ),
            say("I cannot read the orders now."),
        ]
    ],
    repeat=True,
)
options = {
    "title": "Shop Assistant",
    "cards": cards,
    "suggestions": ["Which orders are late?"],
}
```

### Approval

An approval is a question of the agent before a tool runs. The chat shows it when a run ends with an AG-UI interrupt, and the agent goes on after the answer. [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md) covers a card function for the question, a form, and an A2UI card of the agent.

```python
from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import ask_approval, finish_tool, say


def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
options = {"title": "Shop Assistant", "suggestions": ["Cancel order 1042."]}
```

In both channels, Tab moves between the buttons and Enter presses one. In the terminal, Escape cancels an open question.
