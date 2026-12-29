# ag-ui-kit

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

[AG-UI](https://docs.ag-ui.com/) is an open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Strands and other frameworks can serve an agent over it. ag-ui-kit is the other side: a chat that shows the agent's answers, draws its results as tables, charts and forms, and asks the user before the agent acts.

The Shop Assistant is an agent that lists the orders of a shop and cancels one after approval. This is its chat, in a web page and in a terminal:

One function draws the table for both:

```python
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
- **Tool results as cards:** a function turns a result into a card of [widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md), such as a table, a chart or a form, so the numbers come from the tool and not from text that a model wrote.
- **Shared state:** a card follows the agent's state and changes in place.
- **Approvals:** the agent waits until the user presses Approve or Deny.
- **Front-end tools:** the agent calls a Python function that runs where the interface runs.
- **Interfaces of the agent:** the chat draws [forms, tables and charts](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md) that the agent describes with A2UI, and shows [pages of MCP servers](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/index.md) in a frame without access to the chat.
- **Conversations and files:** the chat keeps [conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md), takes [photos and documents](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/index.md), and lets the user choose between [several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/index.md).
- **A chat without code:** `ag-ui-kit run` opens an agent's address in the terminal, and `ag-ui-kit serve` or the [Docker image](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/index.md) in a web page.
- **Checks:** `ag-ui-kit check` finds the event that breaks a rule of AG-UI, and scripted agents test an interface without a model.

## Where to Start

- [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/index.md) installs ag-ui-kit and opens a first chat.
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/index.md) explains runs, events, state and approvals.
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/index.md) teach one task each, on the Shop Assistant.
- [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md) are four complete agents, two of which use desflow and odctl.
- [AI Assistants](https://jaehyeon.me/ag-ui-kit/latest/ai/index.md) gives a coding assistant the rules and tools of ag-ui-kit.

ag-ui-kit is an independent project. It is not part of AG-UI or CopilotKit.
