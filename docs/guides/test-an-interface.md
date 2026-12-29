# Test an Interface

A language model answers in other words each time and costs money, so a test should not call one. This guide tests a card, an approval and a form of a shop with a scripted agent. It builds on [Cards and Widgets](cards-and-widgets.md) and [Approvals](approvals.md).

## Test a Card

A `ScriptedAgent` does the same in every test. Its list has one entry for each run, and each entry is a list of steps such as `call_tool` and `say`. A `ChatSession` is the chat without a screen:

```python title="docs/snippets/test-an-interface/test_orders.py:card"
async def test_the_orders_become_a_table():
    """The numbers of the card are those of the tool."""
    result = [{"id": 1042, "days_late": 5}]
    agent = ScriptedAgent([[call_tool("list_orders", result=result), say("One.")]])
    session = ChatSession(agent, cards=cards)

    await session.send("Which orders are late?")

    _question, tool, answer = session.items
    assert tool.card.widgets[0].rows == [[1042, 5]]
    assert answer.text == "One."
```

`session.items` is what a channel draws, from top to bottom.

## Test an Approval

The user's answer starts a run of its own, so the script has a second entry. `agent.inputs` holds what each run received:

```python title="docs/snippets/test-an-interface/test_orders.py:approval"
async def test_deny_reaches_the_agent():
    """The second run brings the user's answer."""
    agent = ScriptedAgent(
        [ask_approval("cancel_order", {"order_id": 1042}), say("OK.")]
    )
    session = ChatSession(agent)

    await session.send("Cancel order 1042.")
    assert session.status == "waiting"
    approval = session.items[-1]
    await session.interact(Interaction(item_id=approval.id, widget_id="deny"))

    assert agent.inputs[1].resume[0].payload == {"approved": False}
```

The buttons have the ids `approve` and `deny`.

## Test a Form

The chat checks the boxes of a card before it takes a click, so a `ChatSession` alone does not test that. Press the buttons in a `ChatApp` of `ag_ui_kit.terminal`, the chat of the terminal, which `run_test` starts without a screen. The chat on the web follows the same rules:

```python title="docs/snippets/test-an-interface/test_orders.py:form"
@cards.tool("plan_form")
def plan_form(result):
    """Ask for the day of the next shift."""
    return Card(
        widgets=[
            DateInput(id="day", label="Day", required=True),
            Button(id="plan", label="Plan"),
            Button(id="cancel", label="Cancel", checks=False),
        ]
    )


async def plan(interaction, session):
    """Send the day, because a button alone sends only its label."""
    await session.send(f"Plan the shift of {interaction.values['day']}.")


async def test_only_cancel_works_without_a_day():
    """The chat keeps the click on Plan back, so the agent gets no run."""
    agent = ScriptedAgent([call_tool("plan_form", result="shown"), say("OK.")])
    app = ChatApp(agent, cards=cards, actions={"plan": plan})

    async with app.run_test() as pilot:
        await app.session.send("Plan the next shift.")
        await pilot.pause()
        buttons = {str(button.label): button for button in app.query("CardButton")}

        buttons["Plan"].press()
        await pilot.pause()
        assert len(agent.inputs) == 1

        buttons["Cancel"].press()
        await pilot.pause()
        assert agent.inputs[1].messages[-1].content == "Cancel"
```

The function of a button in `actions` runs only after the check, so the function needs no check of its own.

## Test the Agent Too

The other side is an agent that runs without its model. In Pydantic AI, that is a `FunctionModel` with a `stream_function`, because the AG-UI adapter streams the model's answer. The four [examples](../examples/index.md) are tested this way.

## Find the Event That Breaks a Rule

When a chat stops with an error of the protocol, save the agent's answer and check it. This one has two mistakes: a text without its start, and a tool call without its end:

```text title="docs/snippets/test-an-interface/broken.sse"
data: {"type": "RUN_STARTED", "threadId": "t1", "runId": "r1"}

data: {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "list_orders"}

data: {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": "{}"}

data: {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m1", "delta": "3 are late."}

data: {"type": "RUN_FINISHED", "threadId": "t1", "runId": "r1"}
```

```bash
ag-ui-kit check docs/snippets/test-an-interface/broken.sse
```

```text
Events:
  RUN_STARTED           1
  TOOL_CALL_START       1
  TOOL_CALL_ARGS        1
  TEXT_MESSAGE_CONTENT  1
  RUN_FINISHED          1
Run ended: success
Tool call without a result: list_orders (c1)
Error: event 4: Cannot send 'TEXT_MESSAGE_CONTENT': No active text message found with ID 'm1'
Error: event 5: Cannot send 'RUN_FINISHED' while tool calls are still active: c1
```

The last lines name each broken rule and the number of its event. A tool call without a result is not an error by itself, because the interface answers the calls of its own tools. The command ends with exit code 1 when it finds an error, so a CI job can use it.

This request saves an answer of your own agent. It runs the agent, its tools and its model:

```bash
curl --no-buffer http://127.0.0.1:8000/ \
  -H "content-type: application/json" \
  -d '{"threadId": "t1", "runId": "r1", "state": {}, "messages": [{"id": "m1", "role": "user", "content": "Which orders are late?"}], "tools": [], "context": [], "forwardedProps": {}}' \
  > answer.sse
```

## Runnable Example

[`docs/snippets/test-an-interface/test_orders.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/test-an-interface/test_orders.py) holds the three tests. They need pytest with pytest-asyncio:

```bash
uv run --all-extras pytest docs/snippets/test-an-interface/test_orders.py -q
```

```text
3 passed
```
