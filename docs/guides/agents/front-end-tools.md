# Front-End Tools

A **front-end tool** is a Python function that the agent calls and the chat runs. The agent can so reach what only the process of the chat has, such as a printer or a file on the user's computer. The option `tools` offers the functions with each run. This guide builds on [Approvals](approvals.md).

---

<a id="write-the-tool"></a>

## Define a Tool

The decorator `frontend_tool` makes a `FrontendTool` of a function, sync or async:

```python title="docs/snippets/front-end-tools/example.py:tools" hl_lines="4 10"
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

| Option of `frontend_tool` | Default | What it does |
|---|---|---|
| `name` | name of the Python function | The name that the agent sees |
| `description` | docstring | What the model reads about the tool |
| `approval` | `False` | Whether the user has to approve each call before it runs |

Each parameter needs a type hint, because the agent gets the parameters as a JSON Schema. The function returns a text, or a value that Pydantic can write as JSON. Pass the tools to the chat:

=== "Web"

    ```python title="docs/snippets/front-end-tools/example.py:web"
    from ag_ui_kit import web

    web.run(agent, **options)
    ```

=== "Terminal"

    ```python title="docs/snippets/front-end-tools/example.py:terminal"
    from ag_ui_kit import terminal

    terminal.run(agent, **options)
    ```

`options` holds `"tools": [count_labels, print_label]`. A framework that supports front-end tools, such as Pydantic AI, offers them to its model without a change to the agent. An agent whose capabilities say `tools.clientProvided: false` gets none.

---

<a id="what-happens-in-a-call"></a>

## Steps of a Call

1. The agent calls `print_label`, and its run ends.
2. The chat asks for the approval, then runs the function.
3. The next run takes the result to the agent, which goes on.

The chat waits for the answer of the user:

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

After Approve, the agent has the result:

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

    ![The chat asks before it prints the label, the user presses Approve, and the agent repeats the result of the function](../../assets/moving/front-end-tool-web.gif)

=== "Terminal"

    ![In a terminal, the chat asks before it prints the label, the user approves, and the agent repeats the result of the function](../../assets/moving/front-end-tool-terminal.gif)

- **Error in the function:** the agent gets the message of the error as the result, and the call is shown as failed. The same happens when an argument is missing or has a wrong type. The agent can call the tool again.
- **Deny:** the function does not run, and the agent hears that the user denied the call.
- **Limit:** after 20 runs in a row for one message, the chat stops with an error.

A [card function](../results-and-interfaces/cards-and-widgets.md) for the name of the tool draws its result as a card.

---

<a id="where-the-function-runs"></a>

## Process of the Function

The function runs in the Python process of the chat:

- **Terminal:** the user's own computer.
- **Web:** the server of the page, not the browser of the visitor. All visitors share its files and devices. A function that takes time has to be `async`, because every chat of the server waits for one that is not. It can show a message to its user with `ui.notify` of NiceGUI.

---

## Runnable Example

`docs/snippets/front-end-tools/example.py` takes the channel to open. The label is a line in `shop-labels.txt` in the folder for temporary files:

```bash
uv run --all-extras python docs/snippets/front-end-tools/example.py web
uv run --all-extras python docs/snippets/front-end-tools/example.py terminal
```

---

## Full Files

??? example "Full files"

    ```python title="docs/snippets/front-end-tools/example.py"
    """Prints a label on the shop's own computer. Run it with `web` or `terminal`."""

    import sys
    from pathlib import Path
    from tempfile import gettempdir

    from ag_ui_kit import ScriptedAgent, frontend_tool
    from ag_ui_kit.client.scripted import call_frontend_tool, say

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


    def after_tool(run_input):
        """Repeat the result of the tool, which the second run brings."""
        return say(f"The tool answered: {run_input.messages[-1].content}")


    agent = ScriptedAgent(
        [call_frontend_tool("print_label", {"order_id": 1042}), after_tool], repeat=True
    )

    options = {
        "title": "Shop Assistant",
        "tools": [count_labels, print_label],
        "suggestions": ["Print the label of order 1042."],
    }

    if __name__ == "__main__":
        if sys.argv[1] == "web":
            from ag_ui_kit import web

            web.run(agent, **options)
        else:
            from ag_ui_kit import terminal

            terminal.run(agent, **options)
    ```
