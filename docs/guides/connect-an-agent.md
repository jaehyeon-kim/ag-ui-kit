# Connect an Agent

This guide connects a chat to the Shop Assistant at an address that asks for a token. It builds on [Getting Started](../getting-started.md).

## Serve a Pydantic AI Agent

`AGUIAdapter` turns a Pydantic AI agent into an AG-UI endpoint. This one refuses a caller without the token:

```python title="docs/snippets/connect-an-agent/example.py:endpoint"
agent = Agent(FunctionModel(stream_function=answer))


async def run(request):
    """Answer one AG-UI run, for a caller that has the token."""
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return PlainTextResponse("the token is missing or wrong", status_code=401)
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])
```

An agent that asks for approvals keeps the conversation on its side as well. [Shop Assistant](../examples/shop-assistant.md#keep-the-conversation) shows the line that does it.

## Open a Chat with Its Address

The chat sends `headers` with every request. `context` gives the agent facts that the user did not type, as a description and a value:

```python title="docs/snippets/connect-an-agent/example.py:options"
options = {
    "title": "Shop Assistant",
    "headers": {"Authorization": f"Bearer {TOKEN}"},
    "context": {"The shop": "Main Street, open from 9 to 5"},
}
```

In a web page:

```python title="docs/snippets/connect-an-agent/example.py:web"
from ag_ui_kit import web

web.run("http://127.0.0.1:8000", **options)
```

In a terminal:

```python title="docs/snippets/connect-an-agent/example.py:terminal"
from ag_ui_kit import terminal

terminal.run("http://127.0.0.1:8000", **options)
```

Without the right token, the chat shows the agent's own words:

```text
 Which orders are late?

the agent at http://127.0.0.1:8000 refused the run with status 401: the
token is missing or wrong
```

## Connect Another Framework

ag-ui-kit needs only an address that speaks AG-UI. The [AG-UI documentation](https://docs.ag-ui.com/integrations) lists the frameworks that serve it, such as LangGraph, CrewAI and Strands, with the set-up of each. The chat stays the same.

`ag-ui-kit check` tests whether an agent's answer follows the rules of AG-UI. [Test an Interface](test-an-interface.md#find-the-event-that-breaks-a-rule) shows how.

## Give the Agent as an Object

`HttpAgent` holds the settings that the options of a chat do not have, such as an address that answers with the agent's capabilities. `web.run` and `terminal.run` take it in place of the address:

```python title="docs/snippets/connect-an-agent/http_agent.py:agent"
agent = HttpAgent(
    "http://127.0.0.1:8000",
    headers={"Authorization": "Bearer shop-token"},
    capabilities_url="http://127.0.0.1:8000/capabilities",
)

if __name__ == "__main__":
    terminal.run(agent)
```

The chat then has the name that the agent gives as its title.

## Runnable Example

[`docs/snippets/connect-an-agent/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/connect-an-agent/example.py) holds the agent and the chat. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python docs/snippets/connect-an-agent/example.py agent
```

```bash
uv run --all-extras python docs/snippets/connect-an-agent/example.py web
uv run --all-extras python docs/snippets/connect-an-agent/example.py terminal
```

A message such as "Which orders are late?" gets this answer:

```text
 Which orders are late?

Orders 1041, 1042 and 1044 are late.
```
