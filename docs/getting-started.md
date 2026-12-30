# Getting Started

This page installs ag-ui-kit, serves a small Pydantic AI agent over AG-UI, and opens a chat with it in a browser and in a terminal. ag-ui-kit needs Python 3.11 or later. The agent of this page needs no model and no key.

---

## Install

A channel is the place where the chat appears. Each channel is an extra:

```bash
pip install "ag-ui-kit[web,terminal]"
```

| Install | What it adds |
|---|---|
| `ag-ui-kit` | the client, the cards, and the commands `ask`, `check`, `export`, `validate` and `widgets` |
| `ag-ui-kit[web]` | the web channel, on [NiceGUI](https://nicegui.io/), and the command `serve` |
| `ag-ui-kit[terminal]` | the terminal channel, on [Textual](https://textual.textualize.io/), and the command `run` |
| `ag-ui-kit[mcp]` | the command `mcp`, a server for AI coding assistants |
| `ag-ui-kit[all]` | all of these |

Two extras hold a package that serves one feature. Check its licence before a program is shipped with it:

| Extra | Package | What it does | Size | Licence |
|---|---|---|---|---|
| `web` | [latex2mathml](https://pypi.org/project/latex2mathml/) | formulas in `Markdown` and in answers | 79 KB | MIT |
| `terminal` | [textual-image](https://pypi.org/project/textual-image/) | pictures in a terminal that can draw them | 184 KB, and [Pillow](https://pypi.org/project/pillow/) | LGPL 3.0 or later |

---

## Choose a Channel

| Channel | Suits |
|---|---|
| Web | a chat for several people, or a chat inside a page with charts and forms |
| Terminal | work in a shell, for example over SSH, and trying an agent during its development |

Both take the same cards and almost the same options, so a chat can move from one to the other.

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

With a real model, `model` is a name such as `"openai:gpt-5"`. The agent and its AG-UI endpoint stay the same:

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

```bash
pip install "pydantic-ai-slim[ag-ui]" uvicorn
python docs/snippets/getting-started/agent.py
```

[Connect an Agent](guides/connect-an-agent.md) has the endpoint for other frameworks.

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

Run the file in a second terminal. It opens `http://127.0.0.1:8080` in the browser:

```bash
python docs/snippets/getting-started/web.py
```

![The user presses the question in a web page, and the answer arrives word by word](assets/moving/getting-started-web.gif)

[Web Channel](guides/web-channel.md) lists all options.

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
python docs/snippets/getting-started/terminal.py
```

Type a message, or go to the suggestion with Shift+Tab and press Enter:

![The user presses the question in a terminal, and the answer arrives word by word](assets/moving/getting-started-terminal.gif)

The conversation reads:

```text
┃ Which orders are late?

  Orders 1041, 1042 and 1044 are late.
```

[Terminal Channel](guides/terminal-channel.md) lists the keys.

---

## Open It Without Code

Three commands take the address of the agent:

```bash
ag-ui-kit serve http://127.0.0.1:8000   # a web page
ag-ui-kit run http://127.0.0.1:8000     # the terminal
ag-ui-kit ask http://127.0.0.1:8000 "Which orders are late?"
```

`ask` prints the answer and ends, as [Ask from a Script](guides/terminal-channel.md#ask-from-a-script) shows. A [Docker image](guides/run-in-docker.md) holds the web page with a login.

---

## Code on These Pages

Every code block with a title is a file of the repository, under [`docs/snippets`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/docs/snippets), [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/examples) or [`docker`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/main/docker). A name after a colon is a section of that file. `ag-ui-kit examples get` downloads a complete example, as [Run an Example](examples/index.md#run-an-example) shows.

[How It Works](how-it-works.md) explains what happens between a message and its answer. [Cards and Widgets](guides/cards-and-widgets.md) shows a tool's result as a table.
