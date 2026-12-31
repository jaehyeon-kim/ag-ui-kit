# ag-ui-kit

![CI Status](https://img.shields.io/github/actions/workflow/status/jaehyeon-kim/ag-ui-kit/pipeline.yml?branch=main&label=CI) ![PyPI Version](https://img.shields.io/pypi/v/ag-ui-kit) ![Python Versions](https://img.shields.io/pypi/pyversions/ag-ui-kit) ![License](https://img.shields.io/github/license/jaehyeon-kim/ag-ui-kit)

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

ag-ui-kit is a Python client for [AG-UI](https://docs.ag-ui.com/), the open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK can serve an agent over it. The chat runs in a web page, with NiceGUI, or in a terminal, with Textual. It shows the results of tools as tables, charts and forms, and asks the user before a tool with an approval runs. It needs no JavaScript.

![The support chat of an online shop: the customer asks where the order is, cancels the second linen shirt and confirms it, and the page shows the order as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/support-desk-web.gif)

## Quick Start

The chat above belongs to the Support Desk, an example with a page, an agent and a database. It needs Docker, and [Ollama](https://ollama.com/) for the language model, which needs no key. [odctl](https://jaehyeon.me/odctl/) starts it in Docker with its services:

```bash
uv tool install odctl
ollama pull qwen3.5:4b
odctl up ag-ui-kit desflow-lite
```

Without uv, `pip install odctl` does the same. Open `http://127.0.0.1:8091`, log in as `user` with the password `password`, and click Support Desk. The round button in the corner of its page opens the chat. Send "Where is my order?".

The example also runs [with a model of Anthropic, OpenAI or Google](https://jaehyeon.me/ag-ui-kit/latest/examples/#use-another-model), and [without the gallery](https://jaehyeon.me/ag-ui-kit/latest/examples/run-without-the-gallery/), to change its code or to open the chat in the terminal.

[Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/) has two more applications, for a warehouse and for a delivery service. For an agent without a model and a database, follow [First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/).

## Installation

ag-ui-kit needs Python 3.11 or later. The web channel and the terminal channel are extras:

```bash
uv pip install "ag-ui-kit[web,terminal]"
```

With pip, the command is `pip install "ag-ui-kit[web,terminal]"`. [Installation](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/) lists every extra and what it adds.

## Connect to an Agent

Two commands open a chat with the agent at an AG-UI address, and a third one sends a single question from a script:

```bash
ag-ui-kit serve http://127.0.0.1:8000   # in the browser
ag-ui-kit run http://127.0.0.1:8000     # in the terminal
ag-ui-kit ask http://127.0.0.1:8000 "Which orders are late?"
```

`web.run` and `terminal.run` open the same chat from Python, with all options:

```python title="docs/snippets/getting-started/web.py"
"""A chat with the agent of agent.py in the browser."""

from ag_ui_kit import web

web.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

[Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/) has an example for each framework. A [Docker image](https://jaehyeon.me/ag-ui-kit/latest/server/docker/) holds the web chat with a login, and works behind a login proxy.

## Show Results as Cards

A card function takes the result of a tool or a part of the shared state, and returns a card, which is a list of widgets. The numbers come from the tool, and not from text that a model wrote. This function draws the orders of the Support Desk:

```python title="examples/support_desk/cards.py:orders"
@cards.tool("my_orders")
def my_orders(orders: list[dict[str, Any]]) -> Card:
    """
    Show the orders that have not arrived.

    Args:
        orders (list[dict[str, Any]]): The result of `my_orders`.

    Returns:
        Card: The table, or a line that says that everything has arrived.
    """
    if not orders:
        return Card(widgets=[Text(text="All your orders have arrived.")])
    rows = [order | {"status": status_of(order)} for order in orders]
    columns = {"item": "Item", "ordered": "Ordered", "status": "Status"}
    return Card(
        widgets=[
            Header(text="On the way to you"),
            Table.from_records(rows, columns=columns, badges=_BADGES),
        ]
    )


def status_of(order: dict[str, Any]) -> str:
    """
    Say how far an order is, in one word where the customer has to wait.

    Args:
        order (dict[str, Any]): The order.

    Returns:
        str: The status, or `late`.
    """
    return "late" if order["is_late"] else str(order["status"])
```

The same function draws the table in a terminal:

![The same chat in a terminal: a table shows two linen shirts, and the customer confirms that the second one is cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/support-desk-terminal.gif)

[Widgets](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/) shows every widget with its pictures and code: tables, charts, figures, progress, timelines, forms, tabs, pictures, maps and others. [Chat](https://jaehyeon.me/ag-ui-kit/latest/components/chat/) shows the parts of the chat around a card. A function can also draw with [NiceGUI](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#draw-a-component) or [Textual](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/#draw-a-textual-widget) in place of a card.

## Ask Before the Agent Acts

When a tool of the agent needs an approval, its run stops, and the chat asks the user:

```text
┃ Cancel order 1042.

? Cancel order · waiting for you

  ┃
  ┃  Cancel this order?
  ┃
  ┃  Order   1042
  ┃
  ┃    Approve     Deny
  ┃
```

The tool runs only after Approve. [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/) shows the agent and the chat. The agent can also call a [front-end tool](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/front-end-tools/), a Python function that runs where the interface runs, with the same question before it.

## Let the Agent Draw a Form

An agent can describe forms, tables and charts with [A2UI](https://a2ui.org/). The option `a2ui` lets the chat draw them with its widgets:

```python title="docs/snippets/agent-interfaces/example.py:web"
interfaces = A2UI()

if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop Assistant",
        suggestions=["I want to return order 1042."],
        a2ui=interfaces,
    )
```

![The customer asks to return an order. The agent shows a form, the customer writes what happened and sends it, and the agent answers with the pick-up day](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/agent-interfaces-web.gif)

[Agent Interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/) describes the option. The web chat also shows [pages of MCP servers](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/), in a frame without access to the chat.

## Set the Theme and Icons

`theme` and `brand` set the colours, the fonts and the logo of the web chat, `labels` the texts, and `parts` draws the title bar, the greeting or a footer:

```python title="docs/snippets/theme-and-layout/example.py:style"
theme = web.Theme(
    light=web.Colors(primary="#0f766e", page="#faf8f3", quiet="#efebe1"),
    font="Georgia, serif",
    radius=6,
    css=HERE / "shop.css",
)
brand = web.Brand(logo=HERE / "logo.svg", icon=HERE / "logo.svg", assistant="SA")
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    ui.label("An assistant answers, and it can be wrong.")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Main Street Shop",
        theme=theme,
        brand=brand,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
```

![The chat of the shop in light and dark mode, in green with the logo of the shop, above the same chat in the default style](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/images/web-own-style.png)

[Theme and Icons](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/) lists every field. `web.chat` puts the chat into an existing NiceGUI page, [in its place, as a sidebar or as a pop-up](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#as-a-panel).

## Features of the Chat

Each of these is an option of `web.run` and `terminal.run`, unless the table says otherwise:

| Feature | What it does |
|---|---|
| [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/) | keeps the conversations of each user in SQLite or a custom store, with search, pins and export |
| [Runs without a page](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#leave-while-the-agent-works) | on the web, the agent works on while the page is closed, and a [notice](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#notices) says when the answer is ready |
| [Catalog functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/) | a card that the agent draws calls Python functions of the application, for a value, a check or a button |
| [Several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/) | a choice of agents, and the work of sub-agents under their names |
| [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/) | images and documents with a message |
| [Agent settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings) | choices of the user for the agent, such as the model |
| [Token usage](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage) | the tokens of each run, below the answer or in a function |
| [Speech](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#speak-and-listen) | a microphone, and answers read aloud, on the web only |
| [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/) | the events, the tools and the state beside the chat |

## Host Several Applications

A gallery lists applications at one address, with one login, and starts each of them when a user opens it. The Quick Start above opens one. An application is a folder with an agent, a chat, a `requirements.txt` and an `app.yaml`. Its settings are in this file, with the model and its key:

```yaml title="docs/snippets/gallery/invoices/app.yaml"
title: Invoices
description: Answers questions about unpaid invoices
icon: 🧾
agent: agent.py
web: web.py
env:
  llm_model: <provider>:<model>  # such as anthropic:claude-sonnet-5-6
  llm_api_key:                   # for a model in the cloud
  currency: Australian dollars   # an entry that agent.py reads
gallery:
  url: http://127.0.0.1:8091
  user: user
  password: password
```

One command adds the folder to the gallery:

```bash
uv tool install "ag-ui-kit[gallery]"
ag-ui-kit apps upload invoices
```

An agent that already runs needs only an `app.yaml` with its address.

![The gallery opens the Support Desk, which answers a question about an order, and then goes back to the list and opens Warehouse Operations](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/gallery-web.gif)

[Gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/) describes the format, the models and their keys, and the Docker image, which holds the three examples.

## Test Without a Model

`ScriptedAgent` answers from a list of steps, so a test of an interface needs no model and gives the same result each time:

```python title="docs/snippets/test-an-interface/test_orders.py:card"
async def test_the_orders_become_a_table():
    """The numbers of the card are those of the tool."""
    result = [{"id": 1042, "days_late": 5}]
    agent = ScriptedAgent([[call_tool("list_orders", result=result), say("One.")]])
    session = ChatSession(agent, cards=cards)

    await session.send("Which orders are late?")

    _question, tool, answer = session.items
    assert tool.card.widgets[0].rows == [[1042, 5]]
    assert answer.text == "One."
```

[Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/) also tests an approval. `ag-ui-kit check` finds the event that breaks a rule of AG-UI in the answer of an agent.

## Work with an AI Assistant

A plugin for Claude Code, Codex and Antigravity gives a coding assistant the rules of ag-ui-kit, and tools that check a card and an agent's answer. For Claude Code:

```bash
uv tool install "ag-ui-kit[mcp]"
claude plugin marketplace add jaehyeon-kim/ag-ui-kit
claude plugin install ag-ui-kit@ag-ui-kit
```

[Plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/) has the lines for the others.

## Documentation

- [First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/): a small agent and its chat
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/): runs, events, widgets, state and approvals
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/): each part with its options and limits
- [Configuration](https://jaehyeon.me/ag-ui-kit/latest/configuration/): the look, and every option
- [Server](https://jaehyeon.me/ag-ui-kit/latest/server/): a web chat with a login and a gallery of applications, with odctl, a Docker image or a command
- [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/): three complete applications. [desflow](https://jaehyeon.me/desflow/) simulates their data, and [odctl](https://jaehyeon.me/odctl/) starts their services in Docker
- [Why ag-ui-kit](https://jaehyeon.me/ag-ui-kit/latest/about/why-ag-ui-kit/): a comparison with other ways to build the interface
- [Changelog](https://jaehyeon.me/ag-ui-kit/latest/about/changelog/): the changes of each release

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/CONTRIBUTING.md) explains how to set up the repository, run the tests and write the docs.

## License

ag-ui-kit is licensed under the [MIT License](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/LICENSE). It is an independent project, and not part of AG-UI or CopilotKit.
