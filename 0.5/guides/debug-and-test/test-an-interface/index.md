# Test an Interface

ag-ui-kit has three parts for tests: `ScriptedAgent` plays an agent without a model, `ChatSession` is the chat without a screen, and `ag-ui-kit check` finds the events of a saved answer that break a rule of AG-UI. None of them calls a model. This guide builds on [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) and [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md).

______________________________________________________________________

## Scripted Agent

`ScriptedAgent` takes a list with one entry for each run. An entry is a step, a list of steps, or a function that takes the `RunAgentInput` and returns one of these. It stands in place of the address in `web.run`, `terminal.run` and `ChatSession`.

| Option or attribute | Default | What it does                                                                                                |
| ------------------- | ------- | ----------------------------------------------------------------------------------------------------------- |
| `repeat`            | `False` | Whether the first entry follows the last one. Without it, a run more than the script has ends with an error |
| `delay`             | `0.0`   | Seconds before each event, to watch a text arrive                                                           |
| `capabilities`      | `None`  | What the agent says it supports                                                                             |
| `inputs`            |         | The requests so far, to check in a test                                                                     |
| `app`               |         | The same script as an ASGI application, for a test over HTTP                                                |

The steps come from `ag_ui_kit.client.scripted`:

| Step                                                   | What the agent does                                                                                                     |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| `say(text)`, `think(text)`                             | streams an answer, or its thoughts                                                                                      |
| `call_tool(name, arguments, result=...)`               | calls a tool of its own. `error="..."` makes the call fail                                                              |
| `call_frontend_tool(name, arguments)`                  | calls a [front-end tool](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/front-end-tools/index.md), and ends the run |
| `ask_approval(name, arguments)`, `finish_tool(result)` | asks for an approval, and returns the result in the next run                                                            |
| `set_state(state)`, `patch_state(operations)`          | sends the [shared state](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md), or a change of it   |
| `show_activity(type, content)`                         | sends an activity                                                                                                       |
| `delegate(name, steps)`                                | lets a [sub-agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md) do some steps            |
| `report_usage(input_tokens, output_tokens)`            | reports the tokens at the end of the run                                                                                |
| `fail(message)`                                        | ends the run with an error                                                                                              |

______________________________________________________________________

## Tests with a Session

`session.items` of a `ChatSession` is what a channel draws, from top to bottom. This test compares the card with the result of the tool:

```python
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

The answer to an approval starts a run of its own, so the script has a second entry. The buttons have the ids `approve` and `deny`:

```python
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

______________________________________________________________________

## Tests with a Channel

A channel checks the boxes of a card before it takes a click, which a `ChatSession` alone does not. `ChatApp` of `ag_ui_kit.terminal` is the chat of the terminal, and `run_test` starts it without a screen. The web follows the same rules:

```python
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

A function in `actions` runs only after the check, so it needs no check of its own.

______________________________________________________________________

## Tests of an Agent

An agent runs without its model too. In Pydantic AI, a `FunctionModel` with a `stream_function` takes the place of the model, because the AG-UI adapter streams the answer. The [examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md) are tested this way. `HttpAgent(url, transport=httpx.ASGITransport(app))` reaches the application of the agent without a server.

______________________________________________________________________

## Check a Stream

`ag-ui-kit check` reads the Server-Sent Events of one run from a file and checks them against the rules of AG-UI. This file has two mistakes, a text without its start and a tool call without its end:

```text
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

The last lines name each broken rule and the number of its event. A tool call without a result is not an error by itself, because the chat answers the calls of its own tools.

| Exit code | Meaning                      |
| --------- | ---------------------------- |
| 0         | The stream follows the rules |
| 1         | A rule is broken             |
| 2         | The file cannot be read      |

`--json` prints the result as a JSON document, and `check_stream(text)` returns it in Python. This request saves the answer of a running agent. It runs the agent, its tools and its model:

```bash
curl --no-buffer http://127.0.0.1:8000/ \
  -H "content-type: application/json" \
  -d '{"threadId": "t1", "runId": "r1", "state": {}, "messages": [{"id": "m1", "role": "user", "content": "Which orders are late?"}], "tools": [], "context": [], "forwardedProps": {}}' \
  > answer.sse
```

The [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md) saves the events of a run from the chat.

______________________________________________________________________

## Runnable Example

`docs/snippets/test-an-interface/test_orders.py` holds the three tests. They need pytest with pytest-asyncio:

```bash
uv run --all-extras pytest docs/snippets/test-an-interface/test_orders.py -q
```

```text
3 passed
```

______________________________________________________________________

## Full Files

test_orders.py

```python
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

broken.sse

```text
data: {"type": "RUN_STARTED", "threadId": "t1", "runId": "r1"}

data: {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "list_orders"}

data: {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": "{}"}

data: {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m1", "delta": "3 are late."}

data: {"type": "RUN_FINISHED", "threadId": "t1", "runId": "r1"}
```
