# Getting Started

This page installs ag-ui-kit, serves a small Pydantic AI agent, and opens a chat with it in a browser and in a terminal. It needs Python 3.11 or later, and no model key.

## Install

A channel is a place where the chat appears. Each one is an extra, so a terminal user does not install the web framework:

```bash
pip install "ag-ui-kit[web,terminal]"
```

| Install               | What it adds                                                                              |
| --------------------- | ----------------------------------------------------------------------------------------- |
| `ag-ui-kit`           | the client, the cards, and the commands `widgets`, `validate` and `check`                 |
| `ag-ui-kit[web]`      | the web channel, on [NiceGUI](https://nicegui.io/), and the command `serve`               |
| `ag-ui-kit[terminal]` | the terminal channel, on [Textual](https://textual.textualize.io/), and the command `run` |
| `ag-ui-kit[mcp]`      | the command `mcp`, a server for AI coding assistants                                      |
| `ag-ui-kit[all]`      | all of these                                                                              |

Two packages serve one feature each, so check their licences before you ship a program with them:

| Extra      | Package                                                  | What it does                              | Size                                                   | Licence           |
| ---------- | -------------------------------------------------------- | ----------------------------------------- | ------------------------------------------------------ | ----------------- |
| `web`      | [latex2mathml](https://pypi.org/project/latex2mathml/)   | formulas in `Markdown` and in answers     | 79 KB                                                  | MIT               |
| `terminal` | [textual-image](https://pypi.org/project/textual-image/) | pictures in a terminal that can draw them | 184 KB, and [Pillow](https://pypi.org/project/pillow/) | LGPL 3.0 or later |

## Choose a Channel

- **Web:** several people use the chat, or it is part of a page with charts and forms.
- **Terminal:** the user works in a shell, for example over SSH, or you try an agent while you build it.

Both take the same cards and options, so a chat can move from one to the other.

## Serve an Agent

The agent of this page answers with fixed words in place of a language model, so it runs without a key:

```python
async def answer(messages, info):
    """Give the same answer to every question, one word at a time."""
    for word in ["Orders", "1041,", "1042", "and", "1044", "are", "**late**."]:
        yield f"{word} "
        await asyncio.sleep(0.05)


model = FunctionModel(stream_function=answer)
```

In your own agent, `model` is a name such as `"openai:gpt-5"`. The rest is a normal Pydantic AI agent with one address that speaks AG-UI:

```python
agent = Agent(model, instructions="You help the staff of a shop with its orders.")


async def run(request):
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(request, agent=agent)


app = Starlette(routes=[Route("/", run, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
```

Install what the agent needs, and start it:

```bash
pip install "pydantic-ai-slim[ag-ui]" uvicorn
python docs/snippets/getting-started/agent.py
```

It now waits at `http://127.0.0.1:8000`.

## Open It in the Browser

```python
"""A chat with the agent of agent.py in the browser."""

from ag_ui_kit import web

web.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

Run the file in a second terminal. It opens `http://127.0.0.1:8080` in your browser:

```bash
python docs/snippets/getting-started/web.py
```

## Open It in the Terminal

```python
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

The conversation reads:

```text
┃ Which orders are late?

  Orders 1041, 1042 and 1044 are late.
```

For a chat without any code of yours, `ag-ui-kit run http://127.0.0.1:8000` opens the same window, and `ag-ui-kit serve http://127.0.0.1:8000` a web page. A [Docker image](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/index.md) holds that page too, with a login.

## Code on These Pages

Every file on this site is in the repository, under [`docs/snippets`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.4.0/docs/snippets) or [`examples`](https://github.com/jaehyeon-kim/ag-ui-kit/tree/v0.4.0/examples), and a test runs it. The title of a code block names its file. A name after a colon is a section of that file. To run the files of the guides, clone the repository and install its environment:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit
cd ag-ui-kit
uv sync --all-extras
```

## Next Steps

[How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/index.md) explains what happens between a message and its answer. [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md) shows a tool's result as a table.
