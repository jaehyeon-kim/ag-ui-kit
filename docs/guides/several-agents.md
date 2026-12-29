# Several Agents

This guide puts the Shop Assistant and an agent for the operations of the shop into one chat. The second one gives parts of its work to sub-agents, whose work the chat shows under their names. It builds on [Connect an Agent](connect-an-agent.md).

## Let the User Choose an Agent

Pass a mapping of names and agents in place of one agent. An agent is an address or an object, as everywhere else:

```python title="docs/snippets/several-agents/example.py:agents" hl_lines="1 8 12"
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

The chat starts with the first one. In the web page, the title bar holds a list of the names. In the terminal, Ctrl+G opens it, and the title shows the open agent.

=== "Web"

    ![The user chooses Operations in the title bar and asks why the shop is slow. Two sub-agents work one after the other, each under its name, before the answer](../assets/moving/several-agents-web.gif)

=== "Terminal"

    ![In a terminal, the user chooses Operations from the list of agents and asks why the shop is slow. Two sub-agents work one after the other, each under its name, before the answer](../assets/moving/several-agents-terminal.gif)

- **Each agent has its own conversation**, with its own messages, shared state and `thread_id`. The chat sends it nothing of the others.
- **A change of agent** is possible whenever no run goes on. An approval that is open stays open until the user comes back.
- **Kept conversations** show the name of their agent in [the list](conversations.md). An opened conversation goes to that agent again, so keep the names when you change the addresses.
- **Cards, front-end tools and suggestions** are the same for all agents. A function for the suggestions can read `session.agent_name`.

## Give Each Agent Its Own Token

The option `headers` goes to every address of the mapping. When the agents have different tokens, or belong to different owners, give each one its own headers with `HttpAgent`:

```python title="docs/snippets/several-agents/headers.py:headers"
agents = {
    "Shop Assistant": HttpAgent(
        "http://127.0.0.1:8000", headers={"Authorization": "Bearer shop-token"}
    ),
    "Operations": HttpAgent(
        "http://127.0.0.1:8001", headers={"Authorization": "Bearer operations-token"}
    ),
}
```

## Show the Work of Sub-Agents

An agent can give a part of its work to another agent. When it says so with the `SUBAGENT_*` events of AG-UI, the chat needs no code. It puts the messages, tool calls, cards and approvals of a sub-agent below a line with its name:

- The line is open while the sub-agent works, waits for the user or has failed.
- It closes when the sub-agent is done. A click opens it again, or Enter in the terminal.
- Two sub-agents that work at the same time have a line each.

The agent has to send these events. This is how to set it up:

| Framework | Set-up |
|---|---|
| LangGraph | `LangGraphAgent(..., subagent_visibility="attributed")`, for a tool that runs an agent with a name |
| Strands | `StrandsAgentConfig(subagent_visibility="attributed")`, for a tool made with `as_tool` |
| Pydantic AI | a tool that sends the events, as in [Shop Operations](../examples/shop-operations.md#show-the-work-of-an-agent) |

Without the set-up, LangGraph and Strands send the tool calls of a sub-agent as those of the agent itself. The integrations of Google ADK 0.15.1, CrewAI 1.1.0 and the OpenAI Agents SDK 0.2.0 do not send the events.

A name such as `model_reader` is shown as "Model reader". `Labels(tools={"model_reader": "Modell"})` gives it other words, as for [a tool](web-channel.md).

## Test with Scripted Sub-Agents

`delegate` lets a [scripted agent](test-an-interface.md) do some of its steps as a sub-agent. It takes the same steps as the agent itself, also another `delegate`:

```python title="docs/snippets/several-agents/example.py:operations"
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

In `session.items`, a sub-agent is an item of the kind `subagent`. The items of its work hold its id in `subagent`.

## Runnable Example

[`docs/snippets/several-agents/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/several-agents/example.py) holds both agents and the chat, and needs no other program:

```bash
uv run --all-extras python docs/snippets/several-agents/example.py web
uv run --all-extras python docs/snippets/several-agents/example.py terminal
```
