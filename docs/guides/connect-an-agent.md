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

An agent that asks for approvals keeps the conversation on its side as well. [Shop Assistant](../examples/shop-assistant.md#keep-the-conversations) shows the line that does it.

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
┃ Which orders are late?

! the agent at http://127.0.0.1:8000 refused the run with status 401:
the token is missing or wrong

    Try again
```

## Connect Another Framework

ag-ui-kit needs only an address that speaks AG-UI, so the chat stays the same for every framework. Each tab holds the shortest agent of one. Save it as `agent.py`, set the key of the model's provider, and start it with `uvicorn agent:app`:

=== "LangGraph"

    ```bash
    pip install "ag-ui-langgraph[fastapi]" langchain langchain-openai uvicorn
    ```

    ```python title="docs/snippets/connect-an-agent/langgraph_agent.py:agent"
    import json

    from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
    from fastapi import FastAPI
    from langchain.agents import create_agent
    from langgraph.checkpoint.memory import MemorySaver


    def list_orders(status: str) -> str:
        """List the orders with one status, such as late."""
        return json.dumps([{"id": 1041, "status": status}])


    graph = create_agent("openai:gpt-5", tools=[list_orders], checkpointer=MemorySaver())
    agent = LangGraphAgent(name="shop", graph=graph, emit_interrupt_outcome=True)
    app = FastAPI()
    add_langgraph_fastapi_endpoint(app, agent, "/")
    ```

=== "CrewAI"

    ```bash
    pip install ag-ui-crewai "crewai==1.15.23" uvicorn
    ```

    ```python title="docs/snippets/connect-an-agent/crewai_agent.py:agent"
    from ag_ui_crewai import (
        CopilotKitState,
        add_crewai_flow_fastapi_endpoint,
        copilotkit_stream,
    )
    from crewai.flow.flow import Flow, start
    from fastapi import FastAPI
    from litellm import acompletion


    class ShopFlow(Flow[CopilotKitState]):
        """Answers the last message."""

        @start()
        async def chat(self) -> None:
            """Ask the model, and stream its answer."""
            response = await copilotkit_stream(
                await acompletion(
                    model="openai/gpt-5", messages=self.state.messages, stream=True
                )
            )
            self.state.messages.append(response.choices[0].message)


    app = FastAPI()
    add_crewai_flow_fastapi_endpoint(app, ShopFlow(), "/", emit_interrupt_outcome=True)
    ```

=== "Google ADK"

    ```bash
    pip install ag-ui-adk uvicorn
    ```

    ```python title="docs/snippets/connect-an-agent/adk_agent.py:agent"
    from ag_ui_adk import ADKAgent, AGUIToolset, add_adk_fastapi_endpoint
    from fastapi import FastAPI
    from google.adk.agents import LlmAgent
    from google.adk.apps import App, ResumabilityConfig


    def list_orders(status: str) -> dict:
        """List the orders with one status, such as late."""
        return {"orders": [{"id": 1041, "status": status}]}


    shop = LlmAgent(
        name="shop",
        model="gemini-3.5-flash",
        tools=[list_orders, AGUIToolset()],  # AGUIToolset adds the front-end tools
    )
    resumable = ResumabilityConfig(is_resumable=True)
    agent = ADKAgent.from_app(
        App(name="shop", root_agent=shop, resumability_config=resumable),
        user_id="staff",
        emit_interrupt_outcome=True,
    )
    app = FastAPI()
    add_adk_fastapi_endpoint(app, agent, path="/")
    ```

=== "Strands"

    ```bash
    pip install ag-ui-strands "strands-agents[openai]" uvicorn
    ```

    ```python title="docs/snippets/connect-an-agent/strands_agent.py:agent"
    import json

    from ag_ui_strands import StrandsAgent, create_strands_app
    from strands import Agent, tool
    from strands.models.openai import OpenAIModel


    @tool
    def list_orders(status: str) -> str:
        """List the orders with one status, such as late."""
        return json.dumps([{"id": 1041, "status": status}])


    agent = Agent(model=OpenAIModel(model_id="gpt-5"), tools=[list_orders])
    app = create_strands_app(StrandsAgent(agent, name="shop"), "/")
    ```

=== "OpenAI Agents SDK"

    ```bash
    pip install ag-ui-openai-agents uvicorn
    ```

    ```python title="docs/snippets/connect-an-agent/openai_agents_agent.py:agent"
    import json

    from ag_ui_openai_agents import OpenAIAgentsAgent, add_openai_agents_fastapi_endpoint
    from agents import Agent, function_tool
    from fastapi import FastAPI


    @function_tool
    def list_orders(status: str) -> str:
        """List the orders with one status, such as late."""
        return json.dumps([{"id": 1041, "status": status}])


    agent = Agent(name="shop", model="gpt-5", tools=[list_orders])
    app = FastAPI()
    add_openai_agents_fastapi_endpoint(app, OpenAIAgentsAgent(agent), "/")
    ```

Install CrewAI in an environment of its own, because its integration and `ag-ui-kit[web]` need different versions of FastAPI. CrewAI 1.15.56 ends each run with an error, and 1.15.23 does not.

A test of ag-ui-kit runs an agent of each framework, with a scripted model. In all of them it saw streamed text, a tool result as a card, reasoning, a front-end tool, shared state, and an approval that was granted and one that was denied. This table shows what sets up the last three in the agent:

| Framework | Front-end tools | Shared state | Approvals |
|---|---|---|---|
| Pydantic AI | No set-up | `StateDeps` | `requires_approval=True` |
| LangGraph | `state["tools"]`, given to the model | The state of the graph | `interrupt()` in the tool |
| CrewAI | `state.copilotkit.actions`, given to the model | `copilotkit_emit_state` | `@human_feedback` with `agui_feedback_provider` |
| Google ADK | `AGUIToolset()` | `tool_context.state` | `require_confirmation=True` |
| Strands | No set-up | `state_from_result` | `interrupt_on_call=True` |
| OpenAI Agents SDK | No set-up | `shared_state()` | `needs_approval=True` |

LangGraph, CrewAI and Google ADK send the question of an approval only with `emit_interrupt_outcome=True`. A CrewAI flow also sends the result of each tool, with `copilotkit_emit_tool_result`. Reasoning appears when the model sends it. The [agents of the test](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/tests/docs/frameworks) use every feature of the table. [Several Agents](several-agents.md#show-the-work-of-sub-agents) lists the set-up for sub-agents.

The [AG-UI documentation](https://docs.ag-ui.com/integrations) lists more frameworks. `ag-ui-kit check` tests whether an agent's answer follows the rules of AG-UI. [Test an Interface](test-an-interface.md#find-the-event-that-breaks-a-rule) shows how.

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
┃ Which orders are late?

  Orders 1041, 1042 and 1044 are late.
```
