# Connect an Agent

A chat takes the address of any agent that speaks [AG-UI](https://docs.ag-ui.com/), whatever framework the agent is written with. This guide serves an agent, opens a chat with its address, and sends headers, tokens and context with each request. It builds on [First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/index.md).

______________________________________________________________________

## Serve a Pydantic AI Agent

`AGUIAdapter` of Pydantic AI turns an agent into an AG-UI endpoint, which is one POST route. This endpoint refuses a request without the token:

```python
agent = Agent(FunctionModel(stream_function=answer))


async def run(request):
    """Answer one AG-UI run, for a caller that has the token."""
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return PlainTextResponse("the token is missing or wrong", status_code=401)
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])
```

An agent that asks for approvals also keeps the conversation on its side, with a [conversation store of Pydantic AI](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/#tools-that-ask-first).

______________________________________________________________________

## Open a Chat

`web.run`, `web.chat`, `terminal.run` and `ChatSession` take the address as their first argument, and these options for the requests:

| Option            | Type                                     | Default | What it does                                                                                                                                   |
| ----------------- | ---------------------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `title`           | text                                     | `None`  | the title of the chat. Without it, the chat has the name that the capabilities of the agent give, or "Chat"                                    |
| `headers`         | mapping, or a [function](#renew-a-token) | `None`  | headers of every request to an address. An agent given as an object has its own                                                                |
| `context`         | mapping                                  | `None`  | facts for the agent, as a description and a value. A value can be a function without arguments, sync or async, which is called before each run |
| `forwarded_props` | mapping                                  | `None`  | values that the agent gets with each run, in the AG-UI field of the same name. The user does not see them                                      |

```python
options = {
    "title": "Shop Assistant",
    "headers": {"Authorization": f"Bearer {TOKEN}"},
    "context": {"The shop": "Main Street, open from 9 to 5"},
}
```

```python
from ag_ui_kit import web

web.run("http://127.0.0.1:8000", **options)
```

```python
from ag_ui_kit import terminal

terminal.run("http://127.0.0.1:8000", **options)
```

No error in the chat shows a secret from the headers, also when the agent repeats it in the error. The chat does not change the answers of the agent, so a secret in an answer is shown. A secret is the value of a header such as `Authorization`, `Cookie` or `X-Api-Key`, or a value that looks generated.

______________________________________________________________________

## Renew a Token

`headers` also takes a function of the session, sync or async. The chat calls it before each request, so a token can be renewed before it runs out. `session.user` is the name given as [`user`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#separate-the-users), so each user of a web page can have a token of their own:

```python
async def headers(session):
    """Return the headers of the next request, with a token of the session's user."""
    token = TOKENS.get(session.user)
    if token is None or token["ends"] < time.time() + 30:
        token = TOKENS[session.user] = await fetch_token(session.user)
    return {"Authorization": f"Bearer {token['text']}"}


options = {"title": "Shop Assistant", "headers": headers}
```

When the function raises an error, or returns a value that is no text, the run fails before a request is sent. The chat shows the type of the error and not its text, because the text can hold the token. `renewed_token.py` is the complete file.

______________________________________________________________________

## Settings of HttpAgent

`HttpAgent` is an agent behind an address, as an object. A chat takes it in place of the address. It has the settings that a chat has no option for, and a [mapping of several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md) can give each one its own headers:

```python
agent = HttpAgent(
    "http://127.0.0.1:8000",
    headers={"Authorization": "Bearer shop-token"},
    capabilities_url="http://127.0.0.1:8000/capabilities",
)

if __name__ == "__main__":
    terminal.run(agent)
```

| Argument           | Type                | Default  | What it does                                                                                                                |
| ------------------ | ------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------- |
| `url`              | text                | required | the address of the endpoint, with `http://` or `https://`                                                                   |
| `headers`          | mapping or function | `None`   | as the option of a chat, but the function takes no arguments                                                                |
| `capabilities`     | `AgentCapabilities` | `None`   | what the agent supports, when the application knows it                                                                      |
| `capabilities_url` | text                | `None`   | an address that answers with the capabilities as JSON                                                                       |
| `transport`        | httpx transport     | `None`   | reaches an application without a network in a test, as `httpx.ASGITransport(app)`                                           |
| `warn`             | function            | `None`   | takes a sentence for each part of a stream that is left out. Without it, the sentence goes to the logger `ag_ui_kit.client` |

From the capabilities, a chat takes its title, the types of files that the agent reads, and whether the agent takes front-end tools. When the address of the capabilities does not answer within 5 seconds, the chat works without them.

______________________________________________________________________

## Other Frameworks

Each tab holds a small agent of one framework with its AG-UI integration. Save it as `agent.py`, set the key of the model's provider, and start it with `uvicorn agent:app`:

```bash
uv pip install "ag-ui-langgraph[fastapi]" langchain langchain-openai uvicorn
```

```bash
pip install "ag-ui-langgraph[fastapi]" langchain langchain-openai uvicorn
```

```python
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

```bash
uv pip install ag-ui-crewai "crewai==1.15.23" uvicorn
```

```bash
pip install ag-ui-crewai "crewai==1.15.23" uvicorn
```

```python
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

```bash
uv pip install ag-ui-adk uvicorn
```

```bash
pip install ag-ui-adk uvicorn
```

```python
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

```bash
uv pip install ag-ui-strands "strands-agents[openai]" uvicorn
```

```bash
pip install ag-ui-strands "strands-agents[openai]" uvicorn
```

```python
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

```bash
uv pip install ag-ui-openai-agents uvicorn
```

```bash
pip install ag-ui-openai-agents uvicorn
```

```python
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

CrewAI needs an environment of its own, because its integration and `ag-ui-kit[web]` need different versions of FastAPI. Keep CrewAI at 1.15.23, because 1.15.56 ends each run with an error.

The [AG-UI documentation](https://docs.ag-ui.com/integrations) lists more frameworks.

### Features to Switch On

Text, tool results, reasoning, front-end tools, shared state and approvals work with all six frameworks. The last three of these need a setting in most agents:

| Framework         | Front-end tools                                | Shared state            | Approvals                                       |
| ----------------- | ---------------------------------------------- | ----------------------- | ----------------------------------------------- |
| Pydantic AI       | No setting                                     | `StateDeps`             | `requires_approval=True`                        |
| LangGraph         | `state["tools"]`, given to the model           | The state of the graph  | `interrupt()` in the tool                       |
| CrewAI            | `state.copilotkit.actions`, given to the model | `copilotkit_emit_state` | `@human_feedback` with `agui_feedback_provider` |
| Google ADK        | `AGUIToolset()`                                | `tool_context.state`    | `require_confirmation=True`                     |
| Strands           | No setting                                     | `state_from_result`     | `interrupt_on_call=True`                        |
| OpenAI Agents SDK | No setting                                     | `shared_state()`        | `needs_approval=True`                           |

- **Approvals:** LangGraph, CrewAI and Google ADK send the question only with `emit_interrupt_outcome=True`.
- **Tool results:** a CrewAI flow sends the result of a tool with `copilotkit_emit_tool_result`.
- **Reasoning:** it appears when the model sends it.
- **Sub-agents:** [Several Agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/#show-the-work-of-sub-agents) lists their settings.

[`tests/docs/frameworks`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.5.0/tests/docs/frameworks) in the repository holds an agent of each framework with every feature of the table.

### Tokens, Failed Tools and Forwarded Values

The chat shows the [number of tokens](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage) and marks a [failed tool call](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/#failed-tool-calls) only when the agent sends them. The last column says where the agent reads `forwarded_props`:

| Framework         | Sends the tokens                                | Marks a failed tool                  | Reads `forwarded_props` from                                         |
| ----------------- | ----------------------------------------------- | ------------------------------------ | -------------------------------------------------------------------- |
| Pydantic AI       | With `include_usage=True` in `dispatch_request` | Yes                                  | `AGUIAdapter.run_input` in the endpoint                              |
| LangGraph         | Yes                                             | A tool message with `status="error"` | The state, for a key that the input schema of the graph declares     |
| CrewAI            | No                                              | A failed MCP tool                    | A field of the flow state                                            |
| Google ADK        | No                                              | No                                   | `extract_state_from_request` of the endpoint                         |
| Strands           | Yes                                             | No                                   | Functions of `StrandsAgentConfig`, such as `template_tools_provider` |
| OpenAI Agents SDK | Yes                                             | No                                   | `forwarded_props` of the run input, in an endpoint written by hand   |

LangGraph and CrewAI turn the keys of `forwarded_props` into snake case. A tool that raises an error ends the whole run in LangGraph, Google ADK and CrewAI.

______________________________________________________________________

## Errors

An error stands below the message of the user, with a button to try again. Without the right token, the chat shows the words of the agent:

```
┃ Which orders are late?

! the agent at http://127.0.0.1:8000 refused the run with status 401:
the token is missing or wrong

    Try again
```

| Message                           | Cause                                                                                                                                 |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `cannot reach the agent at ...`   | nothing listens at the address, or the name is unknown                                                                                |
| `did not answer in time`          | no connection within 10 seconds, or no event for 10 minutes during a run                                                              |
| `refused the run with status ...` | the endpoint answered with another status than 200. 404 and 405 are a wrong path, and 422 is an endpoint that does not take AG-UI 1.0 |
| `moved to ...`                    | the endpoint answered with a redirect, which the chat does not follow                                                                 |
| `broke before the run ended`      | the connection closed during an answer                                                                                                |

An answer that breaks a rule of AG-UI stops the run with the rule. [`ag-ui-kit check`](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/#check-a-stream) lists every broken rule of a saved answer.

______________________________________________________________________

## Runnable Example

`docs/snippets/connect-an-agent/example.py` holds the agent and the chat. Start the agent, then open the chat in a second terminal:

```bash
uv run --all-extras python docs/snippets/connect-an-agent/example.py agent
```

```bash
uv run --all-extras python docs/snippets/connect-an-agent/example.py web
uv run --all-extras python docs/snippets/connect-an-agent/example.py terminal
```

The question "Which orders are late?" gets this answer:

```
┃ Which orders are late?

  Orders 1041, 1042 and 1044 are late.
```

______________________________________________________________________

## Full Files

example.py

```python
"""An agent that asks for a token, and a chat that sends it.

Run it with `agent` in one terminal, then with `web` or `terminal` in another.
"""

import sys

from pydantic_ai import Agent
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

TOKEN = "shop-token"  # A real application reads it from its settings


async def answer(messages, info):
    """Give the same answer to every question."""
    yield "Orders 1041, 1042 and 1044 are late."


agent = Agent(FunctionModel(stream_function=answer))


async def run(request):
    """Answer one AG-UI run, for a caller that has the token."""
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return PlainTextResponse("the token is missing or wrong", status_code=401)
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

options = {
    "title": "Shop Assistant",
    "headers": {"Authorization": f"Bearer {TOKEN}"},
    "context": {"The shop": "Main Street, open from 9 to 5"},
}

if __name__ == "__main__":
    if sys.argv[1] == "agent":
        import uvicorn

        uvicorn.run(app, host="127.0.0.1", port=8000)
    elif sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
    else:
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
```

renewed_token.py

```python
"""A chat that asks for a new token when the old one has run out.

Start the agent with `example.py agent` first, then run this file with `web` or `terminal`.
"""

import sys
import time

TOKENS = {}


async def fetch_token(user):
    """Stand-in for the request to a login service: a token that is valid for ten minutes."""
    return {"text": "shop-token", "ends": time.time() + 600}


async def headers(session):
    """Return the headers of the next request, with a token of the session's user."""
    token = TOKENS.get(session.user)
    if token is None or token["ends"] < time.time() + 30:
        token = TOKENS[session.user] = await fetch_token(session.user)
    return {"Authorization": f"Bearer {token['text']}"}


options = {"title": "Shop Assistant", "headers": headers}

if __name__ == "__main__":
    if sys.argv[1] == "web":
        from ag_ui_kit import web

        web.run("http://127.0.0.1:8000", **options)
    else:
        from ag_ui_kit import terminal

        terminal.run("http://127.0.0.1:8000", **options)
```

http_agent.py

```python
"""An agent as an object, with an address that answers with its capabilities."""

from ag_ui_kit import HttpAgent, terminal

agent = HttpAgent(
    "http://127.0.0.1:8000",
    headers={"Authorization": "Bearer shop-token"},
    capabilities_url="http://127.0.0.1:8000/capabilities",
)

if __name__ == "__main__":
    terminal.run(agent)
```

langgraph_agent.py

```python
"""A LangGraph agent that ag-ui-kit can open."""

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```

crewai_agent.py

```python
"""A CrewAI flow that ag-ui-kit can open."""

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```

adk_agent.py

```python
"""An agent of Google ADK that ag-ui-kit can open."""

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```

strands_agent.py

```python
"""A Strands agent that ag-ui-kit can open."""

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```

openai_agents_agent.py

```python
"""An agent of the OpenAI Agents SDK that ag-ui-kit can open."""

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
```
