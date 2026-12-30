# Chat

The parts of a chat stand around the cards: the window, the message box, and the entries of an answer, such as a tool call. The options of `web.run` and `terminal.run` turn them on. For the parts inside a card, see [Widgets](widgets/index.md).

Each example defines an `agent` and its `options`, for `web.run(agent, **options)` or `terminal.run(agent, **options)`. The files in [`docs/snippets/chat-components`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/docs/snippets/chat-components) take the channel to open:

```bash
uv run --all-extras python docs/snippets/chat-components/approval.py web
uv run --all-extras python docs/snippets/chat-components/approval.py terminal
```

---

## Window

### Page

`web.run` fills a web page with the chat, and `terminal.run` the terminal. [Options](../configuration/options.md) lists all arguments.

=== "Web"

    ![A page with the title Shop Assistant, a question of the user, the answer and the message box](../assets/chat/page-light.png#only-light){ width="760" loading=lazy }
    ![A page with the title Shop Assistant, a question of the user, the answer and the message box](../assets/chat/page-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same chat in a terminal, with the keys in the last line](../assets/chat/page-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/page.py:example"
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

![A page of a shop with the chat open at its right side, over the full height](../assets/chat/sidebar-light.png#only-light){ width="760" loading=lazy }
![A page of a shop with the chat open at its right side, over the full height](../assets/chat/sidebar-dark.png#only-dark){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/panel.py:sidebar"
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

![A page of a shop with the chat open in a window at the bottom right corner](../assets/chat/popup-light.png#only-light){ width="760" loading=lazy }
![A page of a shop with the chat open in a window at the bottom right corner](../assets/chat/popup-dark.png#only-dark){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/panel.py:popup"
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

Escape closes both, and the focus goes back to the button. The terminal has no panel, because the chat is the whole screen. [Embed the App](../guides/chat-features/terminal-channel.md#embed-the-app) shows the chat inside another Textual program.

### Conversation List

`conversations` takes a `ConversationStore`, which keeps the messages in a file. The chat lists the conversations, with the pinned and then the latest ones first. The user can search them, save one as a file, and leave one while the agent works in it. [Conversations](../guides/chat-features/conversations.md) describes the store, and separate lists for several users.

=== "Web"

    ![The list of two conversations beside the chat, with the button New conversation and a search box above it](../assets/chat/conversations-light.png#only-light){ width="760" loading=lazy }
    ![The list of two conversations beside the chat, with the button New conversation and a search box above it](../assets/chat/conversations-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the list of two conversations in place of the chat, with its keys in the last line](../assets/chat/conversations-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/conversations.py:example"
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

A mapping of names to agents in place of one agent adds a list to the title bar. Each agent has a separate conversation. [Several Agents](../guides/agents/several-agents.md) covers headers for each agent, and agents that give work to others.

=== "Web"

    ![The open list in the title bar, with Shop Assistant and Warehouse](../assets/chat/agents-light.png#only-light){ width="760" loading=lazy }
    ![The open list in the title bar, with Shop Assistant and Warehouse](../assets/chat/agents-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the list of the agents Shop Assistant and Warehouse](../assets/chat/agents-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/agents.py:example"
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

`inspector=True` adds a panel with the events that the agent sent, its tools and the shared state. It is for the development of an agent, because it shows everything that the agent sends. [Inspector](../guides/debug-and-test/inspector.md) describes the panel.

=== "Web"

    ![The inspector beside the chat, with the events of one run](../assets/chat/inspector-light.png#only-light){ width="760" loading=lazy }
    ![The inspector beside the chat, with the events of one run](../assets/chat/inspector-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the inspector with the events of one run](../assets/chat/inspector-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/inspector.py:example"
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

---

## Message Box

`settings` takes a `Card` with lists and boxes, such as one for the model. A button beside the message box opens it, and F5 in the terminal. [Agent Settings](../guides/chat-features/web-channel.md#agent-settings) shows how the agent reads the values.

=== "Web"

    ![The user opens the settings beside the message box, chooses the thorough model and saves. The next answer comes from that model](../assets/moving/settings-web.gif){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the user opens the settings with F5, chooses the thorough model and saves. The next answer comes from that model](../assets/moving/settings-terminal.gif){ width="760" loading=lazy }

### Welcome Screen and Suggestions

An empty chat shows a greeting. `Labels` holds the greeting and the line below it, and `suggestions` offers messages that one click sends. A function in `parts` draws another greeting, see [Theme and Icons](../configuration/theme-and-icons.md#draw-a-part).

=== "Web"

    ![An empty chat with the greeting Welcome to the shop, a line below it and two suggestions](../assets/chat/welcome-light.png#only-light){ width="760" loading=lazy }
    ![An empty chat with the greeting Welcome to the shop, a line below it and two suggestions](../assets/chat/welcome-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same greeting and suggestions in a terminal](../assets/chat/welcome-terminal.png){ width="760" loading=lazy }

A list gives the same suggestions in every empty chat. A function of the session runs again after each answer, so it can offer the next question:

=== "Web"

    ![An answer with the suggestion Where are the parcels? below it](../assets/chat/suggestions-light.png#only-light){ width="760" loading=lazy }
    ![An answer with the suggestion Where are the parcels? below it](../assets/chat/suggestions-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same suggestion below an answer in a terminal](../assets/chat/suggestions-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/welcome.py:example"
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

`attachments` lets a message take files. `Attachments` names the types, the size and the number of the files that the agent can read. [Attachments](../guides/chat-features/attachments.md) shows what the agent gets.

=== "Web"

    ![The message box with a small picture of a parcel above the text](../assets/chat/attachments-light.png#only-light){ width="760" loading=lazy }
    ![The message box with a small picture of a parcel above the text](../assets/chat/attachments-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the name of the file above the text of the message](../assets/chat/attachments-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/attachments.py:example"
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

`commands` takes a list of `Command`, which a slash at the start of the message box opens. A command calls a Python function, and a text that it returns is sent as a message. [Web Channel](../guides/chat-features/web-channel.md#commands-and-suggestions) lists what a command can return.

=== "Web"

    ![A list with the commands late and new above the message box, which holds a slash](../assets/chat/commands-light.png#only-light){ width="760" loading=lazy }
    ![A list with the commands late and new above the message box, which holds a slash](../assets/chat/commands-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same list of commands in a terminal](../assets/chat/commands-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/commands.py:example"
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

`voice` takes a `web.Voice`. Its `transcribe` adds a microphone to the message box, and `read_aloud` a button below each answer that reads it aloud. Each works without the other. [Web Channel](../guides/chat-features/web-channel.md#speak-and-listen) says where the sound goes.

![The chat listens: the message box shows that a recording goes on, and the answer above has a button that reads it aloud](../assets/chat/voice-light.png#only-light){ width="760" loading=lazy }
![The chat listens: the message box shows that a recording goes on, and the answer above has a button that reads it aloud](../assets/chat/voice-dark.png#only-dark){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/voice.py:example"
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

---

## Answer

`on_rating` adds the buttons Good answer and Bad answer, and a bad rating can have a comment. [Ratings](../guides/chat-features/web-channel.md#ratings) shows the function behind them.

=== "Web"

    ![The user rates an answer as a bad one, writes that an order is missing, and the comment stands below the answer](../assets/moving/ratings-web.gif){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the user goes to the answer, rates it as a bad one and writes that an order is missing](../assets/moving/ratings-terminal.gif){ width="760" loading=lazy }

`show_usage=True` adds a line with the [tokens](../guides/chat-features/web-channel.md#token-usage) of the answer, and `times=True` the time of each message.

=== "Web"

    ![On the web, the user asks which orders are late, and below the answer stands that it took 1 204 tokens, 1 180 in and 24 out](../assets/moving/usage-web.gif){ width="760" loading=lazy }

=== "Terminal"

    ![In a terminal, the user asks which orders are late, and below the answer stands that it took 1 204 tokens, 1 180 in and 24 out](../assets/moving/usage-terminal.gif){ width="760" loading=lazy }

### Reasoning

The thoughts of an agent before its answer are one line, which opens. The line needs no option, and appears when the agent sends the reasoning events of AG-UI.

=== "Web"

    ![The open line Thought for a moment, with the thoughts of the agent, above the answer](../assets/chat/reasoning-light.png#only-light){ width="760" loading=lazy }
    ![The open line Thought for a moment, with the thoughts of the agent, above the answer](../assets/chat/reasoning-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same thoughts in a terminal, above the answer](../assets/chat/reasoning-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/reasoning.py:example"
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

A tool call is one line with the name of the tool and its status. It opens to the arguments and the result. A [card function](../guides/results-and-interfaces/cards-and-widgets.md) for the tool turns the result into a card below the line, and `cards` takes the registry with these functions.

=== "Web"

    ![The open call of read_calendar with its argument and result, and the call of list_orders with a table of two orders](../assets/chat/tool_calls-light.png#only-light){ width="760" loading=lazy }
    ![The open call of read_calendar with its argument and result, and the call of list_orders with a table of two orders](../assets/chat/tool_calls-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same two calls in a terminal](../assets/chat/tool_calls-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/tool_calls.py:example"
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

A call that the agent marks as failed has the word "failed" and no card. On the web, the line opens to the reason, and the terminal shows the reason below it. [Failed Tool Calls](../guides/results-and-interfaces/cards-and-widgets.md#failed-tool-calls) lists the marks:

=== "Web"

    ![The open call of list_orders with the word failed, its argument and the reason of the agent](../assets/chat/failed_call-light.png#only-light){ width="760" loading=lazy }
    ![The open call of list_orders with the word failed, its argument and the reason of the agent](../assets/chat/failed_call-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The failed call in a terminal, with the reason below its line](../assets/chat/failed_call-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/failed_call.py:example"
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

An approval is a question of the agent before a tool runs. The chat shows it when a run ends with an AG-UI interrupt, and the agent goes on after the answer. [Approvals](../guides/agents/approvals.md) covers a card function for the question, a form, and an A2UI card of the agent.

=== "Web"

    ![The question of the tool cancel_order with the order 1042 and the buttons Approve and Deny](../assets/chat/approval-light.png#only-light){ width="760" loading=lazy }
    ![The question of the tool cancel_order with the order 1042 and the buttons Approve and Deny](../assets/chat/approval-dark.png#only-dark){ width="760" loading=lazy }

=== "Terminal"

    ![The same question in a terminal](../assets/chat/approval-terminal.png){ width="760" loading=lazy }

```python title="docs/snippets/chat-components/approval.py:example"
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
