# How It Works

ag-ui-kit is a client of [AG-UI](https://docs.ag-ui.com/), the protocol between an agent and its interface. `ag_ui_kit.client` sends each message to the agent and reads the events of the answer. `ag_ui_kit.channels` passes the result to a channel, and `ag_ui_kit.web` or `ag_ui_kit.terminal` draws it.

![The agent sends events to ag_ui_kit.client, which checks them and keeps messages, state and approvals. Widgets turn a tool result or the state into a card. ag_ui_kit.channels posts each item, and ag_ui_kit.web or ag_ui_kit.terminal draws it](assets/diagrams/how-it-works.png)

| Part | What it does |
|---|---|
| Agent | any AG-UI endpoint, in the same program or on another computer |
| `ag_ui_kit.client` | checks the events, and keeps the messages, the state and the approvals of a conversation in a `ChatSession` |
| Widgets | show a tool result or the state as a table, a chart or a form |
| `ag_ui_kit.channels` | posts each item once, and updates it in place |
| `ag_ui_kit.web`, `ag_ui_kit.terminal` | draw the items in a NiceGUI page or a Textual app |

---

## Runs and Events

A **run** is one request to the agent and the stream of its answer. The request holds the conversation, the shared state and the front-end tools. The answer is a sequence of **events**, sent as Server-Sent Events over HTTP.

This file sends one message to a scripted agent. It prints the type of each event, and then the items that a channel draws:

```python title="docs/snippets/how-it-works/example.py:main"
async def main():
    """Send one message and print what happens."""
    agent = PrintingAgent(
        [
            [
                call_tool("list_orders", {"status": "late"}, result=ORDERS),
                set_state({"orders": ORDERS}),
                say("One is late."),
            ]
        ]
    )
    session = ChatSession(agent)
    await session.send("Which orders are late?")
    print()
    for item in session.items:
        print(f"{item.kind}: {item.name or item.text}")
    print(f"state: {session.state}")
```

```text
RUN_STARTED
TOOL_CALL_START
TOOL_CALL_ARGS
TOOL_CALL_END
TOOL_CALL_RESULT
STATE_SNAPSHOT
TEXT_MESSAGE_START
TEXT_MESSAGE_CONTENT
TEXT_MESSAGE_CONTENT
TEXT_MESSAGE_CONTENT
TEXT_MESSAGE_END
RUN_FINISHED

message: Which orders are late?
tool: list_orders
message: One is late.
state: {'orders': [{'id': 1042, 'status': 'late'}]}
```

An event that breaks a rule of AG-UI stops the run, and the chat shows a sentence that names the rule. An event of a type that ag-ui-kit does not know is left out, and the run goes on.

---

## Items

An **item** is one entry of the chat. Several events make one item: the four events of a tool call change one line from "running" to "done". `ChatSession.items` holds the items:

| Item | Source | What the channel draws |
|---|---|---|
| message | the text events | the text as it arrives, with Markdown formatting |
| reasoning | the reasoning events | one line, which opens to what the agent thought |
| tool | the tool call events | the name and the status of the call, and the card of its result |
| sub-agent | the sub-agent events | a line with its name, which opens to [its work](guides/several-agents.md#show-the-work-of-sub-agents) |
| state | a state snapshot or patch | the card registered for that part of the state |
| activity | an activity event | a card with what the agent reports, an [interface](guides/agent-interfaces.md) that the agent describes, or its [page](guides/agent-pages.md) |
| approval | an interrupt, or a front-end tool that needs one | a card with Approve and Deny, or a form |
| notice | an error, or a run that was stopped | one line of text |

---

## Widgets and Cards

A **widget** is one element that shows or asks for data, such as [`Table`](widgets/data/table.md), [`BarChart`](widgets/charts/bar-chart.md) or [`Input`](widgets/forms/input.md). A **card** is a list of widgets, `Card(widgets=[...])`. Both are Pydantic models without code for a channel, so the web page and the terminal draw the same card.

A **card function** takes data and returns a card. A `ComponentRegistry` holds the card functions, and `web.run` and `terminal.run` take it as `cards`:

| Decorator | The function gets | When it runs |
|---|---|---|
| `@cards.tool("list_orders")` | the result of the tool, and its arguments when it has a second parameter | when the call is done |
| `@cards.state("/orders")` | the part of the state at this JSON Pointer | when that part changes |
| `@cards.activity("progress")` | the content of an activity of this type | when the activity changes |
| `@cards.approval("cancel_order")` | the arguments of the call that waits | when the agent asks |

[Cards and Widgets](guides/cards-and-widgets.md) shows a card function with its result.

Without a card function, the chat shows a tool call as one line, which opens to its arguments and its result as text. A part of the state without one is not shown. A function that returns `None` draws nothing.

A channel can also draw a [component](guides/web-channel.md#draw-a-component) in place of a card, which is an element of NiceGUI or Textual.

---

## State

The **state** is one JSON value that the agent and the interface share. The agent sends it whole as a snapshot, and then each change as a [JSON Patch](https://jsonpatch.com/). ag-ui-kit applies the patches in order, and draws the cards of the parts that changed. The next run sends the state back to the agent. [Shared State](guides/shared-state.md) shows both directions.

---

## Interrupts

An **interrupt** ends a run with a question, such as whether to cancel order 1042. The chat shows it as an [approval](guides/approvals.md) and takes no new message until it is answered. The answer starts the next run, whose field `resume` carries it to the agent.

---

## Threads

Each conversation has a thread id, which every run carries. An agent that keeps its messages finds them by this id. Without a store, each browser tab and each terminal chat has one thread for each agent, in memory. With [a store](guides/conversations.md), the user starts and opens several threads, and two tabs can show the same one.

---

## Channels

A **channel** draws items and reads clicks. The web and the terminal implement one interface, `Channel`, with methods such as `post`, `update` and `stream`. A delivery engine calls them, so a channel holds no logic of the conversation. A program adds a channel by implementing this interface, which the [Python API](api.md#channels) describes.

---

## Text from an Agent Is Not Trusted

A model can repeat text that a stranger wrote, such as the note of a customer on an order. ag-ui-kit draws every such text as text:

- **Web:** HTML in a message or a card is shown as text, and the browser does not run it.
- **Terminal:** control characters are removed, so a text cannot change the title or clear the screen. Square brackets are not read as Textual markup.
- **Links:** only an address that starts with `https://`, `http://` or `mailto:` can be opened. In a web page, it opens in a new tab.
- **Pictures:** a picture in a message appears as a link, because loading it could send data to another server. The image widget of a card takes a web address or the picture itself, and no path of a file.
