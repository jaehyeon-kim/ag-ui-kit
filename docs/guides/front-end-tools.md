# Front-End Tools

A shop has a label printer beside the computer where the chat runs. The agent runs on a server and cannot reach it. This guide gives the agent a tool that runs in the interface. It builds on [Approvals](approvals.md).

## Write the Tool

A front-end tool is a Python function with `@frontend_tool`:

```python title="docs/snippets/front-end-tools/example.py:tools"
LABELS = Path(gettempdir()) / "shop-labels.txt"


@frontend_tool
def count_labels() -> int:
    """Count the labels that wait at the printer of this shop."""
    return len(LABELS.read_text().splitlines()) if LABELS.exists() else 0


@frontend_tool(approval=True)
def print_label(order_id: int, copies: int = 1) -> str:
    """Print the address label of an order on the printer of this shop."""
    with LABELS.open("a") as file:
        file.write(f"order {order_id}\n" * copies)
    return f"Labels at the printer for order {order_id}: {copies}"
```

The agent receives the name, the docstring and the types of the parameters, so write them for a model to read. With `approval=True`, the user approves each call first.

Pass the functions as `tools`, in `web.run` or `terminal.run`. A framework that supports front-end tools, such as Pydantic AI, then offers them to its model without a change to the agent.

## What Happens in a Call

1. The agent calls `print_label`, and its run ends.
2. ag-ui-kit shows the approval, then runs the function.
3. A new run takes the result to the agent, which goes on.

```text
┃ Print the label of order 1042.

? Print label · waiting for you

  ┃
  ┃  Print label?
  ┃
  ┃  Order id   1042
  ┃
  ┃    Approve     Deny
  ┃
```

```text
┃ Print the label of order 1042.

✓ Print label ▸

  ┃
  ┃  Print label?
  ┃
  ┃  Order id   1042
  ┃
  ┃  Approved
  ┃

  The tool answered: Labels at the printer for order 1042: 1
```

=== "Web"

    ![The chat asks before it prints the label, the user presses Approve, and the agent repeats the result of the function](../assets/moving/front-end-tool-web.gif)

=== "Terminal"

    ![In a terminal, the chat asks before it prints the label, the user approves, and the agent repeats the result of the function](../assets/moving/front-end-tool-terminal.gif)

When the function raises an error, or an argument has a wrong type, the agent receives the message of the error and can call the tool again.

## Where the Function Runs

It runs in the Python process of the interface:

- **Terminal:** that is the user's own computer.
- **Web:** that is the server of the page, and not the visitor's browser. Every visitor of the page shares its files and devices. A function that needs time has to be `async`, because every chat waits for one that is not. It can show a message to its user with `ui.notify` of NiceGUI.

## Runnable Example

[`docs/snippets/front-end-tools/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/front-end-tools/example.py) holds the whole guide in one file. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/front-end-tools/example.py web
uv run --all-extras python docs/snippets/front-end-tools/example.py terminal
```

Press the suggestion, then Approve, to see the output above. The label is a line in `shop-labels.txt` in the folder for temporary files.
