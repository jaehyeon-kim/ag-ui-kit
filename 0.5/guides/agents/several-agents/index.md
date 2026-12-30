# Several Agents

A chat takes a mapping of names and agents in place of one agent, and the user chooses which of them to talk to. Separately from that, a chat shows the work of sub-agents, which an agent gives a part of its task, under their names. Both work in `web.run`, `web.chat` and `terminal.run`, and need no extra of their own.

______________________________________________________________________

## Choose an Agent

Each value of the mapping is the address of an AG-UI endpoint, or an agent object such as `HttpAgent`:

```python
agents = {"Shop Assistant": shop, "Operations": operations}
options = {"suggestions": ["Which orders are late?", "Why is the shop slow?"]}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agents, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agents, **options)
```

The chat starts with the first agent. On the web, the title bar holds a list of the names. In the terminal, Ctrl+G opens the list, and the title shows the open agent.

- **Conversations:** each agent has its own messages, shared state and `thread_id`. The chat sends an agent nothing of the others.
- **Change of agent:** it is possible at any time. The agent before works on, and an open approval stays open until the user comes back.
- **Kept conversations:** [the list](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md) shows the name of the agent. An opened conversation goes to the agent of that name. When the mapping does not have the name any more, opening it gives an error, so keep the names when an address changes.
- **Other options:** cards, front-end tools and suggestions are the same for all agents. A function for the suggestions can read `session.agent_name`.

______________________________________________________________________

## Headers for Each Agent

The option `headers` goes to every address of the mapping. `HttpAgent` gives one agent separate headers, for example when the agents have different tokens or owners:

```python
agents = {
    "Shop Assistant": HttpAgent(
        "http://127.0.0.1:8000", headers={"Authorization": "Bearer shop-token"}
    ),
    "Operations": HttpAgent(
        "http://127.0.0.1:8001", headers={"Authorization": "Bearer operations-token"}
    ),
}
```

______________________________________________________________________

## Show the Work of Sub-Agents

An agent reports the work of a sub-agent with the `SUBAGENT_*` events of AG-UI. The chat needs no option for them. It puts the messages, tool calls, cards and approvals of a sub-agent below a line with its name:

| State of the sub-agent                   | Line                                               |
| ---------------------------------------- | -------------------------------------------------- |
| works, waits for the user, or has failed | open                                               |
| done                                     | closed. A click opens it, or Enter in the terminal |

Two sub-agents that work at the same time have a line each.

The framework of the agent has to send these events:

| Framework                                                | Set-up                                                                                                                                     |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| LangGraph                                                | `LangGraphAgent(..., subagent_visibility="attributed")`, for a tool that runs an agent with a name                                         |
| Strands                                                  | `StrandsAgentConfig(subagent_visibility="attributed")`, for a tool made with `as_tool`                                                     |
| Pydantic AI                                              | a tool that sends the events, as in [Warehouse Operations](https://jaehyeon.me/ag-ui-kit/latest/examples/warehouse-operations/#two-agents) |
| Google ADK 0.15.1, CrewAI 1.1.0, OpenAI Agents SDK 0.2.0 | not possible, because their AG-UI integrations do not send the events                                                                      |

Without the set-up, LangGraph and Strands send the tool calls of a sub-agent as those of the agent itself.

A name such as `model_reader` is shown as "Model reader". `Labels(tools={"model_reader": "Modell"})` sets another text, as for [a tool](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#answers-and-texts).

______________________________________________________________________

## Test with Scripted Sub-Agents

`delegate` of `ag_ui_kit.client.scripted` lets a [scripted agent](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/index.md) do some of its steps as a sub-agent:

```python
services = delegate(
    "Services",
    [
        call_tool("read_status", {"service": "payments"}, result="slow since 10:12"),
        say("The payments service has been slow since 10:12."),
    ],
    description="Reads the state of the services",
)
simulation = delegate(
    "Simulation",
    [
        call_tool("run_model", {"servers": 3}, result={"queue": 0}),
        say("With a third server, the queue is gone after five minutes."),
    ],
    description="Runs the model of the shop",
)
answer = say("**Payments** is slow. A third server clears the queue in five minutes.")
operations = ScriptedAgent([[services, simulation, answer]], repeat=True, delay=0.05)
```

| Argument      | Default | What it does                                                                          |
| ------------- | ------- | ------------------------------------------------------------------------------------- |
| `name`        |         | name of the sub-agent                                                                 |
| `steps`       |         | one step or several, as a scripted agent takes them. They can hold another `delegate` |
| `description` | `""`    | what the sub-agent is for                                                             |
| `error`       | `""`    | makes the sub-agent fail after its steps, with this text                              |
| `subagent_id` | `""`    | the id. With the id of a sub-agent that waits for an approval, that one goes on       |

In `session.items`, a sub-agent is an item of the kind `subagent`. The items of its work hold its id in `subagent`.

______________________________________________________________________

## Runnable Example

`docs/snippets/several-agents/example.py` holds both agents and the chat, and needs no other program:

```bash
uv run --all-extras python docs/snippets/several-agents/example.py web
uv run --all-extras python docs/snippets/several-agents/example.py terminal
```

______________________________________________________________________

## Full Files

example.py

```python
"""Lets the user choose between two agents, of which one gives work to sub-agents.

Run it with `web` or `terminal`.
"""

import sys

from ag_ui_kit import ScriptedAgent
from ag_ui_kit.client.scripted import call_tool, delegate, say

shop = ScriptedAgent([say("Orders **1041** and **1042** are late.")], repeat=True)

services = delegate(
    "Services",
    [
        call_tool("read_status", {"service": "payments"}, result="slow since 10:12"),
        say("The payments service has been slow since 10:12."),
    ],
    description="Reads the state of the services",
)
simulation = delegate(
    "Simulation",
    [
        call_tool("run_model", {"servers": 3}, result={"queue": 0}),
        say("With a third server, the queue is gone after five minutes."),
    ],
    description="Runs the model of the shop",
)
answer = say("**Payments** is slow. A third server clears the queue in five minutes.")
operations = ScriptedAgent([[services, simulation, answer]], repeat=True, delay=0.05)

agents = {"Shop Assistant": shop, "Operations": operations}
options = {"suggestions": ["Which orders are late?", "Why is the shop slow?"]}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run(agents, **options)
    else:
        from ag_ui_kit import terminal

        terminal.run(agents, **options)
```

headers.py

```python
"""Gives each agent of a chat the token that belongs to it."""

from ag_ui_kit import HttpAgent, web

agents = {
    "Shop Assistant": HttpAgent(
        "http://127.0.0.1:8000", headers={"Authorization": "Bearer shop-token"}
    ),
    "Operations": HttpAgent(
        "http://127.0.0.1:8001", headers={"Authorization": "Bearer operations-token"}
    ),
}

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agents)
```
