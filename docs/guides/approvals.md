# Approvals

An **approval** is a question of the agent that the user answers in the chat before the run goes on. The agent ends its run with an AG-UI **interrupt**, the chat shows the question as a card, and the answer starts the next run. The chat needs no setting for it. This guide builds on [Cards and Widgets](cards-and-widgets.md) and [Connect an Agent](connect-an-agent.md).

---

## Tools That Ask First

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

The `output_type` of the agent needs `DeferredToolRequests`, so that a run can end with a question:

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

A toolset of an MCP server has `.approval_required()` instead. It takes a function that picks the calls to ask about:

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

[Connect an Agent](connect-an-agent.md#features-to-switch-on) names the setting of the other frameworks. A [front-end tool](front-end-tools.md) asks with its own option.

---

## Card of an Approval

Without a card function, the card shows the name of the tool, its arguments and the buttons Approve and Deny. `@cards.approval` registers a function for one tool. It takes the arguments, and the buttons stand below the card that it returns:

```python title="docs/snippets/approvals/example.py:card" hl_lines="4"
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

The message "Cancel order 1042." shows the question, and the chat waits:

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

- **While a question is open:** the message box is locked. Several questions of one run are answered one by one, and the next run starts after the last answer.
- **Cancel:** Escape in the terminal and the stop button on the web cancel every open question.
- **Expiry:** an answer after the `expires_at` of the interrupt counts as cancelled.
- **Hidden order of letters:** Unicode marks that reverse the order of a text are removed, so a question shows the text that the tool gets.

---

## Forms

An interrupt can hold a JSON Schema for its answer, as `response_schema`. The card then has a field for each property, with the buttons Send and Cancel:

| Property | Field |
|---|---|
| `enum`, or `boolean` | a list of the values |
| `array` or `object` | a box for JSON, such as `["a", "b"]` |
| `integer`, `number` or `string` | a box |

`title` is the label, `description` the text in an empty box, and `default` the first value. Send refuses an empty field that the schema requires, and a value of the wrong type, and names the field. A schema whose only required property is `approved` has the buttons Approve and Deny instead of a form.

---

## A2UI Card of the Agent

An agent can send the card of its question as [A2UI](agent-interfaces.md). The chat draws it with the option `a2ui`:

```python title="docs/snippets/approvals/agent_card.py:options" hl_lines="3"
options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(),
    "suggestions": ["Cancel order 1042."],
}
```

The changes that make the card stand in the `metadata` of the interrupt, under `a2ui_operations`. In Pydantic AI, `ApprovalRequired` takes them:

```python title="docs/snippets/approvals/agent_card.py:tool" hl_lines="10 11"
agent = Agent(
    FunctionModel(stream_function=answer),
    output_type=[str, DeferredToolRequests],
)


@agent.tool
def cancel_order(ctx: RunContext, order_id: int, refund: str = "card") -> str:
    """Cancel one order, and give the money back in the way that the user picks."""
    if not ctx.tool_call_approved:
        raise ApprovalRequired(metadata={"a2ui_operations": question(order_id)})
    return f"Order {order_id} is cancelled. The refund goes to a {refund}."
```

Each button of the card has an action, whose `context` is the answer. Pydantic AI reads `approved`, and `editedArgs` replaces the arguments of the call:

```python title="docs/snippets/approvals/agent_card.py:card" hl_lines="3 31 32 37"
def choice(name, label, answer):
    """Return a button whose context is the answer to the question."""
    event = {"name": name, "context": answer}
    return {
        "id": name,
        "component": "Button",
        "label": label,
        "action": {"event": event},
    }


def question(order_id):
    """Return the A2UI card that asks how to cancel an order."""
    surface = {"surfaceId": f"cancel-{order_id}"}
    names = ["card", "voucher", "keep"]
    components = [
        {"id": "root", "component": "Column", "children": ["title", "text", "row"]},
        {
            "id": "title",
            "component": "Text",
            "variant": "h2",
            "text": "How to pay back?",
        },
        {"id": "text", "component": "Text", "text": f"Order {order_id} cost 48 €."},
        {"id": "row", "component": "Row", "children": names},
        *[
            choice(
                refund,
                label,
                {
                    "approved": True,
                    "editedArgs": {"order_id": order_id, "refund": refund},
                },
            )
            for refund, label in [("card", "Refund"), ("voucher", "Voucher")]
        ],
        choice("keep", "Keep the order", {"approved": False}),
    ]
    return [
        {"version": "1.0", "createSurface": surface},
        {"version": "1.0", "updateComponents": {**surface, "components": components}},
    ]
```

=== "Web"

    ![The card of the agent offers a refund, a voucher or to keep the order, the user presses Voucher, and the agent cancels the order](../assets/moving/approval-card-web.gif)

=== "Terminal"

    ![In a terminal, the card of the agent offers a refund, a voucher or to keep the order, the user picks Voucher, and the agent cancels the order](../assets/moving/approval-card-terminal.gif)

- **What stays above the card:** the name of the tool and its arguments, then the line "Made by the agent". Below the card, the chat adds a Cancel button.
- **Result of a button:** `approved: true` shows "Approved", `approved: false` shows "Denied", and a `context` without `approved` shows "Sent".
- **Card function first:** a function under `@cards.approval` for the tool takes the place of the agent's card.
- **A card that cannot be drawn:** the ready card with its buttons or its form stands there instead, also for a card without a button that answers. The reason goes to the logger `ag_ui_kit.client`.
- **Functions of the agent:** a button that [calls a function of the agent](catalog-functions.md) does not answer the question, and the chat says so.
- **Passwords:** the agent gets the text of a password box, and the saved conversation does not hold it.

AG-UI does not define a card in an interrupt. The place `metadata.a2ui_operations` follows an [open proposal of CopilotKit](https://github.com/CopilotKit/CopilotKit/pull/8979) and may change with it. The chat also reads the card from the `suspendPayload` of Mastra, and from a `message` that holds the changes as JSON.

---

## Answer to the Agent

The next run has the answers in `resume`, one entry for each interrupt:

| Answer | `status` | `payload` |
|---|---|---|
| Approve | `resolved` | `{"approved": true}` |
| Deny | `resolved` | `{"approved": false}`, with a `reason` when a box with this `id` in the card function has one |
| Send, in a form | `resolved` | the values, in the types of the schema |
| a button of an A2UI card | `resolved` | the `context` of the action, and its name as `action` |
| Cancel, or an expired question | `cancelled` | none |

`action` is left out when the schema of the interrupt allows no other property. A `ScriptedAgent` reads the answer in the same place:

```python title="docs/snippets/approvals/example.py:script" hl_lines="3"
def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
```

---

## Runnable Example

[`docs/snippets/approvals/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/approvals/example.py) holds the question with a card function, and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/approvals/example.py web
uv run --all-extras python docs/snippets/approvals/example.py terminal
```

[`agent_card.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/approvals/agent_card.py) in the same folder holds the A2UI card. It takes `agent` in a first terminal, then `web` or `terminal` in a second one.
