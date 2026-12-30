# Testing

A test calls no language model, because a model answers in other words each time and costs money. The interface is tested with a scripted agent, and the agent with a scripted model.

- [Test the Interface](#test-the-interface)
- [Steps of a Script](#steps-of-a-script)
- [Test the Agent](#test-the-agent)
- [Check a Stream](#check-a-stream)

## Test the Interface

`ScriptedAgent` takes one entry for each run. `ChatSession` is the chat without a screen: `session.items` is what a channel draws, and `session.status` is `idle`, `running` or `waiting`. These tests need pytest-asyncio with `asyncio_mode = "auto"`:

<!-- code: docs/snippets/test-an-interface/test_orders.py -->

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
