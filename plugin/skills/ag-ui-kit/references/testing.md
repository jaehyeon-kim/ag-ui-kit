# Testing

A test calls no language model, because a model answers in other words each time and costs money. The interface is tested with a scripted agent, and the agent with a scripted model.

- [Test the Interface](#test-the-interface)
- [Steps of a Script](#steps-of-a-script)
- [Test the Agent](#test-the-agent)
- [Check a Stream](#check-a-stream)

## Test the Interface

`ScriptedAgent` takes one entry for each run. `ChatSession` is the chat without a screen: `session.items` is what a channel draws, and `session.status` is `idle`, `running` or `waiting`. These tests need pytest-asyncio with `asyncio_mode = "auto"`:

```python
# docs/snippets/test-an-interface/test_orders.py
"""Tests the orders table, the approval and a form without a model or a screen."""

from ag_ui_kit import (
    Button,
    Card,
    ChatSession,
    ComponentRegistry,
    DateInput,
    Interaction,
    ScriptedAgent,
    Table,
)
from ag_ui_kit.client.scripted import ask_approval, call_tool, say
from ag_ui_kit.terminal import ChatApp

cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    """Draw the orders that the tool returned."""
    return Card(widgets=[Table.from_records(result)])


async def test_the_orders_become_a_table():
    """The numbers of the card are those of the tool."""
    result = [{"id": 1042, "days_late": 5}]
    agent = ScriptedAgent([[call_tool("list_orders", result=result), say("One.")]])
    session = ChatSession(agent, cards=cards)

    await session.send("Which orders are late?")

    _question, tool, answer = session.items
    assert tool.card.widgets[0].rows == [[1042, 5]]
    assert answer.text == "One."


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

An answered approval and a front-end tool start a run of their own, so the script has an entry for it. `agent.inputs` holds what each run received. The buttons of an approval have the ids `approve` and `deny`.

The chat checks the boxes of a card before it takes a click. `session.interact` does not, so the last test presses the buttons in a `ChatApp` without a screen. It needs the extra `terminal`, also when the chat runs on the web.

To see the interface with the same script, pass the agent in place of an address: `web.run(agent, cards=cards)`. With `repeat=True` the script starts again after its last entry.

## Steps of a Script

The steps come from `ag_ui_kit.client.scripted`:

| Step | What the agent does |
|---|---|
| `say(text)` | streams a text |
| `think(text)` | streams what it thinks before it answers |
| `call_tool(name, arguments, result=...)` | calls its own tool and returns the result; with `error="..."` the call fails |
| `ask_approval(name, arguments)` | calls a tool that waits for the user; ends the run |
| `finish_tool(result)` | returns the result of the call that the user approved, in the next run |
| `call_frontend_tool(name, arguments)` | calls a tool of the interface; ends the run |
| `set_state(state)` | sends the whole shared state |
| `patch_state(operations)` | changes a part of the state with a JSON Patch |
| `show_activity(activity_type, content)` | reports progress |
| `delegate(name, steps)` | does the steps as a sub-agent with that name |
| `report_usage(input_tokens, output_tokens)` | reports the tokens at the end of the run |
| `fail(message)` | ends the run with an error |

An entry is a step, a list of steps, or a function that takes the request and returns one of these.

## Test the Agent

In Pydantic AI, `FunctionModel` answers from a function. The AG-UI adapter streams, so it needs `stream_function`, as in the whole agent of [pydantic-ai.md](pydantic-ai.md#a-whole-agent). A function yields text, or a tool call as `{0: DeltaToolCall("list_orders", "{}")}`. Do not use `TestModel` for this, because it calls every tool with made-up arguments. `models.ALLOW_MODEL_REQUESTS = False` blocks every real model in a test run.

A `ChatSession` reaches the agent's application without a server, through `HttpAgent` and a transport of httpx:

```python
import httpx

from ag_ui_kit import ChatSession, HttpAgent
from agent import app

agent = HttpAgent("http://agent/", transport=httpx.ASGITransport(app=app))
session = ChatSession(agent, cards=cards)
```

## Check a Stream

Save one answer of the agent, then check it:

```bash
curl -N http://127.0.0.1:8000/ \
  -H "content-type: application/json" \
  -d '{"threadId": "t1", "runId": "r1", "state": {}, "messages": [{"id": "m1", "role": "user", "content": "Which orders are late?"}], "tools": [], "context": [], "forwardedProps": {}}' \
  > answer.sse
ag-ui-kit check answer.sse
```

The request runs the agent, its tools and its model. The result names each broken rule with the number of its event, counted from 1. In a test, `check_stream(text)` of `ag_ui_kit` returns the same result, with `valid` and `errors`.
