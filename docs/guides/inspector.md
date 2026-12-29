# Inspector

The inspector shows what an agent sends while you build it: every event, its tools and the shared state. This guide finds the event that breaks an answer.

## Open the Inspector

It is off until you ask for it:

```python title="docs/snippets/inspector/example.py:run" hl_lines="5"
web.run(
    agent,
    title="Shop Assistant",
    suggestions=["Which orders are late?", "Cancel order 1042."],
    inspector=True,
)
```

A button in the title bar then opens a panel at the right side of the chat. `terminal.run` takes the same option, and F12 opens the inspector there. Escape closes both.

=== "Web"

    ![The user asks which orders are late and opens the inspector, which lists the events of the run. The next answer fails, and the panel shows the event after which it stopped](../assets/moving/inspector-web.gif)

=== "Terminal"

    ![In a terminal, the user asks which orders are late and opens the inspector, which lists the events of the run with the JSON of one below them. The next answer fails, and the inspector names the broken rule](../assets/moving/inspector-terminal.gif)

| Tab | What it shows |
|---|---|
| Events | the events of one run, with their number and the seconds since its start; a click opens the JSON, and the terminal shows that of the chosen line |
| Tools | the front-end tools, the tools that the agent names in its capabilities, and those it has called |
| State | the shared state now |

The pieces of one text stand in one line, with their number behind it. The list at the top chooses between the last 20 runs. An answer needs more than one run when the agent calls a front-end tool or asks for approval.

The inspector shows everything that the agent sends, such as the results of its tools. Leave it out of a chat that others use.

## Find the Broken Rule

An event that breaks a rule of AG-UI ends the run, and it is the last one in the list. The button with the arrow saves the events of the shown run as a file, which `ag-ui-kit check` reads. In the terminal, the key S writes the file into the folder where the chat was started:

```bash
ag-ui-kit check events-20261229-143055-2.sse
```

The command names each broken rule and the number of its event, which is the number in the inspector. [Test an Interface](test-an-interface.md) shows what it prints.

## Read the Events in Python

A `ChatSession` with `inspector=True` keeps the same runs, for a test or for a log of your own:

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

It keeps up to 10 MB of events, and leaves out the oldest runs first.

## Runnable Example

[`docs/snippets/inspector/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/inspector/example.py) holds the chat with a scripted agent, whose second answer breaks a rule:

```bash
uv run --all-extras python docs/snippets/inspector/example.py
```
