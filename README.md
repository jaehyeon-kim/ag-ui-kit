# ag-ui-kit

![CI Status](https://img.shields.io/github/actions/workflow/status/jaehyeon-kim/ag-ui-kit/pipeline.yml?branch=main&label=CI) ![PyPI Version](https://img.shields.io/pypi/v/ag-ui-kit) ![Python Versions](https://img.shields.io/pypi/pyversions/ag-ui-kit) ![License](https://img.shields.io/github/license/jaehyeon-kim/ag-ui-kit)

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

[AG-UI](https://docs.ag-ui.com/) is an open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Strands and other frameworks can serve an agent over it. ag-ui-kit is the other side: a chat that shows the agent's answers, draws its results as tables and forms, and asks the user before the agent acts.

Documentation: [jaehyeon.me/ag-ui-kit](https://jaehyeon.me/ag-ui-kit/).

ag-ui-kit is an independent project. It is not part of AG-UI or CopilotKit.

## Quick Start

The Shop Assistant is an example agent that lists the orders of a shop and cancels one after approval. It answers from a script, so it needs no model and no key. Start it:

```bash
git clone https://github.com/jaehyeon-kim/ag-ui-kit
cd ag-ui-kit
uv sync --all-extras
uv run --all-extras python -m examples.shop_assistant.agent
```

Open its chat in a second terminal, and send "Which orders are late? Cancel order 1042.":

```bash
uv run --all-extras python -m examples.shop_assistant.web
```

![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/shop-assistant-web.gif)

The same agent with the same cards, in the terminal:

```bash
uv run --all-extras python -m examples.shop_assistant.terminal
```

![The Shop Assistant in a terminal: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](https://raw.githubusercontent.com/jaehyeon-kim/ag-ui-kit/refs/heads/main/docs/assets/moving/shop-assistant-terminal.gif)

One function draws the table for both. It reads the agent's state, so the table changes in place when the order is cancelled:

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

For your own agent, give the chat its address:

```python title="docs/snippets/getting-started/web.py"
"""A chat with the agent of agent.py in the browser."""

from ag_ui_kit import web

web.run(
    "http://127.0.0.1:8000",
    title="Shop Assistant",
    suggestions=["Which orders are late?"],
)
```

## Installation

ag-ui-kit needs Python 3.11 or later. Each channel is an extra, so a terminal user does not install the web framework:

```bash
pip install "ag-ui-kit[web,terminal]"
```

| Install | What it adds |
|---|---|
| `ag-ui-kit` | the client, the cards, and the commands `widgets`, `validate` and `check` |
| `ag-ui-kit[web]` | the web channel, on [NiceGUI](https://nicegui.io/), and the command `serve` |
| `ag-ui-kit[terminal]` | the terminal channel, on [Textual](https://textual.textualize.io/), and the command `run` |
| `ag-ui-kit[mcp]` | the command `mcp`, a server for AI coding assistants |
| `ag-ui-kit[all]` | all of these |

## Agents That Use desflow and odctl

Two examples are agents on the MCP servers of other tools. The [Simulation Agent](https://jaehyeon.me/ag-ui-kit/latest/examples/simulation-agent/) answers "How long does an order wait with 2, 3 and 4 packers?" by running a [desflow](https://jaehyeon.me/desflow/) model of the shop. Each run adds a row to a table:

```text
    An hour of the shop

    Packers   Orders packed   Mean wait (s)   Utilisation (%)
    ─────────────────────────────────────────────────────────
    2                  2086           10.45              88.6
    3                  2086            0.95              59.0
    4                  2086            0.19              44.3
```

The [Local Services Agent](https://jaehyeon.me/ag-ui-kit/latest/examples/local-services-agent/) reads the state of your Docker services through [odctl](https://jaehyeon.me/odctl/), and asks before it starts one:

```text
  ┃
  ┃  Start these services?
  ┃
  ┃  Profiles   kafka-lite
  ┃
  ┃    Approve     Deny
```

[Shop Operations](https://jaehyeon.me/ag-ui-kit/latest/examples/shop-operations/) joins both under one coordinator.

## Work with an AI Assistant

ag-ui-kit has a plugin for Claude Code, Codex and Antigravity. It adds an agent skill, which holds the rules of cards and chats, and an MCP server, whose tools check a card and an agent's stream. The plugin does not install ag-ui-kit, so install it with the `mcp` extra first:

```bash
uv tool install "ag-ui-kit[mcp]"
```

Then install the plugin with the lines of your tool:

```bash
# Claude Code
claude plugin marketplace add jaehyeon-kim/ag-ui-kit
claude plugin install ag-ui-kit@ag-ui-kit

# Codex
codex plugin marketplace add jaehyeon-kim/ag-ui-kit
codex plugin add ag-ui-kit@ag-ui-kit

# Antigravity
agy plugin install https://github.com/jaehyeon-kim/ag-ui-kit
```

[AI Assistants](https://jaehyeon.me/ag-ui-kit/latest/ai/) covers the plugin, the skill, the MCP server and `llms.txt`.

## More Features

- **Front-end tools:** the agent calls a Python function that runs where the interface runs. See [Front-End Tools](https://jaehyeon.me/ag-ui-kit/latest/guides/front-end-tools/).
- **Interfaces of the agent:** the chat draws [forms, tables and charts](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/) that the agent describes with A2UI, and shows [pages of MCP servers](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/) in a frame without access to the chat.
- **Conversations and files:** the chat keeps [conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/), takes [photos and documents](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/), and lets the user choose between [several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/).
- **Your own components:** a function draws a chart with NiceGUI or Textual in place of a card. See [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/) and [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/).
- **Your own style:** colours, logo, texts and parts of your application. See [Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/) and [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#your-own-style).
- **Answers:** the user copies an answer, asks for it again, rates it, or presses a button of yours.
- **A chat without code:** `ag-ui-kit run http://127.0.0.1:8000` opens a terminal chat with the agent at that address, and `ag-ui-kit serve` a web page. The Docker image `ghcr.io/jaehyeon-kim/ag-ui-kit` holds the web page, with a login. See [Run in Docker](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/).
- **Checks:** `ag-ui-kit check` finds the event that breaks a rule of AG-UI in a saved answer. See [Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/test-an-interface/).
- **Tests without a model:** a `ScriptedAgent` plays the agent's part in a test of your interface.

## Learn More

- [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/) serves a small agent and opens a chat with it.
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/) explains runs, events, state and approvals.
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/) teach one task each.
- [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/) shows each widget of a card with its code.
- [Why ag-ui-kit](https://jaehyeon.me/ag-ui-kit/latest/about/why-ag-ui-kit/) compares it with other ways to build the interface.
- [Changelog](https://jaehyeon.me/ag-ui-kit/latest/about/changelog/) lists what each release changed.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/CONTRIBUTING.md) explains how to set up the repository, run the tests and write the docs.

## License

This project is licensed under the MIT License. See the [LICENSE](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/LICENSE) file for details.
