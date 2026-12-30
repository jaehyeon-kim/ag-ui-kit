# First Chat

This page serves a small Pydantic AI agent over AG-UI, and opens a chat with it in a browser and in a terminal. It needs ag-ui-kit with the extras `web` and `terminal`, as [Installation](installation.md) shows. The agent needs no model and no key.

Save the three files of [Full Files](#full-files) as `agent.py`, `web.py` and `terminal.py` in one folder. The sections below explain them.

---

## Serve an Agent

This model answers with fixed words in place of a language model:

```python title="docs/snippets/getting-started/agent.py:model"
async def answer(messages, info):
    """Give the same answer to every question, one word at a time."""
    for word in ["Orders", "1041,", "1042", "and", "1044", "are", "**late**."]:
        yield f"{word} "
        await asyncio.sleep(0.05)


model = FunctionModel(stream_function=answer)
```

With a real model, `model` is a name such as `"openai:gpt-5.6-sol"`. The agent and its AG-UI endpoint stay the same:

```python title="docs/snippets/getting-started/agent.py:endpoint"
agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

Install the packages of the agent, and start it. It waits at `http://127.0.0.1:8000`:

=== "uv"

    ```bash
    uv pip install "pydantic-ai-slim[ag-ui]" uvicorn
    python agent.py
    ```

=== "pip"

    ```bash
    pip install "pydantic-ai-slim[ag-ui]" uvicorn
    python agent.py
    ```

[Connect an Agent](../guides/agents/connect-an-agent.md) has the endpoint for other frameworks.

---

## Open It in the Browser

`web.run` takes the address of the agent:

```python title="docs/snippets/getting-started/web.py"
"""A chat with the agent of agent.py in the browser."""

from ag_ui_kit import web

web.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

Run the file in a second terminal, with the same virtual environment. It opens `http://127.0.0.1:8080` in the browser:

```bash
source .venv/bin/activate
python web.py
```

![The user presses the question in a web page, and the answer arrives word by word](../assets/moving/getting-started-web.gif)

---

## Open It in the Terminal

`terminal.run` takes the same arguments:

```python title="docs/snippets/getting-started/terminal.py"
"""A chat with the agent of agent.py in the terminal."""

from ag_ui_kit import terminal

terminal.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

```bash
python terminal.py
```

Type a message, or go to the suggestion with Shift+Tab and press Enter:

![The user presses the question in a terminal, and the answer arrives word by word](../assets/moving/getting-started-terminal.gif)

The conversation reads:

```text
┃ Which orders are late?

  Orders 1041, 1042 and 1044 are late.
```

Ctrl+Q closes the chat. [Terminal Channel](../guides/chat-features/terminal-channel.md#keys) lists the other keys, and [Options](../configuration/options.md) all arguments of both functions.

---

## Open It Without Code

Three commands take the address of the agent:

```bash
ag-ui-kit serve http://127.0.0.1:8000   # a web page
ag-ui-kit run http://127.0.0.1:8000     # the terminal
ag-ui-kit ask http://127.0.0.1:8000 "Which orders are late?"
```

[`ask`](../cli/ask.md) prints the answer and ends. A [Docker image](../server/docker.md) holds the web page with a login.

---

## Code on These Pages

Every code block with a title is a file of the repository, under [`docs/snippets`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/docs/snippets), [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples) or [`docker`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/docker). A name after a colon is a section of that file. The complete files stand at the end of a page, under Full Files. The commands of the guides start them from a clone of the repository, with `uv run --all-extras`.

[How It Works](../how-it-works.md) explains what happens between a message and its answer. [Cards and Widgets](../guides/results-and-interfaces/cards-and-widgets.md) shows a tool's result as a table.

---

## Full Files

Save the three files in one folder:

??? example "agent.py"

    ```python title="docs/snippets/getting-started/agent.py"
    """A Pydantic AI agent with an AG-UI endpoint at http://127.0.0.1:8000."""

    import asyncio

    import uvicorn
    from pydantic_ai import Agent
    from pydantic_ai.models.function import FunctionModel
    from pydantic_ai.ui.ag_ui import AGUIAdapter
    from starlette.applications import Starlette
    from starlette.routing import Route


    async def answer(messages, info):
        """Give the same answer to every question, one word at a time."""
        for word in ["Orders", "1041,", "1042", "and", "1044", "are", "**late**."]:
            yield f"{word} "
            await asyncio.sleep(0.05)


    model = FunctionModel(stream_function=answer)

    agent = Agent(model, instructions="You help the staff of a shop with its orders.")


    async def run(request):
        """Answer one AG-UI run."""
        return await AGUIAdapter.dispatch_request(request, agent=agent)


    app = Starlette(routes=[Route("/", run, methods=["POST"])])

    if __name__ == "__main__":
        uvicorn.run(app, host="127.0.0.1", port=8000)
    ```

??? example "web.py"

    ```python title="docs/snippets/getting-started/web.py"
    """A chat with the agent of agent.py in the browser."""

    from ag_ui_kit import web

    web.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        suggestions=["Which orders are late?"],
    )
    ```

??? example "terminal.py"

    ```python title="docs/snippets/getting-started/terminal.py"
    """A chat with the agent of agent.py in the terminal."""

    from ag_ui_kit import terminal

    terminal.run(
        "http://127.0.0.1:8000",
        title="Shop Assistant",
        suggestions=["Which orders are late?"],
    )
    ```
