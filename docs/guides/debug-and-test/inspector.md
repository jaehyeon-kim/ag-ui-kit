# Inspector

The inspector shows what an agent sends to the chat: the events of each run with their JSON, the tools, the shared state and the tokens. It is a panel of the web page and a screen of the terminal, and is off by default.

**Leave the inspector out of a chat that others use.** It shows everything that the agent sends, such as the results of its tools.

---

## Open the Inspector

`inspector=True` of `web.run`, `web.chat` or `terminal.run` adds it to the chat:

```python title="docs/snippets/inspector/example.py:run" hl_lines="5"
web.run(
    agent,
    title="Shop Assistant",
    suggestions=["Which orders are late?", "Cancel order 1042."],
    inspector=True,
)
```

On the web, a button in the title bar opens a panel at the right side of the chat. In the terminal, F12 opens the inspector. Escape closes both.

=== "Web"

    ![The user asks which orders are late and opens the inspector, which lists the events of the run. The next answer fails, and the panel shows the event after which it stopped](../../assets/moving/inspector-web.gif)

=== "Terminal"

    ![In a terminal, the user asks which orders are late and opens the inspector, which lists the events of the run with the JSON of one below them. The next answer fails, and the inspector names the broken rule](../../assets/moving/inspector-terminal.gif)

| Tab | What it shows |
|---|---|
| Events | the events of one run, with their number and the seconds since its start. A click opens the JSON, and the terminal shows that of the chosen line |
| Tools | the front-end tools, the tools that the agent names in its capabilities, and those it has called |
| State | the shared state now |

- **Runs:** the list at the top chooses between the last 20 runs. An answer has more than one run when the agent calls a front-end tool or a [function of the catalog](../results-and-interfaces/catalog-functions.md), or asks for approval.
- **Pieces of a text:** they stand in one line, with their number behind it.
- **Errors:** a tool result with an `error`, and an event that ends the run with an error, are marked as failed.
- **Size:** the inspector keeps up to 10 MB of events, and leaves out the oldest runs first. Of a single run above 10 MB, it leaves out the later events, and the saved file says how many.

---

## Tokens of a Run

When the agent reports its tokens, the tab Events shows a line for each model of the run, and below it the sum of the conversation:

```text
small-model · Tokens: 1 204 (1 180 in, 24 out)
In this conversation: 1 204 (1 180 in, 24 out)
```

For an agent that reports nothing, both lines say "unknown". A line also names the tokens that came from the cache of the model, were written to it, or were spent on reasoning, when the agent reports them. [Token Usage](../chat-features/web-channel.md#token-usage) shows which frameworks do, and how to read the counts in Python or show them below each answer.

---

## Find the Broken Rule

An event that breaks a rule of AG-UI ends the run, and is the last one in the list. The button with the arrow saves the events of the shown run as a file. In the terminal, the key S writes the file into the current folder. `ag-ui-kit check` reads it:

```bash
ag-ui-kit check events-20261229-143055-2.sse
```

The command names each broken rule and the number of its event, which is the number in the inspector. [Test an Interface](test-an-interface.md) shows its output.

---

<a id="read-the-events-in-python"></a>

## Inspector API

`ChatSession(agent, inspector=True)` keeps the same runs without an interface, for a test or a log:

```python title="docs/snippets/inspector/save.py"
"""Saves the events of a run without an interface."""

import asyncio
from pathlib import Path

from example import agent

from ag_ui_kit import ChatSession


async def main():
    """Ask the agent, and write what it sent."""
    session = ChatSession(agent, inspector=True)
    await session.send("Which orders are late?")
    run = session.inspector.runs[-1]
    Path(run.file_name()).write_text(run.as_stream(), encoding="utf-8")
    print(f"{len(run.events)} events, {run.end}")


if __name__ == "__main__":
    asyncio.run(main())
```

`session.inspector.runs` holds the runs, from the oldest to the newest. Each has these fields and methods:

| Name | What it is |
|---|---|
| `events` | the events, each with `number`, `seconds`, `type`, `about`, `text` (the JSON) and `is_error` |
| `end`, `error` | how the run ended (`"finished"`, `"failed"`, `"stopped"`, or empty while it goes on), and why it failed |
| `usage` | the tokens of the run |
| `number`, `started`, `agent` | the place of the run in the chat, when it began, and the name of the agent when there are several |
| `left_out` | how many events are not kept because of the size |
| `as_stream()` | the events as Server-Sent Events, which `ag-ui-kit check` reads |
| `file_name()` | a name for the file |

---

## Runnable Example

`docs/snippets/inspector/example.py` holds the chat with a scripted agent, whose second answer breaks a rule. `save.py` in the same folder saves the events:

```bash
uv run --all-extras python docs/snippets/inspector/example.py
```

---

## Full Files

??? example "example.py"

    ```python title="docs/snippets/inspector/example.py"
    """A chat with the inspector. The second answer of the agent breaks a rule of AG-UI."""

    from ag_ui.core import TextMessageEndEvent

    from ag_ui_kit import ScriptedAgent, web
    from ag_ui_kit.client.scripted import Step, call_tool, report_usage, say, set_state

    ORDERS = [
        {"id": 1042, "customer": "Ana Souza", "days_late": 5},
        {"id": 1041, "customer": "Oskar Lind", "days_late": 3},
    ]

    agent = ScriptedAgent(
        [
            [
                call_tool("list_orders", {"status": "late"}, result=ORDERS),
                set_state({"orders": ORDERS}),
                say("Two orders are late. Order **1042** has waited longest."),
                report_usage(1180, 24, model="small-model"),
            ],
            # The end of a message that never started
            [Step(lambda _: [TextMessageEndEvent(message_id="answer-2")])],
        ],
        repeat=True,
        delay=0.05,
    )

    if __name__ in {"__main__", "__mp_main__"}:
        web.run(
            agent,
            title="Shop Assistant",
            suggestions=["Which orders are late?", "Cancel order 1042."],
            inspector=True,
        )
    ```

??? example "save.py"

    ```python title="docs/snippets/inspector/save.py"
    """Saves the events of a run without an interface."""

    import asyncio
    from pathlib import Path

    from example import agent

    from ag_ui_kit import ChatSession


    async def main():
        """Ask the agent, and write what it sent."""
        session = ChatSession(agent, inspector=True)
        await session.send("Which orders are late?")
        run = session.inspector.runs[-1]
        Path(run.file_name()).write_text(run.as_stream(), encoding="utf-8")
        print(f"{len(run.events)} events, {run.end}")


    if __name__ == "__main__":
        asyncio.run(main())
    ```
