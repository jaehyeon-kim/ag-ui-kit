# ag-ui-kit

![CI Status](https://img.shields.io/github/actions/workflow/status/jaehyeon-kim/ag-ui-kit/pipeline.yml?branch=main&label=CI) ![PyPI Version](https://img.shields.io/pypi/v/ag-ui-kit) ![Python Versions](https://img.shields.io/pypi/pyversions/ag-ui-kit) ![License](https://img.shields.io/github/license/jaehyeon-kim/ag-ui-kit)

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

You have an agent in Pydantic AI, LangGraph, CrewAI, Google ADK, Strands or the OpenAI Agents SDK, and people should talk to it. ag-ui-kit gives it a chat that shows the results of its tools as tables, charts and forms, and asks the user before the agent acts. You write Python, and no JavaScript.

![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/shop-assistant-web.gif)

The agent and the chat speak [AG-UI](https://docs.ag-ui.com/), an open protocol that these frameworks can serve. So the chat works with any of them, and the agent can run on another computer.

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

ag-ui-kit needs Python 3.11 or later. The web page and the terminal are extras, so you install only what you use:

```bash
pip install "ag-ui-kit[web,terminal]"
```

[Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/#install) lists every extra and what it adds.

## Open a Chat with Your Agent

Without any code, give a command the address where your agent serves AG-UI:

```bash
ag-ui-kit serve http://127.0.0.1:8000   # in the browser
ag-ui-kit run http://127.0.0.1:8000     # in the terminal
```

A few lines of Python do the same, and are the place for everything below:

```python title="docs/snippets/getting-started/web.py"
"""A chat with the agent of agent.py in the browser."""

from ag_ui_kit import web

web.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

[Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/) has an example for each framework. For a team, a [Docker image](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/) holds the chat with a login.

## Show Results as Cards

A function turns the agent's data into a card. The numbers come from your tool, and not from text that a model wrote. This one draws the table of the Shop Assistant, and it runs again when the agent changes an order:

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

A card also holds charts, figures, progress, a timeline, forms, tabs, pictures and a map. [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/) shows each part that a card can have, with its pictures and code, and [Chat Components](https://jaehyeon.me/ag-ui-kit/latest/chat-components/) shows the parts of the chat around it. Where a card is not enough, a function of yours draws with [NiceGUI](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/) or [Textual](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/).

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

The tool runs only after Approve. [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/approvals/) shows both sides. The agent can also call [a Python function of your interface](https://jaehyeon.me/ag-ui-kit/latest/guides/front-end-tools/), such as one that prints a label on the user's computer, with the same question before it.

## Let the Agent Draw a Form

An agent can describe its own forms, tables and charts with [A2UI](https://a2ui.org/). One option lets the chat draw them with its widgets:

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

[Interfaces Made by the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/) goes through this form. The web chat also shows [pages of MCP servers](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/), in a frame without access to the chat.

## Make the Chat Your Own

Colours, fonts, the logo and the words are options:

```python title="docs/snippets/your-own-style/example.py:style"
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

[Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/) explains each option. The chat can also be [a panel on a page of yours](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#as-a-panel). More options add what users expect of a chat:

- [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/) that are kept in a file, apart for each user
- [Images and documents](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/) that the user sends
- [Several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/) to choose from
- [Speech](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#speak-and-listen), to speak a message and hear the answer

## Test It Without a Model

A `ScriptedAgent` plays the agent's part, so a test of your interface is fast, free and the same each time:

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

[Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/test-an-interface/) also tests an approval, and finds the event that breaks a rule of AG-UI in an agent's answer. While you build, the [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/) shows the events, the tools and the state beside the chat.

## Work with an AI Assistant

A plugin for Claude Code, Codex and Antigravity teaches a coding assistant the rules of ag-ui-kit, and gives it tools that check a card and an agent's answer. For Claude Code:

```bash
uv tool install "ag-ui-kit[mcp]"
claude plugin marketplace add jaehyeon-kim/ag-ui-kit
claude plugin install ag-ui-kit@ag-ui-kit
```

[Plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/) has the lines for the others.

## Where to Read On

- [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/) builds a small agent and its chat.
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/) explains runs, events, state and approvals.
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/) teach one task each.
- [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/) are four complete agents. Two of them use [desflow](https://jaehyeon.me/desflow/), to simulate a shop, and [odctl](https://jaehyeon.me/odctl/), to start services in Docker.
- [Why ag-ui-kit](https://jaehyeon.me/ag-ui-kit/latest/about/why-ag-ui-kit/) compares it with other ways to build the interface.
- [Changelog](https://jaehyeon.me/ag-ui-kit/latest/about/changelog/) lists what each release changed.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/CONTRIBUTING.md) explains how to set up the repository, run the tests and write the docs.

## License

ag-ui-kit is licensed under the [MIT License](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/LICENSE). It is an independent project, and not part of AG-UI or CopilotKit.
