# How It Works

ag-ui-kit is a client of [AG-UI](https://docs.ag-ui.com/), the protocol between an agent and its interface. `ag_ui_kit.client` sends each message to the agent and reads the events of the answer. `ag_ui_kit.channels` passes the result to a channel, and `ag_ui_kit.web` or `ag_ui_kit.terminal` draws it.

| Part                                  | What it does                                                                                                |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Agent                                 | any AG-UI endpoint, in the same program or on another computer                                              |
| `ag_ui_kit.client`                    | checks the events, and keeps the messages, the state and the approvals of a conversation in a `ChatSession` |
| Widgets                               | show a tool result or the state as a table, a chart or a form                                               |
| `ag_ui_kit.channels`                  | posts each item once, and updates it in place                                                               |
| `ag_ui_kit.web`, `ag_ui_kit.terminal` | draw the items in a NiceGUI page or a Textual app                                                           |

______________________________________________________________________

## Runs and Events

A **run** is one request to the agent and the stream of its answer. The request holds the conversation, the shared state and the front-end tools. The answer is a sequence of **events**, sent as Server-Sent Events over HTTP.

This file sends one message to a scripted agent. It prints the type of each event, and then the items that a channel draws:

```python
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

______________________________________________________________________

## Items

An **item** is one entry of the chat. Several events make one item: the four events of a tool call change one line from "running" to "done". `ChatSession.items` holds the items:

| Item      | Source                                           | What the channel draws                                                                                                                                                                                                                                                            |
| --------- | ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| message   | the text events                                  | the text as it arrives, with Markdown formatting                                                                                                                                                                                                                                  |
| reasoning | the reasoning events                             | one line, which opens to what the agent thought                                                                                                                                                                                                                                   |
| tool      | the tool call events                             | the name and the status of the call, and the card of its result                                                                                                                                                                                                                   |
| sub-agent | the sub-agent events                             | a line with its name, which opens to [its work](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/#show-the-work-of-sub-agents)                                                                                                                                   |
| state     | a state snapshot or patch                        | the card registered for that part of the state                                                                                                                                                                                                                                    |
| activity  | an activity event                                | a card with what the agent reports, an [interface](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md) that the agent describes, or its [page](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/index.md) |
| approval  | an interrupt, or a front-end tool that needs one | a card with Approve and Deny, or a form                                                                                                                                                                                                                                           |
| notice    | an error, or a run that was stopped              | one line of text                                                                                                                                                                                                                                                                  |

______________________________________________________________________

## Widgets and Cards

A **widget** is one element that shows or asks for data, such as [`Table`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/data/table/index.md), [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/charts/bar-chart/index.md) or [`Input`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/forms/input/index.md). A **card** is a list of widgets, `Card(widgets=[...])`. Both are Pydantic models without code for a channel, so the web page and the terminal draw the same card.

A **card function** takes data and returns a card. A `ComponentRegistry` holds the card functions, and `web.run` and `terminal.run` take it as `cards`:

| Decorator                         | The function gets                                                        | When it runs              |
| --------------------------------- | ------------------------------------------------------------------------ | ------------------------- |
| `@cards.tool("list_orders")`      | the result of the tool, and its arguments when it has a second parameter | when the call is done     |
| `@cards.state("/orders")`         | the part of the state at this JSON Pointer                               | when that part changes    |
| `@cards.activity("progress")`     | the content of an activity of this type                                  | when the activity changes |
| `@cards.approval("cancel_order")` | the arguments of the call that waits                                     | when the agent asks       |

[Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) shows a card function with its result.

Without a card function, the chat shows a tool call as one line, which opens to its arguments and its result as text. A part of the state without one is not shown. A function that returns `None` draws nothing.

A channel can also draw a [component](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#draw-a-component) in place of a card, which is an element of NiceGUI or Textual.

______________________________________________________________________

## State

The **state** is one JSON value that the agent and the interface share. The agent sends it whole as a snapshot, and then each change as a [JSON Patch](https://jsonpatch.com/). ag-ui-kit applies the patches in order, and draws the cards of the parts that changed. The next run sends the state back to the agent. [Shared State](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md) shows both directions.

______________________________________________________________________

## Interrupts

An **interrupt** ends a run with a question, such as whether to cancel order 1042. The chat shows it as an [approval](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md) and takes no new message until it is answered. The answer starts the next run, whose field `resume` carries it to the agent.

______________________________________________________________________

## Threads

Each conversation has a thread id, which every run carries. An agent that keeps its messages finds them by this id. Without a store, each browser tab and each terminal chat has one thread for each agent, in memory. With [a store](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md), the user starts and opens several threads, and two tabs can show the same one.

______________________________________________________________________

## Channels

A **channel** draws items and reads clicks. The web and the terminal implement one interface, `Channel`, with methods such as `post`, `update` and `stream`. A delivery engine calls them, so a channel holds no logic of the conversation. A program adds a channel by implementing this interface, which the [Python API](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/index.md) describes.

______________________________________________________________________

## Text from an Agent Is Not Trusted

A model can repeat text that a stranger wrote, such as the note of a customer on an order. ag-ui-kit draws every such text as text:

- **Web:** HTML in a message or a card is shown as text, and the browser does not run it.
- **Terminal:** control characters are removed, so a text cannot change the title or clear the screen. Square brackets are not read as Textual markup.
- **Links:** only an address that starts with `https://`, `http://` or `mailto:` can be opened. In a web page, it opens in a new tab.
- **Pictures:** a picture in a message appears as a link, because loading it could send data to another server. The image widget of a card takes a web address or the picture itself, and no path of a file.

______________________________________________________________________

## Full Files

Full files

```python
"""Prints the events of one run, and the items that a channel draws from them."""

import asyncio

from ag_ui_kit import ChatSession, ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, say, set_state

ORDERS = [{"id": 1042, "status": "late"}]


class PrintingAgent(ScriptedAgent):
    """A scripted agent that prints the type of each event."""

    async def run(self, run_input):
        """Pass the events on."""
        async for event in super().run(run_input):
            print(event.type.value)
            yield event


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


if __name__ == "__main__":
    asyncio.run(main())
```
