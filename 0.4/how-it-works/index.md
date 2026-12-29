# How It Works

A user asks the Shop Assistant which orders are late. This page follows that message to the agent and its answer back to the screen.

## Runs and Events

A **run** is one request to the agent and the stream of its answer. ag-ui-kit posts the conversation, the shared state and the front-end tools to the agent's address. The agent answers with **events**, one at a time, as Server-Sent Events over HTTP.

This file sends one message to a scripted agent, prints the type of each event, then prints the items that a channel draws:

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

Several events make one item. The four events of a tool call, for example, change one line of the chat from "running" to "done".

## Items

An **item** is one entry of the chat. A `ChatSession` creates the items and changes them in place:

| Item      | It comes from                                    | What the channel draws                                                                                                                                                                                                              |
| --------- | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| message   | the text events                                  | the text as it arrives, with Markdown formatting                                                                                                                                                                                    |
| reasoning | the reasoning events                             | one line, which opens to what the agent thought                                                                                                                                                                                     |
| tool      | the tool call events                             | the name and the status of the call, and the card of its result                                                                                                                                                                     |
| sub-agent | the sub-agent events                             | a line with its name, which opens to [its work](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/#show-the-work-of-sub-agents)                                                                                            |
| state     | a state snapshot or patch                        | the card registered for that part of the state                                                                                                                                                                                      |
| activity  | an activity event                                | a card with what the agent reports, an [interface](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md) that the agent describes, or its [page](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/index.md) |
| approval  | an interrupt, or a front-end tool that needs one | a card with Approve and Deny, or a form                                                                                                                                                                                             |
| notice    | an error, or a run that was stopped              | one line of text                                                                                                                                                                                                                    |

An event of a type that ag-ui-kit does not know is left out, and the run goes on.

## Cards

A card is a list of [widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md), such as a header and a table. A function of yours takes the result of a tool and returns the card. Both channels draw the same card. When a card is not enough, a channel can draw a [component](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#draw-a-component) of its own toolkit in its place.

## State

The agent and the interface share one JSON value, the **state**. The agent sends it whole as a snapshot, then sends each change as a [JSON Patch](https://jsonpatch.com/). ag-ui-kit applies the patches in order, and draws the cards of the parts that changed. The next run takes the state back to the agent.

## Interrupts

A run can end with a question in place of an answer, such as "may I cancel order 1042?". AG-UI calls it an **interrupt**. The chat then waits, and takes no new message. The user's answer starts the next run, whose `resume` field carries it to the agent.

## Threads

Each chat has a thread id, which every run of the conversation carries. An agent that keeps its messages finds them by this id. Each browser tab has a thread of its own, and a terminal chat has one until it closes. The interface keeps the conversation in memory, or in [a file](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md), from which the user can open it again.

## Channels

A channel draws items and reads clicks. Web and terminal implement one interface, `Channel`, with methods such as `post`, `update` and `stream`. A delivery engine calls them, so a channel holds no logic of the conversation. A program can add a channel by implementing the same interface, which the [Python API](https://jaehyeon.me/ag-ui-kit/latest/api/#channels) describes.

## Text from an Agent Is Not Trusted

A model can repeat text that a stranger wrote, such as a customer's note on an order. ag-ui-kit draws every such text as text:

- **Web:** a browser does not read HTML in a message or a card. The page shows it as text.
- **Terminal:** control characters are removed, so a text cannot change the title or clear the screen. Square brackets are not read as Textual markup.
- **Links:** only an address can be opened that starts with `https://`, `http://` or `mailto:`. In a web page, it opens in a tab of its own.
- **Pictures:** a picture in a message appears as a link, because loading it could send data to another server. The image widget of a card takes a web address or the picture itself, and no path of a file.

An event that breaks a rule of AG-UI stops the run, and the chat shows a sentence that names the rule.
