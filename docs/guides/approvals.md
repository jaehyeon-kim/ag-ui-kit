# Approvals

The Shop Assistant can cancel an order, which a person should decide. This guide makes the agent ask first. It builds on [Shared State](shared-state.md).

## Mark the Tool

In Pydantic AI, `requires_approval=True` stops the run before the tool starts:

```python title="examples/shop_assistant/agent.py:cancel-order"
@agent.tool(requires_approval=True)
def cancel_order(
    ctx: RunContext[StateDeps[ShopState]], order_id: int
) -> ToolReturn[str]:
    """Cancel one order. A person approves each call before it runs."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    cancelled = ORDERS[order_id].model_copy(update={"status": "cancelled"})
    ORDERS[order_id] = cancelled
    HISTORY[order_id].append(Event(time="Today", title="Cancelled"))
    state = ctx.deps.state
    state.orders = [cancelled if o.id == order_id else o for o in state.orders]
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[_snapshot(ctx)])
```

The agent also needs `DeferredToolRequests` in its `output_type`, so that a run can end with a question:

```python title="examples/shop_assistant/agent.py:agent"
agent = Agent(
    example_model(answer),
    name="shop_assistant",
    deps_type=StateDeps[ShopState],
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a shop with its orders. "
        "The interface shows the orders as a table, so do not repeat them. "
        "Only a delivered order can be returned. Ask for the reason and the day of the "
        "pick-up, with the tool return_form if you have it."
    ),
)
```

## Answer in the Chat

ag-ui-kit shows the question as a card with the buttons Approve and Deny. It needs no code of yours. To say more than the name and the arguments of the tool, register a function for the approval:

```python title="docs/snippets/approvals/example.py:card"
cards = ComponentRegistry()


@cards.approval("cancel_order")
def cancel_order(arguments):
    """Say what the user approves."""
    return Card(
        widgets=[
            Header(text="Cancel this order?"),
            Fields.from_mapping(arguments, labels={"order_id": "Order"}),
        ]
    )
```

The buttons are added below what the function returns. After "Cancel order 1042.", the chat waits:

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

Approve starts the next run, in which the agent runs the tool:

```text
┃ Cancel order 1042.

✓ Cancel order ▸

  ┃
  ┃  Cancel this order?
  ┃
  ┃  Order   1042
  ┃
  ┃  Approved
  ┃

  Order 1042 is cancelled.
```

=== "Web"

    ![The chat asks whether to cancel order 1042, the user presses Approve, and the agent says that the order is cancelled](../assets/moving/approval-web.gif)

=== "Terminal"

    ![In a terminal, the chat asks whether to cancel order 1042, the user approves, and the agent says that the order is cancelled](../assets/moving/approval-terminal.gif)

After Deny, the agent learns that the call was denied, and the tool does not run. The message box is locked until the user has answered. Escape in the terminal cancels the question, and so does the stop button in the web page.

## Ask Before a Tool of an MCP Server

A tool of an MCP server has no `requires_approval`. In Pydantic AI, `.approval_required()` on the toolset does the same. The Local Services Agent asks before `up`, which starts containers:

```python title="examples/local_services_agent/agent.py:toolset"
# `down` is left out, because it can remove data
TOOLS = {"list", "explain", "ps", "info", "logs", "up"}


def with_approval(odctl: MCPToolset[Any]) -> AbstractToolset[Any]:
    """
    Keep the tools the agent may use, and ask the user before `up`.

    Args:
        odctl (MCPToolset[Any]): The tools of `odctl mcp --allow-changes`.

    Returns:
        AbstractToolset[Any]: The tools for the agent.
    """
    allowed = odctl.filtered(lambda ctx, tool: tool.name in TOOLS)
    # `up` can replace a container, and with it the data inside
    return allowed.approval_required(lambda ctx, tool, args: tool.name == "up")


odctl = MCPToolset[Any](
    StdioTransport(
        "odctl",
        ["mcp", "--allow-changes"],
        # Docker reads variables such as DOCKER_HOST, so the process gets them all
        env=dict(os.environ),
        cwd=str(FOLDER),
    ),
    process_tool_call=report_start,
    init_timeout=30,
    # The first start of a service downloads its images
    read_timeout=1800,
)
```

The interface sees the same interrupt, so the card and the buttons are the same.

## Questions with a Form

An agent can ask for more than yes or no. When an interrupt brings a JSON Schema for its answer, the card has a field for each property, and the buttons Send and Cancel. A property with fixed values becomes a list. The user writes an array or an object as JSON, such as `["a", "b"]`. A schema whose only required property is `approved` gets the buttons Approve and Deny instead.

## What the Agent Receives

The answer is in the `resume` field of the next run. The script of the example reads it:

```python title="docs/snippets/approvals/example.py:script"
def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
```

## Runnable Example

[`docs/snippets/approvals/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/approvals/example.py) holds the whole guide in one file. Give it the channel to open:

```bash
uv run --all-extras python docs/snippets/approvals/example.py web
uv run --all-extras python docs/snippets/approvals/example.py terminal
```

Press the suggestion, then Approve, to see the two cards above.
