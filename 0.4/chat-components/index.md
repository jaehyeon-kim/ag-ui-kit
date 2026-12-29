# Chat Components

A chat has parts around the cards, such as the message box, the list of conversations and the question of an approval. This page shows each of them with its code. [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) does the same for what stands inside a card.

Each example makes an `agent` and its `options`. `web.run(agent, **options)` opens it in the browser, and `terminal.run(agent, **options)` in the terminal. The files are in [`docs/snippets/chat-components`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.4.0/docs/snippets/chat-components), and each takes the channel to open:

```bash
uv run --all-extras python docs/snippets/chat-components/approval.py web
uv run --all-extras python docs/snippets/chat-components/approval.py terminal
```

## Window

### Page

The chat fills the page or the terminal. It is the shortest way to open an agent, and [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/index.md) and [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/index.md) list all options.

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

`web.chat` puts the chat into a page of your own. With `layout`, it needs no place there, because a button in the corner opens it. Use a side panel for a chat that stays open beside the work, and a pop-up for a short question.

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

Escape closes both, and the focus goes back to the button. The terminal has no panel, because the chat is the whole screen. To put it into an app of your own, see [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/index.md).

### Conversation List

With `conversations`, the chat keeps its messages in a file and lists the conversations, with the latest one first. Use it when the user comes back to earlier answers. [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md) shows how each user gets their own list.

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

On a narrow window, a button in the title bar opens the list. In the terminal, Ctrl+L shows it in place of the chat, the arrow keys choose, Enter opens a conversation, and N starts a new one.

### Agent Chooser

A mapping of names and agents gives the user a choice. Each agent has a conversation of its own. [Several Agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/index.md) shows more, such as agents that give work to others.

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

The inspector shows the events that the agent sent, its tools and the shared state. Use it while you build an agent, and leave it out where others use the chat. [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/index.md) explains what it shows.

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

## Message Box

### Welcome Screen and Suggestions

An empty chat greets the user. `Labels` holds the greeting and the line below it, and `suggestions` offers messages that one click sends. [Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/index.md) shows how to draw a welcome of your own.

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

With `attachments`, a message takes files. Name the types and the size that your agent can read. [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/index.md) shows what the agent gets.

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

A slash at the start of the message box lists the commands of your application. Use them for steps that the user repeats, such as a new conversation. [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#commands-and-suggestions) shows what a command may return.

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

`voice` adds a microphone to the message box, and a button below each answer that reads it aloud. Each works without the other. [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#speak-and-listen) says where the sound goes.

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

## Answer

### Reasoning

What an agent thinks before it answers is one line, which opens. It needs no option: the line appears when the agent sends its thoughts.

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

A call of a tool is one line with its name and its status, and it opens to the arguments and the result. A function that you register for the tool turns the result into a card, which stands below the line. [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md) shows how.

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

In both channels, Tab goes to the line of a call and Enter opens it.

### Approval

A tool that changes something can wait for the user. The chat asks, and the agent goes on after the answer. [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/approvals/index.md) shows a card of your own for the question, and one that asks for values.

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
