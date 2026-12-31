# Scripted Agents

`ScriptedAgent` plays an agent without a model, and the module `ag_ui_kit.client.scripted` holds its steps. [Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/index.md) shows both.

## ag_ui_kit.ScriptedAgent

```python
ScriptedAgent(
    runs, *, capabilities=None, delay=0.0, repeat=False
)
```

An agent that follows a script, one entry for each run.

A `ChatSession`, a channel and a test use it in place of an address. `app` serves the same script over HTTP.

Example

```python
agent = ScriptedAgent([
    [call_tool("list_orders", result=[{"id": 1042}]), say("One order is late.")],
    say("You are welcome."),
])
```

Prepare the script.

Parameters:

| Name           | Type                | Description                                                                                                                                                              | Default                          |
| -------------- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------- |
| `runs`         | `Iterable[Run]`     | What to do in each run: a step, a list of steps, or a function of the request that returns one of these. An answered approval or front-end tool starts a run of its own. | *required*                       |
| `capabilities` | \`AgentCapabilities | None\`                                                                                                                                                                   | What the agent says it supports. |
| `delay`        | `float`             | Seconds to wait before each event, to watch the text arrive.                                                                                                             | `0.0`                            |
| `repeat`       | `bool`              | Whether the first entry follows the last one. Without it, a run more than the script has is an error, so a test sees it.                                                 | `False`                          |

### app

```python
app
```

The script as an ASGI application, for example for `uvicorn.run(agent.app)`.

### inputs

```python
inputs = []
```

The requests so far, to check in a test.

### get_capabilities

```python
get_capabilities()
```

Return the capabilities given to the constructor.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |

### run

```python
run(run_input)
```

Play the next entry of the script.

Parameters:

| Name        | Type            | Description                           | Default    |
| ----------- | --------------- | ------------------------------------- | ---------- |
| `run_input` | `RunAgentInput` | The request, which is kept in inputs. | *required* |

Yields:

| Type                       | Description            |
| -------------------------- | ---------------------- |
| `AsyncIterator[BaseEvent]` | The events of the run. |

Raises:

| Type          | Description                                   |
| ------------- | --------------------------------------------- |
| `AgentError`  | The script has no more entries.               |
| `StreamError` | The events of an entry break a rule of AG-UI. |

## ag_ui_kit.client.scripted.say

```python
say(text)
```

Stream a text, word by word.

Parameters:

| Name   | Type  | Description                         | Default    |
| ------ | ----- | ----------------------------------- | ---------- |
| `text` | `str` | The text, with Markdown formatting. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.think

```python
think(text='')
```

Think before the answer, word by word.

Parameters:

| Name   | Type  | Description                                                     | Default |
| ------ | ----- | --------------------------------------------------------------- | ------- |
| `text` | `str` | The thoughts. Without them, the agent only says that it thinks. | `''`    |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.call_tool

```python
call_tool(name, arguments=None, *, result, error=None)
```

Call a tool of the agent and return its result.

Parameters:

| Name        | Type             | Description                            | Default                                          |
| ----------- | ---------------- | -------------------------------------- | ------------------------------------------------ |
| `name`      | `str`            | Name of the tool.                      | *required*                                       |
| `arguments` | \`dict[str, Any] | None\`                                 | The arguments of the call.                       |
| `result`    | `Any`            | What the tool returns, any JSON value. | *required*                                       |
| `error`     | \`str            | None\`                                 | Why the tool failed. The call then looks failed. |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.finish_tool

```python
finish_tool(result, *, name=None)
```

Return the result of a call from the run before, once the user approved it.

Parameters:

| Name     | Type  | Description                            | Default                                                                 |
| -------- | ----- | -------------------------------------- | ----------------------------------------------------------------------- |
| `result` | `Any` | What the tool returns, any JSON value. | *required*                                                              |
| `name`   | \`str | None\`                                 | Name of the tool, when the run before asked for more than one approval. |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.call_frontend_tool

```python
call_frontend_tool(name, arguments=None)
```

Call a tool of the interface. The run ends, and the next one has the result.

Parameters:

| Name        | Type             | Description                 | Default                    |
| ----------- | ---------------- | --------------------------- | -------------------------- |
| `name`      | `str`            | Name of the front-end tool. | *required*                 |
| `arguments` | \`dict[str, Any] | None\`                      | The arguments of the call. |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.ask_approval

```python
ask_approval(name, arguments=None, *, message=None)
```

Call a tool that needs the user's approval. The run ends with an interrupt.

Parameters:

| Name        | Type             | Description       | Default                    |
| ----------- | ---------------- | ----------------- | -------------------------- |
| `name`      | `str`            | Name of the tool. | *required*                 |
| `arguments` | \`dict[str, Any] | None\`            | The arguments of the call. |
| `message`   | \`str            | None\`            | What the user is asked.    |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.set_state

```python
set_state(state)
```

Send the whole shared state.

Parameters:

| Name    | Type  | Description                | Default    |
| ------- | ----- | -------------------------- | ---------- |
| `state` | `Any` | The state, any JSON value. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.patch_state

```python
patch_state(operations)
```

Change a part of the shared state.

Parameters:

| Name         | Type                   | Description                                                    | Default    |
| ------------ | ---------------------- | -------------------------------------------------------------- | ---------- |
| `operations` | `list[dict[str, Any]]` | A JSON Patch, such as [{"op": "remove", "path": "/orders/0"}]. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.show_activity

```python
show_activity(activity_type, content)
```

Report progress that is not part of the conversation.

Parameters:

| Name            | Type             | Description               | Default    |
| --------------- | ---------------- | ------------------------- | ---------- |
| `activity_type` | `str`            | The type of the activity. | *required* |
| `content`       | `dict[str, Any]` | What it holds.            | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.delegate

```python
delegate(
    name, steps, *, description="", error="", subagent_id=""
)
```

Let a sub-agent do some steps, which may hold another `delegate`.

Parameters:

| Name          | Type   | Description                                                      | Default                                                         |
| ------------- | ------ | ---------------------------------------------------------------- | --------------------------------------------------------------- |
| `name`        | `str`  | Name of the sub-agent.                                           | *required*                                                      |
| `steps`       | \`Step | Sequence[Step]\`                                                 | What it does. After a step that asks for an approval, it waits. |
| `description` | `str`  | What the sub-agent is for.                                       | `''`                                                            |
| `error`       | `str`  | Why it fails after its steps. Without it, it succeeds.           | `''`                                                            |
| `subagent_id` | `str`  | Its id. With the id of a sub-agent that waits, that one goes on. | `''`                                                            |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## ag_ui_kit.client.scripted.report_usage

```python
report_usage(
    input_tokens=None,
    output_tokens=None,
    *,
    model=None,
    provider=None,
    **parts,
)
```

Say at the end of the run how many tokens it took, with those of its sub-agents.

Parameters:

| Name            | Type  | Description | Default                                                                                                      |
| --------------- | ----- | ----------- | ------------------------------------------------------------------------------------------------------------ |
| `input_tokens`  | \`int | None\`      | What the model read. None leaves the count out.                                                              |
| `output_tokens` | \`int | None\`      | What the model wrote.                                                                                        |
| `model`         | \`str | None\`      | Name of the model.                                                                                           |
| `provider`      | \`str | None\`      | Name of its provider.                                                                                        |
| `**parts`       | \`int | None\`      | The other counts of AG-UI: total_tokens, reasoning_tokens, cached_input_tokens and cache_write_input_tokens. |

Returns:

| Type   | Description                                                       |
| ------ | ----------------------------------------------------------------- |
| `Step` | The step. A second one in a run adds the tokens of another model. |

## ag_ui_kit.client.scripted.fail

```python
fail(message)
```

End the run with an error of the agent.

Parameters:

| Name      | Type  | Description      | Default    |
| --------- | ----- | ---------------- | ---------- |
| `message` | `str` | What went wrong. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |
