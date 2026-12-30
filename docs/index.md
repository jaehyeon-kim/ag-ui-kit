# ag-ui-kit

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

ag-ui-kit is a Python client for [AG-UI](https://docs.ag-ui.com/), the open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK can serve an agent over it. The chat runs in a web page, with [NiceGUI](https://nicegui.io/), or in a terminal, with [Textual](https://textual.textualize.io/). It draws the results of tools as tables, charts and forms, and asks the user before a tool with an approval runs.

=== "Web"

    ![The support chat of an online shop: the customer asks where the order is, cancels the second linen shirt and confirms it, and the page shows the order as cancelled](assets/moving/support-desk-web.gif)

=== "Terminal"

    ![The same chat in a terminal: a table shows two linen shirts, and the customer confirms that the second one is cancelled](assets/moving/support-desk-terminal.gif)

This is the [Support Desk](examples/support-desk.md), an example with a customer who asks about orders. One card function draws the table of the orders for both channels:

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

---

## Features

| Feature | What it does |
|---|---|
| [Cards and widgets](guides/cards-and-widgets.md) | show a tool result as a table, a chart, a form or another [widget](widgets/index.md) |
| [Shared state](guides/shared-state.md) | a card follows the state of the agent and changes in place |
| [Approvals](guides/approvals.md) | the agent waits until the user presses Approve or Deny |
| [Front-end tools](guides/front-end-tools.md) | the agent calls a Python function that runs where the interface runs |
| [Interfaces of the agent](guides/agent-interfaces.md) | the chat draws forms, tables and charts that the agent describes with A2UI |
| [Catalog functions](guides/catalog-functions.md) | a card that the agent draws calls Python functions of the application |
| [Pages of the agent](guides/agent-pages.md) | the web chat shows pages of MCP servers in a frame without access to the chat |
| [Conversations](guides/conversations.md) | a list of earlier conversations for each user, and runs that go on without a page |
| [Several agents](guides/several-agents.md) | a choice of agents, and the work of sub-agents under their names |
| [Attachments](guides/attachments.md) | images and documents with a message |
| [Agent settings](guides/web-channel.md#agent-settings) and [token usage](guides/web-channel.md#token-usage) | choices of the user, such as the model, and the tokens of each answer |
| [Theme and layout](guides/theme-and-layout.md) | colours, fonts, logo and stylesheet of the web chat |
| [Inspector](guides/inspector.md) | the events, the tools and the state of the agent beside the chat |

---

## Commands

These commands need no Python code. [CLI Reference](cli.md) lists all of them with their options:

| Command | What it does |
|---|---|
| `ag-ui-kit serve URL` | a [web chat](guides/run-in-docker.md#serve-without-docker) with a login, also as a [Docker image](guides/run-in-docker.md) |
| `ag-ui-kit run URL` | a chat [in the terminal](guides/terminal-channel.md#open-a-chat) |
| `ag-ui-kit ask URL QUESTION` | one question [from a script](guides/terminal-channel.md#ask-from-a-script) |
| `ag-ui-kit export FILE` | the conversations of a store [as Markdown or JSON files](guides/conversations.md#save-a-conversation-as-a-file) |
| `ag-ui-kit examples` | lists and downloads the [examples](examples/index.md#run-an-example) |
| `ag-ui-kit check` | finds the event that [breaks a rule of AG-UI](guides/test-an-interface.md) |

---

## Sections of the Docs

- [Getting Started](getting-started.md): the installation, and a first chat on both channels
- [How It Works](how-it-works.md): runs, events, widgets, state and approvals
- [Guides](guides/index.md): each part with its options and limits
- [Widgets](widgets/index.md): each widget with its fields, pictures and code
- [Chat Components](chat-components.md): the parts around the cards, with pictures and code
- [Examples](examples/index.md): three complete applications, for a shop, a warehouse and a delivery service
- [AI Assistants](ai/index.md): the rules and tools of ag-ui-kit for a coding assistant
- [CLI Reference](cli.md) and [Python API](api.md): every command, class and function

ag-ui-kit is an independent project. It is not part of AG-UI or CopilotKit.
