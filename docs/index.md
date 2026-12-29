# ag-ui-kit

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

[AG-UI](https://docs.ag-ui.com/) is an open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Strands and other frameworks can serve an agent over it. ag-ui-kit is the other side: a chat that shows the agent's answers, draws its results as tables, charts and forms, and asks the user before the agent acts.

The Shop Assistant is an agent that lists the orders of a shop and cancels one after approval. This is its chat, in a web page and in a terminal:

=== "Web"

    ![The Shop Assistant in a web page: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](assets/moving/shop-assistant-web.gif)

=== "Terminal"

    ![The Shop Assistant in a terminal: a table of late orders appears, the user approves that order 1042 is cancelled, and the table shows it as cancelled](assets/moving/shop-assistant-terminal.gif)

One function draws the table for both:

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

## What It Does

- **Chat:** text appears as the agent writes it, and suggestions are sent with one click.
- **Tool results as cards:** a function turns a result into a card of [widgets](widgets/index.md), such as a table, a chart or a form, so the numbers come from the tool and not from text that a model wrote.
- **Shared state:** a card follows the agent's state and changes in place.
- **Approvals:** the agent waits until the user presses Approve or Deny.
- **Front-end tools:** the agent calls a Python function that runs where the interface runs.
- **Interfaces of the agent:** the chat draws [forms, tables and charts](guides/agent-interfaces.md) that the agent describes with A2UI, and shows [pages of MCP servers](guides/agent-pages.md) in a frame without access to the chat.
- **Conversations and files:** the chat keeps [conversations](guides/conversations.md), takes [photos and documents](guides/attachments.md), and lets the user choose between [several agents](guides/several-agents.md).
- **A chat without code:** `ag-ui-kit run` opens an agent's address in the terminal, and `ag-ui-kit serve` or the [Docker image](guides/run-in-docker.md) in a web page.
- **Checks:** `ag-ui-kit check` finds the event that breaks a rule of AG-UI, and scripted agents test an interface without a model.

## Where to Start

- [Getting Started](getting-started.md) installs ag-ui-kit and opens a first chat.
- [How It Works](how-it-works.md) explains runs, events, state and approvals.
- [Guides](guides/index.md) teach one task each, on the Shop Assistant.
- [Examples](examples/index.md) are four complete agents, two of which use desflow and odctl.
- [AI Assistants](ai/index.md) gives a coding assistant the rules and tools of ag-ui-kit.

ag-ui-kit is an independent project. It is not part of AG-UI or CopilotKit.
