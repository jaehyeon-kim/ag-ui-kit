# ag-ui-kit

**Chat interfaces for AI agents in Python, on the web and in the terminal.**

ag-ui-kit is a Python client for [AG-UI](https://docs.ag-ui.com/), the open protocol between an agent and its interface. Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK can serve an agent over it. The chat runs in a web page, with [NiceGUI](https://nicegui.io/), or in a terminal, with [Textual](https://textual.textualize.io/). It draws the results of tools as tables, charts and forms, and asks the user before a tool with an approval runs.

This is the [Support Desk](https://jaehyeon.me/ag-ui-kit/latest/examples/support-desk/index.md), an example with a customer who asks about orders. One card function draws the table of the orders for both channels:

```python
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

______________________________________________________________________

## Features

| Feature                                                                                                                                                                                                       | What it does                                                                                                                         |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| [Cards and widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md)                                                                                            | show a tool result as a table, a chart, a form or another [widget](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/index.md) |
| [Shared state](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md)                                                                                                                      | a card follows the state of the agent and changes in place                                                                           |
| [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md)                                                                                                                            | the agent waits until the user presses Approve or Deny                                                                               |
| [Front-end tools](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/front-end-tools/index.md)                                                                                                                | the agent calls a Python function that runs where the interface runs                                                                 |
| [Interfaces of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md)                                                                                       | the chat draws forms, tables and charts that the agent describes with A2UI                                                           |
| [Catalog functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/index.md)                                                                                            | a card that the agent draws calls Python functions of the application                                                                |
| [Pages of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/index.md)                                                                                                 | the web chat shows pages of MCP servers in a frame without access to the chat                                                        |
| [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md)                                                                                                             | a list of earlier conversations for each user, and runs that go on without a page                                                    |
| [Several agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md)                                                                                                                  | a choice of agents, and the work of sub-agents under their names                                                                     |
| [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/index.md)                                                                                                                 | images and documents with a message                                                                                                  |
| [Agent settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings) and [token usage](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage) | choices of the user, such as the model, and the tokens of each answer                                                                |
| [Theme and icons](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/index.md)                                                                                                                | colours, fonts, logo and stylesheet of the web chat                                                                                  |
| [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md)                                                                                                                    | the events, the tools and the state of the agent beside the chat                                                                     |

______________________________________________________________________

## Commands

These commands need no Python code. [Command Line](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md) lists all of them with their options:

| Command                      | What it does                                                                                                                                                           |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ag-ui-kit serve URL`        | a [web chat](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) with a login, also as a [Docker image](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md) |
| `ag-ui-kit gallery`          | a page that [lists applications](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md) and runs them, with a login                                             |
| `ag-ui-kit run URL`          | a chat [in the terminal](https://jaehyeon.me/ag-ui-kit/latest/cli/run/index.md)                                                                                        |
| `ag-ui-kit ask URL QUESTION` | one question [from a script](https://jaehyeon.me/ag-ui-kit/latest/cli/ask/index.md)                                                                                    |
| `ag-ui-kit export FILE`      | the conversations of a store [as Markdown or JSON files](https://jaehyeon.me/ag-ui-kit/latest/cli/export/index.md)                                                     |
| `ag-ui-kit examples`         | lists and downloads the [examples](https://jaehyeon.me/ag-ui-kit/latest/examples/#run-an-example)                                                                      |
| `ag-ui-kit check`            | finds the event that [breaks a rule of AG-UI](https://jaehyeon.me/ag-ui-kit/latest/cli/check/index.md)                                                                 |

______________________________________________________________________

## Sections of the Docs

- [Installation](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/index.md) and [First Chat](https://jaehyeon.me/ag-ui-kit/latest/get-started/first-chat/index.md): the extras, and a small agent with its chat on both channels
- [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/index.md): runs, events, widgets, state and approvals
- [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/index.md): each part with its options and limits
- [Components](https://jaehyeon.me/ag-ui-kit/latest/components/index.md): the parts of the chat and each widget, with pictures and code
- [Configuration](https://jaehyeon.me/ag-ui-kit/latest/configuration/index.md): the look, and every option
- [Server](https://jaehyeon.me/ag-ui-kit/latest/server/index.md): a web chat with a login, from a command, a Docker image or odctl, and a gallery of applications
- [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md): three complete applications, for a shop, a warehouse and a delivery service
- [AI Assistants](https://jaehyeon.me/ag-ui-kit/latest/ai/index.md): the rules and tools of ag-ui-kit for a coding assistant
- [Command Line](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md) and [Python API](https://jaehyeon.me/ag-ui-kit/latest/reference/api/index.md): every command, class and function

ag-ui-kit is an independent project. It is not part of AG-UI or CopilotKit.
