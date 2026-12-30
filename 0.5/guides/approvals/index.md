# Approvals

An **approval** is a question of the agent that the user answers in the chat before the run goes on. The agent ends its run with an AG-UI **interrupt**, the chat shows the question as a card, and the answer starts the next run. The chat needs no setting for it. This guide builds on [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md) and [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/index.md).

______________________________________________________________________

## Tools That Ask First

In Pydantic AI, `requires_approval=True` stops the run before the tool starts:

```python
@agent.tool(requires_approval=True)
def cancel_order(
    ctx: RunContext[StateDeps[ShopState]], order_id: int
) -> ToolReturn[str]:
    """Cancel one order. A person approves each call before it runs."""
    if order_id not in ORDERS:
        raise ModelRetry(f"There is no order {order_id}.")
    cancelled = ORDERS[order_id].model_copy(update={"status": "cancelled"})
    ORDERS[order_id] = cancelled
    state = ctx.deps.state
    state.orders = [cancelled if o.id == order_id else o for o in state.orders]
    return ToolReturn(f"Order {order_id} is cancelled.", metadata=[snapshot(ctx)])
```

The `output_type` of the agent needs `DeferredToolRequests`, so that a run can end with a question:

```python
agent = Agent(
    os.environ.get("LLM_MODEL") or "ollama:qwen3.5:4b",
    name="shop_assistant",
    deps_type=StateDeps[ShopState],
    # DeferredToolRequests lets a run end with a question for the user
    output_type=[str, DeferredToolRequests],
    instructions=(
        "You help the staff of a shop with its orders. "
        "The interface shows the orders as a table, so answer in one short sentence and "
        "do not repeat them. "
        "To cancel an order, call cancel_order at once: the interface asks for the "
        "approval, so never ask for it yourself."
    ),
    # The model is looked up when the first message arrives
    defer_model_check=True,
)
```

The first argument names the model. One of Ollama also needs the variable `OLLAMA_BASE_URL`, such as `http://127.0.0.1:11434/v1`.

The endpoint keeps the conversation in a store of Pydantic AI. The next run brings only the answer of the user, and the store has the call that waits for it:

```python
# Keeps the messages of each thread on this side. A resumed run then continues from the
# call that the agent really made, and not from what a client sends back.
conversations = InMemoryConversationStore()


async def run(request: Request) -> Response:
    """Answer one AG-UI run."""
    return await AGUIAdapter.dispatch_request(
        request,
        agent=agent,
        deps=StateDeps(ShopState()),
        conversation_store=conversations,
        # The store counts the requests of the whole conversation, and the default
        # limit of 50 would end a long one
        usage_limits=UsageLimits(request_limit=1000),
    )


app = Starlette(routes=[Route("/", run, methods=["POST"])])
```

`InMemoryConversationStore` forgets the conversations when the agent stops.

### Tools of an MCP Server

A toolset of an MCP server has `.approval_required()` instead. It takes a function that picks the calls to ask about, and `.filtered()` leaves out the tools that the agent must not have:

```python
# `server` is a server of the MCP SDK in the same program. An address works too, such
# as MCPToolset("https://example.com/mcp")
stock = MCPToolset(server, process_tool_call=record)
allowed = stock.filtered(lambda ctx, tool: tool.name != "delete_item")

agent = Agent(
    FunctionModel(stream_function=answer),
    deps_type=StateDeps[Shop],
    output_type=[str, DeferredToolRequests],
    toolsets=[
        allowed.approval_required(lambda ctx, tool, args: tool.name == "order_item")
    ],
)
```

`process_tool_call` is optional. This function sends each result to the chat as [shared state](https://jaehyeon.me/ag-ui-kit/latest/guides/shared-state/index.md), so a card changes when the stock does:

```python
class Shop(BaseModel):
    """What the interface shows."""

    stock: dict[str, int] = {}


async def record(ctx, call_tool, name, args):
    """Call a tool of the server, and send its result to the interface as state."""
    result = await call_tool(name, args)
    ctx.deps.state.stock = result
    changed = StateSnapshotEvent(snapshot=ctx.deps.state.model_dump())
    return ToolReturn(result, metadata=[changed])
```

### Other Frameworks

[Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/#features-to-switch-on) names the setting of the other frameworks. A [front-end tool](https://jaehyeon.me/ag-ui-kit/latest/guides/front-end-tools/index.md) asks with its own option.

______________________________________________________________________

## Card of an Approval

Without a card function, the card shows the name of the tool, its arguments and the buttons Approve and Deny. `@cards.approval` registers a function for one tool. It takes the arguments, and the buttons stand below the card that it returns:

```python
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

- **While a question is open:** the message box is locked. Several questions of one run are answered one by one, and the next run starts after the last answer.
- **Cancel:** Escape in the terminal and the stop button on the web cancel every open question.
- **Expiry:** an answer after the `expires_at` of the interrupt counts as cancelled.
- **Hidden order of letters:** Unicode marks that reverse the order of a text are removed, so a question shows the text that the tool gets.

______________________________________________________________________

## Forms

An interrupt can hold a JSON Schema for its answer, as `response_schema`. The card then has a field for each property, with the buttons Send and Cancel:

| Property                        | Field                                |
| ------------------------------- | ------------------------------------ |
| `enum`, or `boolean`            | a list of the values                 |
| `array` or `object`             | a box for JSON, such as `["a", "b"]` |
| `integer`, `number` or `string` | a box                                |

`title` is the label, `description` the text in an empty box, and `default` the first value. Send refuses an empty field that the schema requires, and a value of the wrong type, and names the field. A schema whose only required property is `approved` has the buttons Approve and Deny instead of a form.

______________________________________________________________________

## A2UI Card of the Agent

An agent can send the card of its question as [A2UI](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md). The chat draws it with the option `a2ui`:

```python
options = {
    "title": "Shop Assistant",
    "a2ui": A2UI(),
    "suggestions": ["Cancel order 1042."],
}
```

The changes that make the card stand in the `metadata` of the interrupt, under `a2ui_operations`. In Pydantic AI, `ApprovalRequired` takes them:

```python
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

```python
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
        {"id": "text", "component": "Text", "text": f"Order {order_id} cost $48."},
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

- **What stays above the card:** the name of the tool and its arguments, then the line "Made by the agent". Below the card, the chat adds a Cancel button.
- **Result of a button:** `approved: true` shows "Approved", `approved: false` shows "Denied", and a `context` without `approved` shows "Sent".
- **Card function first:** a function under `@cards.approval` for the tool takes the place of the agent's card.
- **A card that cannot be drawn:** the ready card with its buttons or its form stands there instead, also for a card without a button that answers. The reason goes to the logger `ag_ui_kit.client`.
- **Functions of the agent:** a button that [calls a function of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/catalog-functions/index.md) does not answer the question, and the chat says so.
- **Passwords:** the agent gets the text of a password box, and the saved conversation does not hold it.

AG-UI does not define a card in an interrupt. The place `metadata.a2ui_operations` follows an [open proposal of CopilotKit](https://github.com/CopilotKit/CopilotKit/pull/8979) and may change with it. The chat also reads the card from the `suspendPayload` of Mastra, and from a `message` that holds the changes as JSON.

______________________________________________________________________

## Answer to the Agent

The next run has the answers in `resume`, one entry for each interrupt:

| Answer                         | `status`    | `payload`                                                                                     |
| ------------------------------ | ----------- | --------------------------------------------------------------------------------------------- |
| Approve                        | `resolved`  | `{"approved": true}`                                                                          |
| Deny                           | `resolved`  | `{"approved": false}`, with a `reason` when a box with this `id` in the card function has one |
| Send, in a form                | `resolved`  | the values, in the types of the schema                                                        |
| a button of an A2UI card       | `resolved`  | the `context` of the action, and its name as `action`                                         |
| Cancel, or an expired question | `cancelled` | none                                                                                          |

`action` is left out when the schema of the interrupt allows no other property. A `ScriptedAgent` reads the answer in the same place:

```python
def after_answer(run_input):
    """Run the tool or not, from the answer that the second run brings."""
    if run_input.resume[0].payload["approved"]:
        return [finish_tool("cancelled"), say("Order 1042 is cancelled.")]
    return say("I left order 1042 as it is.")


agent = ScriptedAgent(
    [ask_approval("cancel_order", {"order_id": 1042}), after_answer], repeat=True
)
```

______________________________________________________________________

## Runnable Example

[`docs/snippets/approvals/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/approvals/example.py) holds the question with a card function, and takes the channel to open:

```bash
uv run --all-extras python docs/snippets/approvals/example.py web
uv run --all-extras python docs/snippets/approvals/example.py terminal
```

Two more files of the folder take `agent` in a first terminal, then `web` or `terminal` in a second one:

- [`agent_card.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/approvals/agent_card.py) holds the A2UI card
- [`mcp_tools.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docs/snippets/approvals/mcp_tools.py) holds the tools of an MCP server

The [Docker image](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/index.md) runs [`docker/shop_agent.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.5.0/docker/shop_agent.py) with a language model.
