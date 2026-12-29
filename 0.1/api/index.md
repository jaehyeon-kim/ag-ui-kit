# Python API

This page is built from the docstrings of ag-ui-kit. The [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/index.md) show how the parts work together.

## Client

A conversation with an agent, without a user interface.

## `ag_ui_kit.ChatSession(agent, *, title=None, cards=None, components=None, tools=(), suggestions=(), context=None, actions=None, state=None, headers=None, labels=None, message_actions=None, on_rating=None, on_error=None)`

One conversation with an agent.

It posts the runs, keeps the messages and the state, runs front-end tools and asks for approvals. `items` is what a channel shows.

Example

```python
session = ChatSession("http://127.0.0.1:8000/")
await session.send("Which orders are late?")
for item in session.items:
    print(item)
```

Prepare a conversation. Nothing is sent before the first message.

Parameters:

| Name              | Type                           | Description                                                                       | Default                                                                                                                                                                  |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `agent`           | \`str                          | Agent\`                                                                           | Address of an AG-UI agent, or an agent such as ScriptedAgent.                                                                                                            |
| `title`           | \`str                          | None\`                                                                            | Title of the chat. Without it, the name the agent's capabilities give.                                                                                                   |
| `cards`           | \`ComponentRegistry            | None\`                                                                            | Functions that turn a result, a state or an activity into a card.                                                                                                        |
| `components`      | \`ComponentRegistry            | None\`                                                                            | Functions that draw with the toolkit of one channel instead.                                                                                                             |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                               | `()`                                                                                                                                                                     |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. | `()`                                                                                                                                                                     |
| `context`         | \`Mapping[str, Any]            | None\`                                                                            | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                              |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                            | Functions of an interaction and the session, by the id of the button that starts them. A click without one sends the value or label of the button as the user's message. |
| `state`           | `Any`                          | The shared state the conversation starts from.                                    | `None`                                                                                                                                                                   |
| `headers`         | \`Mapping[str, str]            | None\`                                                                            | Headers for every request to an address, such as an authorization.                                                                                                       |
| `labels`          | \`Labels                       | None\`                                                                            | The texts of the interface, for another language.                                                                                                                        |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                            | Functions of an answer and the session, by the label of the button that each answer shows for them.                                                                      |
| `on_rating`       | \`MessageHandler               | None\`                                                                            | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                                   |
| `on_error`        | \`ErrorHandler                 | None\`                                                                            | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                         |

Raises:

| Type         | Description                                                                             |
| ------------ | --------------------------------------------------------------------------------------- |
| `ValueError` | headers is given with an agent that is not an address, or two tools have the same name. |

### `items = []`

What the chat shows, from top to bottom.

### `labels = labels or Labels()`

The texts of the interface.

### `message_actions = dict(message_actions or {})`

The functions of the application for an answer, by label.

### `messages`

The messages of the conversation, as AG-UI holds them.

### `on_rating = on_rating`

Takes a rated answer. None hides the rating.

### `state`

The shared state as the last event left it.

### `suggestions = []`

The messages to offer now, empty while a run goes.

### `thread_id = str(uuid4())`

The AG-UI thread, one for each session.

### `add_listener(listener)`

Tell a listener about every change from now on.

Parameters:

| Name       | Type              | Description                                                | Default    |
| ---------- | ----------------- | ---------------------------------------------------------- | ---------- |
| `listener` | `SessionListener` | The listener. Its methods are awaited one after the other. | *required* |

### `can_act_on(item)`

Tell whether an item is an answer that the user can copy, rate or ask for again.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | An item of the chat. | *required* |

Returns:

| Type   | Description                                      |
| ------ | ------------------------------------------------ |
| `bool` | True for a complete answer while no run goes on. |

### `close()`

Stop the run that is going, without telling the agent or the listeners.

### `interact(interaction)`

Take what the user did with a widget.

Parameters:

| Name          | Type          | Description                                      | Default    |
| ------------- | ------------- | ------------------------------------------------ | ---------- |
| `interaction` | `Interaction` | The item, the widget and the values of its card. | *required* |

Raises:

| Type            | Description                                                        |
| --------------- | ------------------------------------------------------------------ |
| `ChatBusyError` | A run is going, or an approval is open and this is not its answer. |

### `rate(message_id, rating)`

Keep what the user thinks of an answer, and tell the application.

Parameters:

| Name         | Type                    | Description | Default                                                      |
| ------------ | ----------------------- | ----------- | ------------------------------------------------------------ |
| `message_id` | `str`                   | The answer. | *required*                                                   |
| `rating`     | \`Literal['up', 'down'] | None\`      | up for a good one, down for a bad one, None to take it back. |

Raises:

| Type         | Description            |
| ------------ | ---------------------- |
| `ValueError` | No answer has this id. |

### `regenerate(message_id=None)`

Ask for an answer again. The old one and all that followed it are taken away.

The shared state stays as it is, and what a tool did is not undone.

Parameters:

| Name         | Type  | Description | Default                               |
| ------------ | ----- | ----------- | ------------------------------------- |
| `message_id` | \`str | None\`      | The answer. Without it, the last one. |

Raises:

| Type            | Description                                      |
| --------------- | ------------------------------------------------ |
| `ChatBusyError` | A run is going or an approval is open.           |
| `ValueError`    | No message of the user stands before the answer. |

### `remove_listener(listener)`

Stop telling a listener.

Parameters:

| Name       | Type              | Description                                        | Default    |
| ---------- | ----------------- | -------------------------------------------------- | ---------- |
| `listener` | `SessionListener` | The listener. One that was never added is ignored. | *required* |

### `retry()`

Start the run again that ended with an error.

What the run did before the error stays, so a tool that has its result is not called a second time.

Raises:

| Type            | Description                             |
| --------------- | --------------------------------------- |
| `ChatBusyError` | A run is going or an approval is open.  |
| `ValueError`    | The last run did not end with an error. |

### `run_message_action(label, message_id)`

Run a function of the application for an answer.

Parameters:

| Name         | Type  | Description                                     | Default    |
| ------------ | ----- | ----------------------------------------------- | ---------- |
| `label`      | `str` | The label of the button, as in message_actions. | *required* |
| `message_id` | `str` | The answer.                                     | *required* |

Raises:

| Type         | Description                                         |
| ------------ | --------------------------------------------------- |
| `ValueError` | No answer has this id, or no action has this label. |

### `send(text)`

Send a message of the user and follow the run until it ends or asks something.

Parameters:

| Name   | Type  | Description                            | Default    |
| ------ | ----- | -------------------------------------- | ---------- |
| `text` | `str` | The message. An empty one is not sent. | *required* |

Raises:

| Type            | Description                            |
| --------------- | -------------------------------------- |
| `ChatBusyError` | A run is going or an approval is open. |

### `set_state(state)`

Replace the shared state, which the agent receives with the next run.

Parameters:

| Name    | Type  | Description                    | Default    |
| ------- | ----- | ------------------------------ | ---------- |
| `state` | `Any` | The new state, any JSON value. | *required* |

### `start()`

Ask the agent for its capabilities and work out the first suggestions.

`send` does this when it was not done before.

### `stop()`

Stop the run that is going, or cancel the approvals that are open.

AG-UI wants an answer to every interrupt, so cancelled approvals go to the agent, which may then say something about them.

### `tool_groups()`

List the tool calls that a channel shows as one line.

A group is two or more calls in a row. A call with a card or a component of the application, and one that waits for the user or was denied, stands on its own.

Returns:

| Type              | Description                     |
| ----------------- | ------------------------------- |
| `list[ToolGroup]` | The groups, from top to bottom. |

## `ag_ui_kit.Agent`

Bases: `Protocol`

What a chat needs of an agent. `HttpAgent` and `ScriptedAgent` have it.

### `get_capabilities()`

Return what the agent says it supports.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |

### `run(run_input)`

Start a run and yield its events.

Parameters:

| Name        | Type            | Description                                                     | Default    |
| ----------- | --------------- | --------------------------------------------------------------- | ---------- |
| `run_input` | `RunAgentInput` | The thread, its messages, the tools, the state and the context. | *required* |

Returns:

| Type                       | Description                                   |
| -------------------------- | --------------------------------------------- |
| `AsyncIterator[BaseEvent]` | The events, checked and with chunks expanded. |

## `ag_ui_kit.HttpAgent(url, *, headers=None, capabilities=None, capabilities_url=None, transport=None, warn=None)`

An AG-UI agent behind an HTTP address.

Example

```python
agent = HttpAgent("http://127.0.0.1:8000/")
async for event in agent.run(run_input):
    print(event.type)
```

Describe the agent. Nothing is sent before the first run.

Parameters:

| Name               | Type                 | Description                            | Default                                                                                                                          |
| ------------------ | -------------------- | -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `url`              | `str`                | Address of the agent's AG-UI endpoint. | *required*                                                                                                                       |
| `headers`          | \`Mapping[str, str]  | None\`                                 | Headers for every request, such as an authorization.                                                                             |
| `capabilities`     | \`AgentCapabilities  | None\`                                 | What the agent supports, when the application knows it.                                                                          |
| `capabilities_url` | \`str                | None\`                                 | Address that answers with the capabilities as JSON. AG-UI defines their shape and no address, so the agent has to name one.      |
| `transport`        | \`AsyncBaseTransport | None\`                                 | Transport of httpx, such as httpx.ASGITransport(app) in a test.                                                                  |
| `warn`             | \`Warn               | None\`                                 | Called with a sentence for each part of a stream that is left out. Without it, the sentence goes to the logger ag_ui_kit.client. |

Raises:

| Type         | Description                                          |
| ------------ | ---------------------------------------------------- |
| `AgentError` | The address does not start with http:// or https://. |

### `fetch(run_input)`

Post a run and return its stream as text, without checking it.

Parameters:

| Name        | Type            | Description                                                     | Default    |
| ----------- | --------------- | --------------------------------------------------------------- | ---------- |
| `run_input` | `RunAgentInput` | The thread, its messages, the tools, the state and the context. | *required* |

Returns:

| Type  | Description                                                      |
| ----- | ---------------------------------------------------------------- |
| `str` | The Server-Sent Events as the agent sent them, for check_stream. |

Raises:

| Type          | Description                                                        |
| ------------- | ------------------------------------------------------------------ |
| `AgentError`  | The agent cannot be reached, or it refused the run.                |
| `StreamError` | The connection breaks, or the answer passes the limit on its size. |

### `get_capabilities()`

Return what the agent says it supports.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |
| \`AgentCapabilities | None\`      |
| \`AgentCapabilities | None\`      |

### `run(run_input)`

Post a run and yield its events as they arrive.

Parameters:

| Name        | Type            | Description                                                     | Default    |
| ----------- | --------------- | --------------------------------------------------------------- | ---------- |
| `run_input` | `RunAgentInput` | The thread, its messages, the tools, the state and the context. | *required* |

Yields:

| Type                       | Description                                   |
| -------------------------- | --------------------------------------------- |
| `AsyncIterator[BaseEvent]` | The events, checked and with chunks expanded. |

Raises:

| Type          | Description                                                     |
| ------------- | --------------------------------------------------------------- |
| `AgentError`  | The agent cannot be reached, or it refused the run.             |
| `StreamError` | The stream breaks a rule of AG-UI, or ends before the run does. |

## `ag_ui_kit.Labels(*, welcome='How can I help?', hint='', placeholder='Write a message', message='Message', send='Send', stop='Stop', working='The agent is working.', press_to_stop='Press {key} to stop it.', waiting='Answer the question above, or press {key} to cancel it.', busy_running='The agent is still answering. Wait or stop it first.', busy_waiting='The agent waits for an answer. Give it first.', stopped='Stopped', agent_stopped='The agent stopped the run', run_ended='The run ended before the result.', try_again='Try again', copy='Copy', copied='Copied', copy_code='Copy the code', regenerate='Answer again', good_answer='Good answer', bad_answer='Bad answer', newest_message='Go to the newest message', answers='Answers', back='Back', thinking='Thinking', thought='Thought for {seconds} seconds', thought_briefly='Thought for a moment', tools=dict(), tool_running='running', tool_waiting='waiting for you', tool_done='done', tool_denied='denied', tool_failed='failed', tools_used='Used {count} tools', tools_failed='{count} failed', tool_function='Function', tool_arguments='Arguments', tool_result='Result', no_rows='No rows', question='{tool}?', agent_asks='The agent asks', approve='Approve', deny='Deny', submit='Send', cancel='Cancel', approved='Approved', denied='Denied', answered='Sent', cancelled='Cancelled', expired='Expired', yes='Yes', no='No', choose='Choose', value_missing='{field} is missing', value_no_number='{field} takes a number, not {value}', value_no_json='{field} takes JSON such as {example}, not {value}', open_chat='Open the chat', close_chat='Close the chat', quit='Quit', press_to_quit='Press {key} to quit.', switch_theme='Light or dark', image='Image')`

Every text that a chat shows of its own, English unless you give another one.

A name in braces, such as `{key}`, is filled in by the chat. The messages of errors are not here, because they help the one who runs the agent.

Example

```python
labels = Labels(
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    tools={"list_orders": "Bestellungen"},
)
web.run("http://127.0.0.1:8000/", labels=labels)
```

### `agent_asks = 'The agent asks'`

The title of a question that is not about a tool.

### `answers = 'Answers'`

Goes from the message box of the terminal to the newest answer.

### `back = 'Back'`

Goes from an answer back to the message box.

### `choose = 'Choose'`

Stands in a list without a choice.

### `hint = ''`

A line below the greeting.

### `image = 'Image'`

Stands before the description of a picture, which a terminal cannot show.

### `message = 'Message'`

The name of the message box, for a screen reader.

### `no_rows = 'No rows'`

Stands in an empty table.

### `press_to_quit = 'Press {key} to quit.'`

Answers Ctrl+C, which does not quit.

### `question = '{tool}?'`

The title of the question whether a tool may run.

### `thought_briefly = 'Thought for a moment'`

Stands in place of `thought` below two seconds.

### `tool_status`

The word for each status of a tool call.

### `tools = field(default_factory=dict)`

The words for a tool, by its name. Without them, `list_orders` is "List orders".

### `tools_failed = '{count} failed'`

Follows `tools_used` when a call of the group failed.

### `tools_used = 'Used {count} tools'`

Two or more calls in a row, which open.

### `welcome = 'How can I help?'`

The greeting of an empty chat. The suggestions stand below it.

### `reasoning(item)`

Return the line for what the agent thinks.

Parameters:

| Name   | Type            | Description    | Default    |
| ------ | --------------- | -------------- | ---------- |
| `item` | `ReasoningItem` | The reasoning. | *required* |

Returns:

| Type  | Description                                             |
| ----- | ------------------------------------------------------- |
| `str` | "Thinking" while it goes on, and then how long it took. |

### `tool(name)`

Return the words for a tool.

Parameters:

| Name   | Type  | Description           | Default    |
| ------ | ----- | --------------------- | ---------- |
| `name` | `str` | The name of the tool. | *required* |

Returns:

| Type  | Description                                  |
| ----- | -------------------------------------------- |
| `str` | Your words from tools, or the name as words. |

### `tool_group(group)`

Return the line for several calls in a row.

Parameters:

| Name    | Type        | Description | Default    |
| ------- | ----------- | ----------- | ---------- |
| `group` | `ToolGroup` | The calls.  | *required* |

Returns:

| Type  | Description                                                        |
| ----- | ------------------------------------------------------------------ |
| `str` | The words for the tool that runs now, or how many tools were used. |

## `ag_ui_kit.ComponentRegistry()`

The functions that draw the items of a chat, by tool, state path or activity type.

As the `cards` of a chat, each function returns a `Card`, or None to show nothing. As the `components` of one channel, each function draws with the toolkit of that channel instead.

Example

```python
cards = ComponentRegistry()

@cards.tool("list_orders")
def orders(result):
    return Card(widgets=[Table.from_records(result)])
```

Start without functions.

### `activity(activity_type)`

Register a function for a type of activity.

Parameters:

| Name            | Type  | Description                                   | Default    |
| --------------- | ----- | --------------------------------------------- | ---------- |
| `activity_type` | `str` | The type the agent sends, such as web_search. | *required* |

Returns:

| Type                               | Description                                           |
| ---------------------------------- | ----------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the activity's content. |

### `approval(tool)`

Register a function for the approval of a tool call.

Parameters:

| Name   | Type  | Description                               | Default    |
| ------ | ----- | ----------------------------------------- | ---------- |
| `tool` | `str` | Name of the tool that needs the approval. | *required* |

Returns:

| Type                               | Description                                                                     |
| ---------------------------------- | ------------------------------------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the arguments of the call. The buttons to approve |
| `Callable[[FunctionT], FunctionT]` | and to deny are added below what it draws.                                      |

### `draw(item)`

Call the function for an item with the item's data.

Parameters:

| Name   | Type   | Description                                               | Default    |
| ------ | ------ | --------------------------------------------------------- | ---------- |
| `item` | `Item` | The item. A tool call is drawn only once it has a result. | *required* |

Returns:

| Type  | Description                                                        |
| ----- | ------------------------------------------------------------------ |
| `Any` | What the function returns, or None without a function or a result. |

### `find(kind, name)`

Return the function for an item.

Parameters:

| Name   | Type  | Description           | Default    |
| ------ | ----- | --------------------- | ---------- |
| `kind` | `str` | The kind of the item. | *required* |
| `name` | `str` | The name of the item. | *required* |

Returns:

| Type                 | Description |
| -------------------- | ----------- |
| \`Callable[..., Any] | None\`      |

### `names(kind)`

List what is registered for one kind of item.

Parameters:

| Name   | Type  | Description                           | Default    |
| ------ | ----- | ------------------------------------- | ---------- |
| `kind` | `str` | The kind of the items, such as state. | *required* |

Returns:

| Type        | Description                                   |
| ----------- | --------------------------------------------- |
| `list[str]` | The names, in the order they were registered. |

### `state(path='')`

Register a function for a part of the shared state.

Parameters:

| Name   | Type  | Description                                                          | Default |
| ------ | ----- | -------------------------------------------------------------------- | ------- |
| `path` | `str` | JSON pointer to the part, such as /orders. Empty is the whole state. | `''`    |

Returns:

| Type                               | Description                                          |
| ---------------------------------- | ---------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the value at the path. |

Raises:

| Type         | Description                                            |
| ------------ | ------------------------------------------------------ |
| `ValueError` | The path is not empty and does not start with a slash. |

### `tool(name)`

Register a function for the result of a tool.

Parameters:

| Name   | Type  | Description       | Default    |
| ------ | ----- | ----------------- | ---------- |
| `name` | `str` | Name of the tool. | *required* |

Returns:

| Type                               | Description                                                                   |
| ---------------------------------- | ----------------------------------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the result, or of the result and the arguments. |

## `ag_ui_kit.frontend_tool(function=None, /, *, name=None, description=None, approval=False)`

```python
frontend_tool(
    function: Callable[..., Any],
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    approval: bool = False,
) -> FrontendTool
```

```python
frontend_tool(
    *,
    name: str | None = None,
    description: str | None = None,
    approval: bool = False,
) -> Callable[[Callable[..., Any]], FrontendTool]
```

Make a function a tool that the agent calls and the interface runs.

Example

```python
@frontend_tool(approval=True)
def save_note(text: str) -> str:
    "Save a note on the user's computer."
    Path("note.txt").write_text(text)
    return "saved"
```

Parameters:

| Name          | Type                 | Description                                | Default                                                    |
| ------------- | -------------------- | ------------------------------------------ | ---------------------------------------------------------- |
| `function`    | \`Callable[..., Any] | None\`                                     | The function, when the decorator is used without brackets. |
| `name`        | \`str                | None\`                                     | Name the agent sees. Without it, the function's own name.  |
| `description` | \`str                | None\`                                     | What the tool does. Without it, the function's docstring.  |
| `approval`    | `bool`               | Whether the user has to approve each call. | `False`                                                    |

Returns:

| Type           | Description                                        |
| -------------- | -------------------------------------------------- |
| \`FrontendTool | Callable\[\[Callable[..., Any]\], FrontendTool\]\` |

## `ag_ui_kit.FrontendTool(function, *, name=None, description=None, approval=False)`

A Python function the agent calls and the interface runs.

Create it with the decorator `frontend_tool`. It can still be called as the function.

Read the name, the description and the parameters from a function.

Parameters:

| Name          | Type                 | Description                                                         | Default                                                   |
| ------------- | -------------------- | ------------------------------------------------------------------- | --------------------------------------------------------- |
| `function`    | `Callable[..., Any]` | The function, with a type hint for each parameter. It may be async. | *required*                                                |
| `name`        | \`str                | None\`                                                              | Name the agent sees. Without it, the function's own name. |
| `description` | \`str                | None\`                                                              | What the tool does. Without it, the function's docstring. |
| `approval`    | `bool`               | Whether the user has to approve each call.                          | `False`                                                   |

### `definition()`

Return the tool as the agent receives it.

Returns:

| Type   | Description                                                      |
| ------ | ---------------------------------------------------------------- |
| `Tool` | The name, the description and the JSON Schema of the parameters. |

### `run(arguments)`

Run the function with the arguments of a tool call.

Parameters:

| Name        | Type             | Description                   | Default    |
| ----------- | ---------------- | ----------------------------- | ---------- |
| `arguments` | `dict[str, Any]` | The arguments the agent sent. | *required* |

Returns:

| Type  | Description                |
| ----- | -------------------------- |
| `Any` | What the function returns. |

Raises:

| Type              | Description                                 |
| ----------------- | ------------------------------------------- |
| `ValidationError` | An argument is missing or has a wrong type. |

## `ag_ui_kit.check_stream(text)`

Check the events of a stream, and go on after an error to find every one.

Parameters:

| Name   | Type  | Description                                                                               | Default    |
| ------ | ----- | ----------------------------------------------------------------------------------------- | ---------- |
| `text` | `str` | The Server-Sent Events of one answer of an agent, such as the output of curl --no-buffer. | *required* |

Returns:

| Type          | Description                                             |
| ------------- | ------------------------------------------------------- |
| `StreamCheck` | What the stream holds and each rule of AG-UI it breaks. |

Raises:

| Type          | Description                     |
| ------------- | ------------------------------- |
| `StreamError` | The text holds no event at all. |

## Items

What `session.items` holds, and what the functions for an answer take.

## `ag_ui_kit.client.items.Item(*, id, name='', card=None, data=None)`

One entry of a chat.

### `card = None`

The card that shows the item, or None when it has none.

### `data = None`

The value behind the card, such as the parsed result of a tool.

### `id`

Identifies the item in its chat.

### `kind`

What the item is: message, reasoning, tool, state, activity, approval or notice.

### `name = ''`

What a component registry finds the item by, such as the name of the tool.

## `ag_ui_kit.client.items.MessageItem(*, id, name='', card=None, data=None, role='assistant', text='', done=True, rating=None)`

Bases: `Item`

A message of the user or the agent.

### `done = True`

Whether the text is complete.

### `rating = None`

What the user thinks of the answer.

### `role = 'assistant'`

`user` or `assistant`.

### `text = ''`

The text so far, with Markdown formatting.

## `ag_ui_kit.client.items.ReasoningItem(*, id, name='', card=None, data=None, text='', done=False, seconds=0.0)`

Bases: `Item`

What the agent thinks before it answers.

### `done = False`

Whether the agent has finished to think.

### `seconds = 0.0`

How long the agent thought, once it is done.

### `text = ''`

The thoughts so far, with Markdown formatting. Some agents keep them to themselves, and the text stays empty.

## `ag_ui_kit.client.items.ToolItem(*, id, name='', card=None, data=None, arguments=dict(), status='running', text='')`

Bases: `Item`

A tool call of the agent, with its result in `data`.

### `arguments = field(default_factory=dict)`

The arguments, empty until the agent has sent all of them.

### `result`

The parsed result, None before it arrives.

### `status = 'running'`

`waiting` is a call that waits for the user's approval.

### `text = ''`

The result as text, or why the call failed.

## `ag_ui_kit.client.items.StateItem(*, id, name='', card=None, data=None)`

Bases: `Item`

A part of the shared state. `name` is its JSON pointer and `data` its value.

## `ag_ui_kit.client.items.ActivityItem(*, id, name='', card=None, data=None)`

Bases: `Item`

Progress the agent reports. `name` is its type and `data` its content.

## `ag_ui_kit.client.items.ApprovalItem(*, id, name='', card=None, data=None, message='', arguments=dict(), status='open', controls=(lambda: Card(widgets=[]))())`

Bases: `Item`

A question the agent waits for. `name` is the tool that needs the answer, if any.

### `arguments = field(default_factory=dict)`

The arguments of the tool call to approve.

### `controls = field(default_factory=lambda: Card(widgets=[]))`

The buttons, or the answer once it is given. `card` ends with the same widgets, so a channel shows `controls` only below a component it draws in place of the card.

### `message = ''`

What the agent asks.

### `status = 'open'`

`answered` is a form the user has sent.

## `ag_ui_kit.client.items.NoticeItem(*, id, name='', card=None, data=None, level='info', text='', retry=False)`

Bases: `Item`

A line about the chat itself, such as an agent that cannot be reached.

### `retry = False`

Whether `ChatSession.retry` can start the broken run again.

## `ag_ui_kit.client.items.ToolGroup(*, items)`

Two or more tool calls in a row, which a channel shows as one line that opens.

### `failed`

How many of the calls failed.

### `items`

The calls, from the first to the last.

### `running`

The call that goes on now, the latest one when there are several.

## Cards

[Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) shows an example of each widget.

## `ag_ui_kit.Card`

Bases: `_Model`

A list of widgets that a channel draws as one block.

Example

```python
Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
```

### `actions()`

List every widget the user acts on, wherever it stands in the card.

Returns:

| Type           | Description |
| -------------- | ----------- |
| \`list\[Button | Select      |

## `ag_ui_kit.validate_card(data)`

Check a card, or a single widget, that was written as JSON.

Parameters:

| Name   | Type  | Description                                                           | Default    |
| ------ | ----- | --------------------------------------------------------------------- | ---------- |
| `data` | `Any` | The parsed JSON: an object with widgets, or one widget with its type. | *required* |

Returns:

| Type        | Description                                                                          |
| ----------- | ------------------------------------------------------------------------------------ |
| `CardCheck` | Whether it is valid, and each mistake with its place, what was expected and what was |
| `CardCheck` | given.                                                                               |

## `ag_ui_kit.Actions`

Bases: `_Model`

Buttons, lists and boxes side by side.

A click on a button carries the values of every list and box of the same card.

## `ag_ui_kit.Button`

Bases: `_Model`

A button that starts an action.

## `ag_ui_kit.Divider`

Bases: `_Model`

A line between two parts of a card.

## `ag_ui_kit.Fields`

Bases: `_Model`

Labels with their values, such as the details of one order.

### `from_mapping(values, *, labels=None)`

Build the widget from a dictionary, such as one record of a tool's result.

Parameters:

| Name     | Type                | Description        | Default                                                                                                |
| -------- | ------------------- | ------------------ | ------------------------------------------------------------------------------------------------------ |
| `values` | `Mapping[str, Any]` | The values by key. | *required*                                                                                             |
| `labels` | \`Mapping[str, str] | None\`             | The keys to show, in order, with the label of each. Without it, every key is shown under its own name. |

Returns:

| Type   | Description                                                                 |
| ------ | --------------------------------------------------------------------------- |
| `Self` | One field for each key shown. A key that values lacks shows an empty value. |

## `ag_ui_kit.Field`

Bases: `_Model`

One label with its value, as a `Fields` widget holds them.

## `ag_ui_kit.Header`

Bases: `_Model`

The title of a card, with an optional line below it.

## `ag_ui_kit.Image`

Bases: `_Model`

A picture from the web, or one held in the card itself.

## `ag_ui_kit.Input`

Bases: `_Model`

A box in which the user types text.

## `ag_ui_kit.Markdown`

Bases: `_Model`

Text with Markdown formatting, such as lists, links and code.

## `ag_ui_kit.Section`

Bases: `_Model`

A titled paragraph inside a card.

## `ag_ui_kit.Select`

Bases: `_Model`

A list from which the user picks one option.

## `ag_ui_kit.Option`

Bases: `_Model`

One choice of a `Select` widget.

## `ag_ui_kit.Table`

Bases: `_Model`

Rows of values under named columns.

### `from_records(records, *, columns=None, caption=None, badges=None)`

Build the table from a list of dictionaries, such as a tool's result.

Parameters:

| Name      | Type                                                               | Description                  | Default                                                                                                                          |
| --------- | ------------------------------------------------------------------ | ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `records` | `Iterable[Mapping[str, Any]]`                                      | One dictionary for each row. | *required*                                                                                                                       |
| `columns` | \`Mapping[str, str]                                                | None\`                       | The keys to show, in order, with the name of each column. Without it, every key of the first record is shown under its own name. |
| `caption` | \`str                                                              | None\`                       | A line that says what the table holds.                                                                                           |
| `badges`  | \`Mapping\[str, Literal['muted', 'success', 'warning', 'danger']\] | None\`                       | Texts of cells to show as a badge, each with the meaning of its colour.                                                          |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `Self` | The table. A key that a record lacks gives an empty value, and a value that is |
| `Self` | not text, a number or a truth value is shown as its text.                      |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `ValueError` | columns is missing and there is no record to read the names from. |

### `is_numeric(column)`

Tell whether a channel aligns a column at the right, so that numbers compare.

Parameters:

| Name     | Type  | Description                     | Default    |
| -------- | ----- | ------------------------------- | ---------- |
| `column` | `int` | Position of the column, from 0. | *required* |

Returns:

| Type   | Description                                                                   |
| ------ | ----------------------------------------------------------------------------- |
| `bool` | True when each value of the column is a number or empty, and one is a number. |
| `bool` | The first column names the row, so it is never one of them.                   |

## `ag_ui_kit.Text`

Bases: `_Model`

A line or a paragraph of plain text.

## Channels

The interface that every channel implements.

## `ag_ui_kit.Channel`

Bases: `ABC`

Shows the items of a chat in one place, such as a browser page or a terminal.

The delivery engine awaits the methods one at a time, in the order of the changes.

### `decode_interaction(payload)`

Read what the user did from an event of the channel's toolkit.

A button sends its value with the values of every select and input of its card. A select in a card without a button sends its choice at once.

Parameters:

| Name      | Type  | Description | Default    |
| --------- | ----- | ----------- | ---------- |
| `payload` | `Any` | The event.  | *required* |

Returns:

| Type          | Description                                |
| ------------- | ------------------------------------------ |
| `Interaction` | The interaction, for ChatSession.interact. |

### `delete(ref)`

Remove an item.

Parameters:

| Name  | Type  | Description                | Default    |
| ----- | ----- | -------------------------- | ---------- |
| `ref` | `Any` | What post returned for it. | *required* |

### `post(item)`

Show a new item at the end.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type  | Description                                           |
| ----- | ----------------------------------------------------- |
| `Any` | What update, stream and delete need to find it again. |

### `render(card)`

Draw a card.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Type  | Description                          |
| ----- | ------------------------------------ |
| `Any` | The card in the form of the channel. |

### `set_status(status, suggestions)`

Show whether the chat takes a message. A channel without a place for it does nothing.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### `start()`

Get ready to show items.

### `stop()`

Release what `start` took.

### `stream(ref, item, delta)`

Add a piece of text to a message or to reasoning.

Parameters:

| Name    | Type          | Description                | Default                                                           |
| ------- | ------------- | -------------------------- | ----------------------------------------------------------------- |
| `ref`   | `Any`         | What post returned for it. | *required*                                                        |
| `item`  | \`MessageItem | ReasoningItem\`            | The message or the reasoning, whose text holds the piece already. |
| `delta` | `str`         | The piece.                 | *required*                                                        |

### `update(ref, item)`

Show an item that changed.

Parameters:

| Name   | Type   | Description                | Default    |
| ------ | ------ | -------------------------- | ---------- |
| `ref`  | `Any`  | What post returned for it. | *required* |
| `item` | `Item` | The item as it is now.     | *required* |

## `ag_ui_kit.ChannelCapabilities(*, streams=True, edits=True)`

What a channel can do.

The delivery engine leaves out the pieces of a text without `streams`, and the changes of an item without `edits`.

### `edits = True`

Whether an item can change after it was posted.

### `streams = True`

Whether text can be added to a message piece by piece.

## `ag_ui_kit.Interaction(*, item_id, widget_id, value=None, values=dict())`

What the user did with a widget of a card.

### `item_id`

The item whose card holds the widget.

### `value = None`

The value of the button, or what was picked or typed.

### `values = field(default_factory=dict)`

The values of every select and input of the same card, by id.

### `widget_id`

The button, select or input.

## `ag_ui_kit.channels.Delivery(session, channel)`

Shows one session on one channel.

Connect the two. Nothing is shown before `start`.

Parameters:

| Name      | Type          | Description       | Default    |
| --------- | ------------- | ----------------- | ---------- |
| `session` | `ChatSession` | The conversation. | *required* |
| `channel` | `Channel`     | Where to show it. | *required* |

### `item_added(item)`

Post a new item, or wait until it is complete on a channel without edits.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### `item_changed(item)`

Update an item, or post it now that it is complete.

Parameters:

| Name   | Type   | Description            | Default    |
| ------ | ------ | ---------------------- | ---------- |
| `item` | `Item` | The item as it is now. | *required* |

### `item_removed(item)`

Remove an item that was posted.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### `start()`

Start the channel, show what the session holds and follow its changes.

### `status_changed(status, suggestions)`

Pass the status and the suggestions on.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### `stop()`

Stop following the session, and stop the channel.

### `text_added(item, delta)`

Pass a piece of text on. Without streaming, the text goes out when it is complete.

Parameters:

| Name    | Type          | Description     | Default                       |
| ------- | ------------- | --------------- | ----------------------------- |
| `item`  | \`MessageItem | ReasoningItem\` | The message or the reasoning. |
| `delta` | `str`         | The piece.      | *required*                    |

## Web

Needs the extra `web`.

## `ag_ui_kit.web.run(agent, *, title=None, cards=None, components=None, tools=(), suggestions=(), context=None, actions=None, state=None, headers=None, labels=None, message_actions=None, on_rating=None, on_error=None, theme=None, brand=None, parts=None, host='127.0.0.1', port=8080, show=True)`

Serve a chat with an agent as a web app, until the program is stopped.

Each browser tab has a conversation of its own, which a reload of the page keeps.

Example

```python
from ag_ui_kit import web

web.run("http://127.0.0.1:8000/", title="Shop Assistant")
```

Parameters:

| Name              | Type                           | Description                                                                       | Default                                                                                                     |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent\`                                                                           | Address of an AG-UI agent, or an agent such as ScriptedAgent.                                               |
| `title`           | \`str                          | None\`                                                                            | Title of the chat. Without it, the name the agent gives.                                                    |
| `cards`           | \`ComponentRegistry            | None\`                                                                            | Functions that turn a result, a state or an activity into a card.                                           |
| `components`      | \`ComponentRegistry            | None\`                                                                            | Functions that draw NiceGUI elements in place of a card.                                                    |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                               | `()`                                                                                                        |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. | `()`                                                                                                        |
| `context`         | \`Mapping[str, Any]            | None\`                                                                            | What the agent should know, as a description and a value, or a function that returns the value at each run. |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                            | Functions of an interaction and the session, by the id of the button that starts them.                      |
| `state`           | `Any`                          | The shared state the conversation starts from.                                    | `None`                                                                                                      |
| `headers`         | \`Mapping[str, str]            | None\`                                                                            | Headers for every request to an address, such as an authorization.                                          |
| `labels`          | \`Labels                       | None\`                                                                            | The texts of the interface, for another language.                                                           |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                            | Functions of an answer and the session, by the label of the button that each answer shows for them.         |
| `on_rating`       | \`MessageHandler               | None\`                                                                            | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.      |
| `on_error`        | \`ErrorHandler                 | None\`                                                                            | Takes each error of a run, a front-end tool or a card, for example to report it.                            |
| `theme`           | \`Theme                        | None\`                                                                            | Colours, fonts and corners of the chat.                                                                     |
| `brand`           | \`Brand                        | None\`                                                                            | Logo and pictures of the speakers.                                                                          |
| `parts`           | \`Parts                        | None\`                                                                            | Functions of the session that draw a part of the chat with NiceGUI elements: title, welcome or footer.      |
| `host`            | `str`                          | Address to listen on. The default is reached from this computer only.             | `'127.0.0.1'`                                                                                               |
| `port`            | `int`                          | Port to listen on.                                                                | `8080`                                                                                                      |
| `show`            | `bool`                         | Whether to open the chat in a browser.                                            | `True`                                                                                                      |

## `ag_ui_kit.web.chat(agent, *, title=None, cards=None, components=None, tools=(), suggestions=(), context=None, actions=None, state=None, headers=None, labels=None, message_actions=None, on_rating=None, on_error=None, theme=None, brand=None, parts=None, layout='inline', is_open=False)`

Put a chat with an agent into the current place of a NiceGUI page.

The chat fills the height of the element around it, which needs a height of its own. The conversation ends with the page.

Example

```python
@ui.page("/")
def page():
    with ui.column().classes("w-full h-screen"):
        web.chat("http://127.0.0.1:8000/")
```

Parameters:

| Name              | Type                           | Description                                                                                                                                                                                             | Default                                                                                                     |
| ----------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent\`                                                                                                                                                                                                 | Address of an AG-UI agent, or an agent such as ScriptedAgent.                                               |
| `title`           | \`str                          | None\`                                                                                                                                                                                                  | Title of the chat. Without it, the name the agent gives.                                                    |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                                                                                                  | Functions that turn a result, a state or an activity into a card.                                           |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                                                                                                  | Functions that draw NiceGUI elements in place of a card.                                                    |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                                                                                                     | `()`                                                                                                        |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run.                                                                                                                       | `()`                                                                                                        |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                                                                                                  | What the agent should know, as a description and a value, or a function that returns the value at each run. |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                                                                                                  | Functions of an interaction and the session, by the id of the button that starts them.                      |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                                                                                          | `None`                                                                                                      |
| `headers`         | \`Mapping[str, str]            | None\`                                                                                                                                                                                                  | Headers for every request to an address, such as an authorization.                                          |
| `labels`          | \`Labels                       | None\`                                                                                                                                                                                                  | The texts of the interface, for another language.                                                           |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                                                                                                  | Functions of an answer and the session, by the label of the button that each answer shows for them.         |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                                                                                                  | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.      |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                                                                                                  | Takes each error of a run, a front-end tool or a card, for example to report it.                            |
| `theme`           | \`Theme                        | None\`                                                                                                                                                                                                  | Colours, fonts and corners of the chat.                                                                     |
| `brand`           | \`Brand                        | None\`                                                                                                                                                                                                  | Logo and pictures of the speakers.                                                                          |
| `parts`           | \`Parts                        | None\`                                                                                                                                                                                                  | Functions of the session that draw a part of the chat with NiceGUI elements: title, welcome or footer.      |
| `layout`          | `Layout`                       | inline for the current place, sidebar for a panel at the side of the window, or popup for a window above a button in the corner. The button opens both, and they cover the page without a change to it. | `'inline'`                                                                                                  |
| `is_open`         | `bool`                         | Whether a sidebar or a popup is open from the start.                                                                                                                                                    | `False`                                                                                                     |

Returns:

| Type          | Description                                                                    |
| ------------- | ------------------------------------------------------------------------------ |
| `ChatSession` | The conversation, for example to send a message from another part of the page. |

## `ag_ui_kit.web.Theme(*, light=Colors(), dark=Colors(), mode='system', font=None, mono_font=None, radius=None, css=None)`

The colours, fonts and corners of a chat. Every value is optional.

A theme changes the chat only, and not the page around it.

Example

```python
theme = web.Theme(light=web.Colors(primary="#0f766e"), radius=4)
web.run("http://127.0.0.1:8000/", theme=theme)
```

### `css = None`

Styles of your own, as the path of a file or as text. They are stronger than the styles of the chat.

### `dark = field(default_factory=Colors)`

The colours of the dark mode. Without them, it takes the primary, success, warning and danger colours of the light mode, in a shade that can be read on a dark ground.

### `font = None`

The font of the text, as CSS writes it, such as `"Inter, sans-serif"`. The page has to load it. Without it, the chat has the font of the user's system.

### `light = field(default_factory=Colors)`

The colours of the light mode.

### `mode = 'system'`

With `system`, the page of `web.run` follows the system of the user, and `web.chat` the page around it.

### `mono_font = None`

The font of code.

### `radius = None`

The radius of a card's corners in pixels, from 0 to 24. The other corners follow it.

### `classes()`

Return the CSS classes of the element around a chat.

### `colors(mode)`

Return every colour of a mode, as the page shows it.

Parameters:

| Name   | Type    | Description    | Default    |
| ------ | ------- | -------------- | ---------- |
| `mode` | `_Mode` | light or dark. | *required* |

Returns:

| Type             | Description                                                             |
| ---------------- | ----------------------------------------------------------------------- |
| `dict[str, str]` | The colour of each role. on-primary is the text on the main button, and |
| `dict[str, str]` | accent the primary colour in a shade that can be read as a link.        |

### `variables()`

Write the theme as CSS variables for the element around a chat.

Returns:

| Type             | Description                                       |
| ---------------- | ------------------------------------------------- |
| `dict[str, str]` | The variables that differ from chat.css, by name. |

## `ag_ui_kit.web.Colors(*, primary=None, page=None, surface=None, quiet=None, text=None, muted=None, border=None, control=None, success=None, warning=None, danger=None)`

The colours of a chat by their role, each as `#rrggbb`. One left out keeps its default.

### `border = None`

The border of a card and the lines of a table.

### `control = None`

The border of a button, a list and a box.

### `danger = None`

An error, a failed tool call and a button that destroys something.

### `muted = None`

Secondary text: tool calls, labels and the header of a table.

### `page = None`

The ground of the page of `web.run`. In a page of yours, the chat has no ground.

### `primary = None`

The main button, the ring around what has the focus, and links.

### `quiet = None`

The ground of the user's messages and of code.

### `success = None`

What went well, such as an approval.

### `surface = None`

The ground of a card and of the message box.

### `text = None`

The text.

### `warning = None`

What waits for the user.

### `given()`

Return the colours that are set, by role.

## `ag_ui_kit.web.Brand(*, logo=None, logo_dark=None, icon=None, assistant=None, user=None)`

The logo of an application and the pictures of the speakers. Every value is optional.

A picture is the path of a file on the server, or an address that starts with https://, http:// or data:image/. Only the named file is served, never its folder.

Example

```python
brand = web.Brand(logo="logo.svg", assistant="SA")
web.run("http://127.0.0.1:8000/", title="Shop Assistant", brand=brand)
```

### `assistant = None`

What stands beside the answers: a picture, or up to three letters.

### `icon = None`

The icon of the browser tab, for `web.run`: a picture, an emoji or up to three letters.

### `logo = None`

The picture before the title, and above the greeting of an empty chat.

### `logo_dark = None`

The logo in dark mode, when the first one cannot be seen on a dark ground.

### `user = None`

What stands beside the user's messages: a picture, or up to three letters.

### `classes()`

Return the CSS classes that make room for the pictures of the speakers.

### `variables()`

Write the pictures of the speakers as CSS variables for the element of a chat.

Returns:

| Type             | Description             |
| ---------------- | ----------------------- |
| `dict[str, str]` | The variables, by name. |

## `ag_ui_kit.web.WebChannel(components=None, *, on_interaction=None, on_status=None, labels=None, draw_actions=None, on_retry=None, tool_groups=None)`

Bases: `Channel`

Draws the items of a chat into the current place of a NiceGUI page.

Prepare the channel. `start` draws it.

Parameters:

| Name             | Type                                      | Description | Default                                                                                                             |
| ---------------- | ----------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------- |
| `components`     | \`ComponentRegistry                       | None\`      | Functions that draw NiceGUI elements in place of a card.                                                            |
| `on_interaction` | \`Callable\[[Interaction], Any\]          | None\`      | Called with each click and choice of the user. When it returns False, a list goes back to the choice it had before. |
| `on_status`      | \`Callable\[\[Status, list[str]\], None\] | None\`      | Called with the status of the chat and the messages to offer.                                                       |
| `labels`         | \`Labels                                  | None\`      | The texts of the interface.                                                                                         |
| `draw_actions`   | \`Callable\[[MessageItem], None\]         | None\`      | Draws the buttons below a complete answer.                                                                          |
| `on_retry`       | \`Callable\[[], Any\]                     | None\`      | Called when the user wants a broken run to start again.                                                             |
| `tool_groups`    | \`Callable\[[], list[ToolGroup]\]         | None\`      | Returns the tool calls that are shown as one line.                                                                  |

### `decode_interaction(payload)`

Read a click or a choice on a card.

Parameters:

| Name      | Type      | Description                         | Default    |
| --------- | --------- | ----------------------------------- | ---------- |
| `payload` | `_Action` | The action, as the card reports it. | *required* |

Returns:

| Type          | Description      |
| ------------- | ---------------- |
| `Interaction` | The interaction. |

### `delete(ref)`

Remove an item from the page.

Parameters:

| Name  | Type    | Description           | Default    |
| ----- | ------- | --------------------- | ---------- |
| `ref` | `_View` | The view of the item. | *required* |

### `post(item)`

Add an item at the end of the list.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type    | Description           |
| ------- | --------------------- |
| `_View` | The view of the item. |

### `render(card)`

Draw a card at the current place of the page, without passing clicks on.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Type   | Description          |
| ------ | -------------------- |
| `card` | The NiceGUI element. |

### `set_status(status, suggestions)`

Pass the status on to the page around the list.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### `start()`

Draw the empty list of items at the current place of the page.

### `stop()`

Let go of the page. Its elements go with the page.

### `stream(ref, item, delta)`

Show the text of a message or of reasoning up to now, or a moment later.

Parameters:

| Name    | Type          | Description                                  | Default                       |
| ------- | ------------- | -------------------------------------------- | ----------------------------- |
| `ref`   | `_View`       | The view of the item.                        | *required*                    |
| `item`  | \`MessageItem | ReasoningItem\`                              | The message or the reasoning. |
| `delta` | `str`         | The new piece, which the text holds already. | *required*                    |

### `update(ref, item)`

Draw an item again, if something visible changed.

Parameters:

| Name   | Type    | Description            | Default    |
| ------ | ------- | ---------------------- | ---------- |
| `ref`  | `_View` | The view of the item.  | *required* |
| `item` | `Item`  | The item as it is now. | *required* |

## `ag_ui_kit.web.draw_card(card, on_action=None, *, no_rows='No rows')`

Draw a card at the current place of the page.

Parameters:

| Name        | Type       | Description               | Default                                                                              |
| ----------- | ---------- | ------------------------- | ------------------------------------------------------------------------------------ |
| `card`      | `Card`     | The card.                 | *required*                                                                           |
| `on_action` | \`OnAction | None\`                    | Called when the user clicks a button, or picks an option in a card without a button. |
| `no_rows`   | `str`      | What an empty table says. | `'No rows'`                                                                          |

Returns:

| Type   | Description                              |
| ------ | ---------------------------------------- |
| `card` | The NiceGUI element that holds the card. |

## Terminal

Needs the extra `terminal`.

## `ag_ui_kit.terminal.run(agent, *, title=None, cards=None, components=None, tools=(), suggestions=(), context=None, actions=None, state=None, headers=None, labels=None, message_actions=None, on_rating=None, on_error=None, theme=None, parts=None)`

Open a chat with an agent in the terminal, until the user quits.

Parameters:

| Name              | Type                           | Description                                                                       | Default                                                                                                     |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent\`                                                                           | Address of an AG-UI agent, or an agent such as ScriptedAgent.                                               |
| `title`           | \`str                          | None\`                                                                            | Title of the chat. Without it, the name the agent gives.                                                    |
| `cards`           | \`ComponentRegistry            | None\`                                                                            | Functions that turn a result, a state or an activity into a card.                                           |
| `components`      | \`ComponentRegistry            | None\`                                                                            | Functions that return a Textual widget in place of a card.                                                  |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                               | `()`                                                                                                        |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. | `()`                                                                                                        |
| `context`         | \`Mapping[str, Any]            | None\`                                                                            | What the agent should know, as a description and a value, or a function that returns the value at each run. |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                            | Functions of an interaction and the session, by the id of the button that starts them.                      |
| `state`           | `Any`                          | The shared state the conversation starts from.                                    | `None`                                                                                                      |
| `headers`         | \`Mapping[str, str]            | None\`                                                                            | Headers for every request to an address, such as an authorization.                                          |
| `labels`          | \`Labels                       | None\`                                                                            | The texts of the interface, for another language.                                                           |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                            | Functions of an answer and the session, by their label in the footer. The keys 1 to 9 start them.           |
| `on_rating`       | \`MessageHandler               | None\`                                                                            | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.      |
| `on_error`        | \`ErrorHandler                 | None\`                                                                            | Takes each error of a run, a front-end tool or a card, for example to report it.                            |
| `theme`           | \`Theme                        | Sequence[Theme]                                                                   | None\`                                                                                                      |
| `parts`           | \`Parts                        | None\`                                                                            | Functions of the session that return a Textual widget for a part of the chat: title, welcome or footer.     |

Raises:

| Type         | Description                                                                                                                                                          |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TypeError`  | theme is not a theme.                                                                                                                                                |
| `ValueError` | theme holds a value that is not a colour, or two themes that are not a dark and a light one. parts has an unknown name, or there are more than nine message_actions. |

## `ag_ui_kit.terminal.ChatApp(agent, *, title=None, cards=None, components=None, tools=(), suggestions=(), context=None, actions=None, state=None, headers=None, labels=None, message_actions=None, on_rating=None, on_error=None, theme=None, parts=None)`

Bases: `App[None]`

A chat with one agent in the terminal.

Prepare the chat. `run` of the app opens it.

Parameters:

| Name              | Type                           | Description                                                                       | Default                                                                                                     |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent\`                                                                           | Address of an AG-UI agent, or an agent such as ScriptedAgent.                                               |
| `title`           | \`str                          | None\`                                                                            | Title of the chat. Without it, the name the agent gives.                                                    |
| `cards`           | \`ComponentRegistry            | None\`                                                                            | Functions that turn a result, a state or an activity into a card.                                           |
| `components`      | \`ComponentRegistry            | None\`                                                                            | Functions that return a Textual widget in place of a card.                                                  |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                               | `()`                                                                                                        |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. | `()`                                                                                                        |
| `context`         | \`Mapping[str, Any]            | None\`                                                                            | What the agent should know, as a description and a value, or a function that returns the value at each run. |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                            | Functions of an interaction and the session, by the id of the button that starts them.                      |
| `state`           | `Any`                          | The shared state the conversation starts from.                                    | `None`                                                                                                      |
| `headers`         | \`Mapping[str, str]            | None\`                                                                            | Headers for every request to an address, such as an authorization.                                          |
| `labels`          | \`Labels                       | None\`                                                                            | The texts of the interface, for another language.                                                           |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                            | Functions of an answer and the session, by their label in the footer. The keys 1 to 9 start them.           |
| `on_rating`       | \`MessageHandler               | None\`                                                                            | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.      |
| `on_error`        | \`ErrorHandler                 | None\`                                                                            | Takes each error of a run, a front-end tool or a card, for example to report it.                            |
| `theme`           | \`Theme                        | Sequence[Theme]                                                                   | None\`                                                                                                      |
| `parts`           | \`Parts                        | None\`                                                                            | Functions of the session that return a Textual widget for a part of the chat: title, welcome or footer.     |

Raises:

| Type         | Description                                                                                                                                                          |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TypeError`  | theme is not a theme.                                                                                                                                                |
| `ValueError` | theme holds a value that is not a colour, or two themes that are not a dark and a light one. parts has an unknown name, or there are more than nine message_actions. |

### `labels = self.session.labels`

The texts of the interface.

### `action_focus_next()`

Go to the next control. The first one is in the question that waits.

### `action_help_quit()`

Say which key quits, because Ctrl+C does not.

### `action_newest_message()`

Go to the end of the chat, and follow the answer again.

### `action_retry()`

Start the run again that ended with an error.

### `action_scroll_chat(way)`

Go one page through the chat.

Parameters:

| Name  | Type                    | Description                                    | Default    |
| ----- | ----------------------- | ---------------------------------------------- | ---------- |
| `way` | `Literal['up', 'down']` | Up to the earlier part, down to the later one. | *required* |

### `action_stop_run()`

Stop the agent's run.

### `action_switch_theme()`

Change between the dark and the light theme.

### `action_to_answer()`

Go to the newest answer, or from an answer to the one before it.

### `action_to_message()`

Go back to the message box.

### `ask(text)`

Send a message of the user. The chat shows the answer as it arrives.

Parameters:

| Name   | Type  | Description                                                                                       | Default    |
| ------ | ----- | ------------------------------------------------------------------------------------------------- | ---------- |
| `text` | `str` | The message. While the agent works or waits for an answer, it is not sent, and the chat says why. | *required* |

### `check_action(action, parameters)`

Offer an action in the footer only while it does something.

Parameters:

| Name         | Type                 | Description             | Default    |
| ------------ | -------------------- | ----------------------- | ---------- |
| `action`     | `str`                | The name of the action. | *required* |
| `parameters` | `tuple[object, ...]` | Its parameters.         | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| \`bool | None\`      |

### `compose()`

Lay out the screen.

Yields:

| Name     | Type            | Description                                  |
| -------- | --------------- | -------------------------------------------- |
| `Widget` | `ComposeResult` | The parts of the screen, from top to bottom. |

### `on_mount()`

Start to draw the chat.

### `on_unmount()`

Stop the run and close the connection to the agent.

## `ag_ui_kit.terminal.TerminalChannel(session, components=None, *, welcome=None)`

Bases: `Channel`

Draws a chat in a Textual app. The app mounts `view` and passes its clicks on.

Prepare the view of a chat.

Parameters:

| Name         | Type                     | Description       | Default                                                    |
| ------------ | ------------------------ | ----------------- | ---------------------------------------------------------- |
| `session`    | `ChatSession`            | The chat to draw. | *required*                                                 |
| `components` | \`ComponentRegistry      | None\`            | Functions that return a Textual widget in place of a card. |
| `welcome`    | \`Callable\[[], Widget\] | None\`            | Draws what an empty chat shows, in place of the greeting.  |

### `decode_interaction(payload)`

Turn a click on a card's button, or a choice in its list, into an interaction.

Parameters:

| Name      | Type      | Description | Default                   |
| --------- | --------- | ----------- | ------------------------- |
| `payload` | \`Pressed | Changed\`   | Textual's message for it. |

Returns:

| Name          | Type          | Description                                                                                       |
| ------------- | ------------- | ------------------------------------------------------------------------------------------------- |
| `Interaction` | `Interaction` | The item, the button or the list with its value, and the values of the card's selects and inputs. |

### `delete(ref)`

Remove an item.

Parameters:

| Name  | Type       | Description         | Default    |
| ----- | ---------- | ------------------- | ---------- |
| `ref` | `ItemView` | What post returned. | *required* |

### `post(item)`

Add an item at the end of the chat.

Parameters:

| Name   | Type   | Description   | Default    |
| ------ | ------ | ------------- | ---------- |
| `item` | `Item` | The new item. | *required* |

Returns:

| Name       | Type       | Description                      |
| ---------- | ---------- | -------------------------------- |
| `ItemView` | `ItemView` | The reference for later changes. |

### `render(card)`

Draw a card.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Name     | Type     | Description                             |
| -------- | -------- | --------------------------------------- |
| `Widget` | `Widget` | One Textual widget that holds the card. |

### `set_status(status, suggestions)`

Tell the app what the chat does now.

Parameters:

| Name          | Type            | Description               | Default    |
| ------------- | --------------- | ------------------------- | ---------- |
| `status`      | `Status`        | idle, running or waiting. | *required* |
| `suggestions` | `Sequence[str]` | The messages to offer.    | *required* |

### `start()`

Keep the newest item in sight. The view must be mounted.

### `stop()`

End the open text streams.

### `stream(ref, item, delta)`

Add streamed text to a message or to reasoning.

Parameters:

| Name    | Type          | Description         | Default                               |
| ------- | ------------- | ------------------- | ------------------------------------- |
| `ref`   | `ItemView`    | What post returned. | *required*                            |
| `item`  | \`MessageItem | ReasoningItem\`     | The item, with the whole text so far. |
| `delta` | `str`         | The new text.       | *required*                            |

### `update(ref, item)`

Draw a changed item in its place.

Parameters:

| Name   | Type       | Description            | Default    |
| ------ | ---------- | ---------------------- | ---------- |
| `ref`  | `ItemView` | What post returned.    | *required* |
| `item` | `Item`     | The item as it is now. | *required* |

## `ag_ui_kit.terminal.draw_card(card, labels=None)`

Draw a card.

Parameters:

| Name     | Type     | Description | Default                                           |
| -------- | -------- | ----------- | ------------------------------------------------- |
| `card`   | `Card`   | The card.   | *required*                                        |
| `labels` | \`Labels | None\`      | The texts of the interface, for another language. |

Returns:

| Name     | Type     | Description                           |
| -------- | -------- | ------------------------------------- |
| `Widget` | `Widget` | One widget that holds the drawn card. |

## Scripted Agents

The steps of a `ScriptedAgent`, for tests.

## `ag_ui_kit.ScriptedAgent(runs, *, capabilities=None, delay=0.0, repeat=False)`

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

### `inputs = []`

The requests so far, to check in a test.

### `app(scope, receive, send)`

Serve the script as an ASGI application, for example with `uvicorn`.

Parameters:

| Name      | Type                                          | Description                             | Default    |
| --------- | --------------------------------------------- | --------------------------------------- | ---------- |
| `scope`   | `dict[str, Any]`                              | The connection, as ASGI describes it.   | *required* |
| `receive` | `Callable[[], Awaitable[dict[str, Any]]]`     | Returns the next message of the client. | *required* |
| `send`    | `Callable[[dict[str, Any]], Awaitable[None]]` | Sends a message to the client.          | *required* |

### `get_capabilities()`

Return the capabilities given to the constructor.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |

### `run(run_input)`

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

| Type         | Description                     |
| ------------ | ------------------------------- |
| `AgentError` | The script has no more entries. |

## `ag_ui_kit.client.scripted.say(text)`

Stream a text, word by word.

Parameters:

| Name   | Type  | Description                         | Default    |
| ------ | ----- | ----------------------------------- | ---------- |
| `text` | `str` | The text, with Markdown formatting. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## `ag_ui_kit.client.scripted.think(text='')`

Think before the answer, word by word.

Parameters:

| Name   | Type  | Description                                                     | Default |
| ------ | ----- | --------------------------------------------------------------- | ------- |
| `text` | `str` | The thoughts. Without them, the agent only says that it thinks. | `''`    |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## `ag_ui_kit.client.scripted.call_tool(name, arguments=None, *, result)`

Call a tool of the agent and return its result.

Parameters:

| Name        | Type             | Description                            | Default                    |
| ----------- | ---------------- | -------------------------------------- | -------------------------- |
| `name`      | `str`            | Name of the tool.                      | *required*                 |
| `arguments` | \`dict[str, Any] | None\`                                 | The arguments of the call. |
| `result`    | `Any`            | What the tool returns, any JSON value. | *required*                 |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## `ag_ui_kit.client.scripted.finish_tool(result, *, name=None)`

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

## `ag_ui_kit.client.scripted.call_frontend_tool(name, arguments=None)`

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

## `ag_ui_kit.client.scripted.ask_approval(name, arguments=None, *, message=None)`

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

## `ag_ui_kit.client.scripted.set_state(state)`

Send the whole shared state.

Parameters:

| Name    | Type  | Description                | Default    |
| ------- | ----- | -------------------------- | ---------- |
| `state` | `Any` | The state, any JSON value. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## `ag_ui_kit.client.scripted.patch_state(operations)`

Change a part of the shared state.

Parameters:

| Name         | Type                   | Description                                                    | Default    |
| ------------ | ---------------------- | -------------------------------------------------------------- | ---------- |
| `operations` | `list[dict[str, Any]]` | A JSON Patch, such as [{"op": "remove", "path": "/orders/0"}]. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## `ag_ui_kit.client.scripted.show_activity(activity_type, content)`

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

## `ag_ui_kit.client.scripted.fail(message)`

End the run with an error of the agent.

Parameters:

| Name      | Type  | Description      | Default    |
| --------- | ----- | ---------------- | ---------- |
| `message` | `str` | What went wrong. | *required* |

Returns:

| Type   | Description |
| ------ | ----------- |
| `Step` | The step.   |

## Errors

## `ag_ui_kit.AgUiKitError`

Bases: `Exception`

Base of every error ag-ui-kit raises on purpose.

## `ag_ui_kit.AgentError`

Bases: `AgUiKitError`

The agent cannot be reached, or it refused the run.

## `ag_ui_kit.StreamError`

Bases: `AgUiKitError`

The agent's stream breaks a rule of the AG-UI protocol.

## `ag_ui_kit.ChatBusyError`

Bases: `AgUiKitError`

A message or an answer came while a run was going or an approval was open.

## `ag_ui_kit.MissingExtraError(user, extra)`

Bases: `AgUiKitError`, `ImportError`

A module needs an extra that is not installed.

Write the message that names the install line.

Parameters:

| Name    | Type  | Description                                                        | Default    |
| ------- | ----- | ------------------------------------------------------------------ | ---------- |
| `user`  | `str` | The module or command that needs the extra, such as ag_ui_kit.web. | *required* |
| `extra` | `str` | Name of the extra.                                                 | *required* |
