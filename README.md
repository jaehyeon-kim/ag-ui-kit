# ag-ui-kit

![CI Status](https://img.shields.io/github/actions/workflow/status/jaehyeon-kim/ag-ui-kit/pipeline.yml?branch=main&label=CI) ![PyPI Version](https://img.shields.io/pypi/v/ag-ui-kit) ![Python Versions](https://img.shields.io/pypi/pyversions/ag-ui-kit) ![License](https://img.shields.io/github/license/jaehyeon-kim/ag-ui-kit)

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

ag-ui-kit is a Python client for [AG-UI](https://docs.ag-ui.com/), the open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK can serve an agent over it. The chat runs in a web page, with NiceGUI, or in a terminal, with Textual. It shows the results of tools as tables, charts and forms, and asks the user before a tool with an approval runs. It needs no JavaScript.

![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/shop-assistant-web.gif)

## Quick Start

The chat above belongs to the Shop Assistant, an example agent that answers from a script. It needs no model and no key. With [uv](https://docs.astral.sh/uv/) installed, start the agent:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit
cd ag-ui-kit
uv run --all-extras python -m examples.shop_assistant.agent
```

Open its chat in a second terminal, in the same folder, and send "Which orders are late? Cancel order 1042.":

```bash
uv run --all-extras python -m examples.shop_assistant.web
```

## Installation

ag-ui-kit needs Python 3.11 or later. The web channel and the terminal channel are extras:

```bash
pip install "ag-ui-kit[web,terminal]"
```

[Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/#install) lists every extra and what it adds.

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

[Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/) has an example for each framework. A [Docker image](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/) holds the web chat with a login, and works behind a login proxy.

## Show Results as Cards

A card function takes the result of a tool or a part of the shared state, and returns a card, which is a list of widgets. The numbers come from the tool, and not from text that a model wrote. This function draws the table of the Shop Assistant, and runs again when the agent changes an order:

```python title="examples/shop_assistant/cards.py:orders"
@cards.state("/orders")
def orders(rows: list[dict[str, Any]]) -> Card:
    """
    Show the orders of the agent's state as a table.

    Args:
        rows (list[dict[str, Any]]): The orders.

    Returns:
        Card: A header and the table.
    """
    late = sum(row["status"] == "late" for row in rows)
    columns = {
        "id": "Order",
        "customer": "Customer",
        "item": "Item",
        "days_late": "Days late",
        "status": "Status",
    }
    return Card(
        widgets=[
            Header(text="Orders", subtitle=f"{late} late"),
            Table.from_records(
                rows,
                columns=columns,
                badges={"late": "warning", "cancelled": "muted"},
            ),
        ]
    )
```

The same function draws the table in a terminal:

![The Shop Assistant in a terminal: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/shop-assistant-terminal.gif)

[Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/) shows every widget with its pictures and code: tables, charts, figures, progress, timelines, forms, tabs, pictures, maps and others. [Chat Components](https://jaehyeon.me/ag-ui-kit/latest/chat-components/) shows the parts of the chat around a card. A function can also draw with [NiceGUI](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#draw-a-component) or [Textual](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#draw-a-textual-widget) in place of a card.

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

The tool runs only after Approve. [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/approvals/) shows the agent and the chat. The agent can also call a [front-end tool](https://jaehyeon.me/ag-ui-kit/latest/guides/front-end-tools/), a Python function that runs where the interface runs, with the same question before it.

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

[Agent Interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/) describes the option. The web chat also shows [pages of MCP servers](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/), in a frame without access to the chat.

## Theme and Layout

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

[Theme and Layout](https://jaehyeon.me/ag-ui-kit/latest/guides/theme-and-layout/) lists every field. `web.chat` puts the chat into an existing NiceGUI page, [in its place, as a sidebar or as a pop-up](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#as-a-panel).

## Features of the Chat

Each of these is an option of `web.run` and `terminal.run`, unless the table says otherwise:

| Feature | What it does |
|---|---|
| [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/) | keeps the conversations of each user in SQLite or a custom store, with search, pins and export |
| [Runs without a page](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/#leave-while-the-agent-works) | on the web, the agent works on while the page is closed, and a [notice](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#notices) says when the answer is ready |
| [Catalog functions](https://jaehyeon.me/ag-ui-kit/latest/guides/catalog-functions/) | a card that the agent draws calls Python functions of the application, for a value, a check or a button |
| [Several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/) | a choice of agents, and the work of sub-agents under their names |
| [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/) | images and documents with a message |
| [Agent settings](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#agent-settings) | choices of the user for the agent, such as the model |
| [Token usage](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#token-usage) | the tokens of each run, below the answer or in a function |
| [Speech](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#speak-and-listen) | a microphone, and answers read aloud, on the web only |
| [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/) | the events, the tools and the state beside the chat |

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

[Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/test-an-interface/) also tests an approval. `ag-ui-kit check` finds the event that breaks a rule of AG-UI in the answer of an agent.

## Work with an AI Assistant

A plugin for Claude Code, Codex and Antigravity gives a coding assistant the rules of ag-ui-kit, and tools that check a card and an agent's answer. For Claude Code:

```bash
uv tool install "ag-ui-kit[mcp]"
claude plugin marketplace add jaehyeon-kim/ag-ui-kit
claude plugin install ag-ui-kit@ag-ui-kit
```

[Plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/) has the lines for the others.

## Documentation

- [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/): a small agent and its chat
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/): runs, events, widgets, state and approvals
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/): each part with its options and limits
- [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/): five complete agents. Three of them use [desflow](https://jaehyeon.me/desflow/), to simulate a shop, and [odctl](https://jaehyeon.me/odctl/), to start services in Docker
- [Why ag-ui-kit](https://jaehyeon.me/ag-ui-kit/latest/about/why-ag-ui-kit/): a comparison with other ways to build the interface
- [Changelog](https://jaehyeon.me/ag-ui-kit/latest/about/changelog/): the changes of each release

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/CONTRIBUTING.md) explains how to set up the repository, run the tests and write the docs.

## License

ag-ui-kit is licensed under the [MIT License](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/LICENSE). It is an independent project, and not part of AG-UI or CopilotKit.
