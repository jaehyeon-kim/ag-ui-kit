# Python API

Every public name with its signature and its docstring, grouped by the module to import it from. The widgets are in [widgets.md](widgets.md).

## ag_ui_kit

### AgUiKitError

```text
AgUiKitError: class

Base of every error ag-ui-kit raises on purpose.
```

### Agent

```text
Agent(*args, **kwargs)

What a chat needs of an agent. `HttpAgent` and `ScriptedAgent` have it.

Members:
    run(run_input: RunAgentInput) -> AsyncIterator[BaseEvent]: Start a run and yield its events.
    get_capabilities() -> AgentCapabilities | None: Return what the agent says it supports.
```

### AgentError

```text
AgentError: class

The agent cannot be reached, or it refused the run.
```

### Card

```text
Card: model

A list of widgets that a channel draws as one block.

Example:
    ```python
    Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
    ```

Members:
    widgets: list[Text | Markdown | Header | Section | Fields | Image | Divider | Actions | Button | Select | Input | Table]: The widgets, from top to bottom
    actions() -> list[Button | Select | Input]: List every widget the user acts on, wherever it stands in the card.
```

### Channel

```text
Channel: class

Shows the items of a chat in one place, such as a browser page or a terminal.

The delivery engine awaits the methods one at a time, in the order of the changes.

Members:
    start() -> None: Get ready to show items.
    stop() -> None: Release what `start` took.
    render(card: Card) -> Any: Draw a card.
    post(item: Item) -> Any: Show a new item at the end.
    update(ref: Any, item: Item) -> None: Show an item that changed.
    stream(ref: Any, item: MessageItem, delta: str) -> None: Add a piece of text to a message.
    delete(ref: Any) -> None: Remove an item.
    decode_interaction(payload: Any) -> Interaction: Read what the user did from an event of the channel's toolkit.
    set_status(status: Status, suggestions: list[str]) -> None: Show whether the chat takes a message. A channel without a place for it does nothing.
```

### ChannelCapabilities

```text
ChannelCapabilities(*, live: bool = True, streams: bool = True, edits: bool = True, max_buttons: int | None = None, modals: bool = False) -> None

What a channel can do. The delivery engine leaves out what it cannot.
```

### ChatBusyError

```text
ChatBusyError: class

A message or an answer came while a run was going or an approval was open.
```

### ChatSession

```text
ChatSession(agent: str | Agent, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: Mapping[str, str] | None = None) -> None

One conversation with an agent.

It posts the runs, keeps the messages and the state, runs front-end tools and asks for
approvals. `items` is what a channel shows.

Example:
    ```python
    session = ChatSession("http://127.0.0.1:8000/")
    await session.send("Which orders are late?")
    for item in session.items:
        print(item)
    ```

Args:
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
    title: Title of the chat. Without it, the name the agent's capabilities give.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw with the toolkit of one channel instead.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them
        after each run.
    context: What the agent should know, as a description and a value, or a function
        that returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button
        that starts them. A click without one sends the value or label of the button
        as the user's message.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization.

Raises:
    ValueError: `headers` is given with an agent that is not an address, or two tools
        have the same name.

Members:
    state: property: The shared state as the last event left it.
    messages: property: The messages of the conversation, as AG-UI holds them.
    add_listener(listener: SessionListener) -> None: Tell a listener about every change from now on.
    remove_listener(listener: SessionListener) -> None: Stop telling a listener.
    start() -> None: Ask the agent for its capabilities and work out the first suggestions.
    send(text: str) -> None: Send a message of the user and follow the run until it ends or asks something.
    stop() -> None: Stop the run that is going, or cancel the approvals that are open.
    interact(interaction: Interaction) -> None: Take what the user did with a widget.
    set_state(state: Any) -> None: Replace the shared state, which the agent receives with the next run.
    close() -> None: Stop the run that is going, without telling the agent or the listeners.
```

### ComponentRegistry

```text
ComponentRegistry() -> None

The functions that draw the items of a chat, by tool, state path or activity type.

As the `cards` of a chat, each function returns a `Card`, or None to show nothing. As the
`components` of one channel, each function draws with the toolkit of that channel instead.

Example:
    ```python
    cards = ComponentRegistry()

    @cards.tool("list_orders")
    def orders(result):
        return Card(widgets=[Table.from_records(result)])
    ```

Members:
    tool(name: str) -> Callable[[FunctionT], FunctionT]: Register a function for the result of a tool.
    state(path: str = '') -> Callable[[FunctionT], FunctionT]: Register a function for a part of the shared state.
    activity(activity_type: str) -> Callable[[FunctionT], FunctionT]: Register a function for a type of activity.
    approval(tool: str) -> Callable[[FunctionT], FunctionT]: Register a function for the approval of a tool call.
    find(kind: str, name: str) -> Callable[..., Any] | None: Return the function for an item.
    names(kind: str) -> list[str]: List what is registered for one kind of item.
    draw(item: Item) -> Any: Call the function for an item with the item's data.
```

### Field

```text
Field: model

One label with its value, as a `Fields` widget holds them.

Members:
    label: str: Name of the value
    value: str: The value as text
```

### FrontendTool

```text
FrontendTool(function: Callable[..., Any], *, name: str | None = None, description: str | None = None, approval: bool = False) -> None

A Python function the agent calls and the interface runs.

Create it with the decorator `frontend_tool`. It can still be called as the function.

Args:
    function: The function, with a type hint for each parameter. It may be async.
    name: Name the agent sees. Without it, the function's own name.
    description: What the tool does. Without it, the function's docstring.
    approval: Whether the user has to approve each call.

Members:
    definition() -> Tool: Return the tool as the agent receives it.
    run(arguments: dict[str, Any]) -> Any: Run the function with the arguments of a tool call.
```

### HttpAgent

```text
HttpAgent(url: str, *, headers: Mapping[str, str] | None = None, capabilities: AgentCapabilities | None = None, capabilities_url: str | None = None, transport: httpx.AsyncBaseTransport | None = None, warn: Warn | None = None) -> None

An AG-UI agent behind an HTTP address.

Example:
    ```python
    agent = HttpAgent("http://127.0.0.1:8000/")
    async for event in agent.run(run_input):
        print(event.type)
    ```

Args:
    url: Address of the agent's AG-UI endpoint.
    headers: Headers for every request, such as an authorization.
    capabilities: What the agent supports, when the application knows it.
    capabilities_url: Address that answers with the capabilities as JSON. AG-UI
        defines their shape and no address, so the agent has to name one.
    transport: Transport of httpx, such as `httpx.ASGITransport(app)` in a test.
    warn: Called with a sentence for each part of a stream that is left out. Without
        it, the sentence goes to the logger `ag_ui_kit.client`.

Raises:
    AgentError: The address does not start with http:// or https://.

Members:
    run(run_input: RunAgentInput) -> AsyncIterator[BaseEvent]: Post a run and yield its events as they arrive.
    fetch(run_input: RunAgentInput) -> str: Post a run and return its stream as text, without checking it.
    get_capabilities() -> AgentCapabilities | None: Return what the agent says it supports.
```

### Interaction

```text
Interaction(*, item_id: str, widget_id: str, value: Any = None, values: dict[str, Any] = <factory>) -> None

What the user did with a widget of a card.
```

### MissingExtraError

```text
MissingExtraError(user: str, extra: str) -> None

A module needs an extra that is not installed.

Args:
    user: The module or command that needs the extra, such as `ag_ui_kit.web`.
    extra: Name of the extra.
```

### Option

```text
Option: model

One choice of a `Select` widget.

Members:
    label: str: Text the user sees
    value: str: Value the agent or the handler receives
```

### ScriptedAgent

```text
ScriptedAgent(runs: Iterable[Run], *, capabilities: AgentCapabilities | None = None, delay: float = 0.0, repeat: bool = False) -> None

An agent that follows a script, one entry for each run.

A `ChatSession`, a channel and a test use it in place of an address. `app` serves the same
script over HTTP.

Example:
    ```python
    agent = ScriptedAgent([
        [call_tool("list_orders", result=[{"id": 1042}]), say("One order is late.")],
        say("You are welcome."),
    ])
    ```

Args:
    runs: What to do in each run: a step, a list of steps, or a function of the
        request that returns one of these. An answered approval or front-end tool
        starts a run of its own.
    capabilities: What the agent says it supports.
    delay: Seconds to wait before each event, to watch the text arrive.
    repeat: Whether the first entry follows the last one. Without it, a run more
        than the script has is an error, so a test sees it.

Members:
    run(run_input: RunAgentInput) -> AsyncIterator[BaseEvent]: Play the next entry of the script.
    get_capabilities() -> AgentCapabilities | None: Return the capabilities given to the constructor.
    app(scope: dict[str, Any], receive: Callable[[], Awaitable[dict[str, Any]]], send: Callable[[dict[str, Any]], Awaitable[None]]) -> None: Serve the script as an ASGI application, for example with `uvicorn`.
```

### StreamError

```text
StreamError: class

The agent's stream breaks a rule of the AG-UI protocol.
```

### check_stream

```text
check_stream(text: str) -> StreamCheck

Check the events of a stream, and go on after an error to find every one.

Args:
    text: The Server-Sent Events of one answer of an agent, such as the output of
        `curl --no-buffer`.

Returns:
    What the stream holds and each rule of AG-UI it breaks.

Raises:
    StreamError: The text holds no event at all.
```

### frontend_tool

```text
frontend_tool(function: Callable[..., Any] | None = None, *, name: str | None = None, description: str | None = None, approval: bool = False) -> FrontendTool | Callable[[Callable[..., Any]], FrontendTool]

Make a function a tool that the agent calls and the interface runs.

Example:
    ```python
    @frontend_tool(approval=True)
    def save_note(text: str) -> str:
        "Save a note on the user's computer."
        Path("note.txt").write_text(text)
        return "saved"
    ```

Args:
    function: The function, when the decorator is used without brackets.
    name: Name the agent sees. Without it, the function's own name.
    description: What the tool does. Without it, the function's docstring.
    approval: Whether the user has to approve each call.

Returns:
    The tool, to list in the `tools` of a chat.
```

### validate_card

```text
validate_card(data: Any) -> CardCheck

Check a card, or a single widget, that was written as JSON.

Args:
    data: The parsed JSON: an object with `widgets`, or one widget with its `type`.

Returns:
    Whether it is valid, and each mistake with its place, what was expected and what was
    given.
```

## ag_ui_kit.client.scripted

### Step

```text
Step(make: Callable[[RunAgentInput], list[BaseEvent | Interrupt]]) -> None

One thing a scripted agent does. The functions of this module make them.
```

### ask_approval

```text
ask_approval(name: str, arguments: dict[str, Any] | None = None, *, message: str | None = None) -> Step

Call a tool that needs the user's approval. The run ends with an interrupt.

Args:
    name: Name of the tool.
    arguments: The arguments of the call.
    message: What the user is asked.

Returns:
    The step.
```

### call_frontend_tool

```text
call_frontend_tool(name: str, arguments: dict[str, Any] | None = None) -> Step

Call a tool of the interface. The run ends, and the next one has the result.

Args:
    name: Name of the front-end tool.
    arguments: The arguments of the call.

Returns:
    The step.
```

### call_tool

```text
call_tool(name: str, arguments: dict[str, Any] | None = None, *, result: Any) -> Step

Call a tool of the agent and return its result.

Args:
    name: Name of the tool.
    arguments: The arguments of the call.
    result: What the tool returns, any JSON value.

Returns:
    The step.
```

### fail

```text
fail(message: str) -> Step

End the run with an error of the agent.

Args:
    message: What went wrong.

Returns:
    The step.
```

### finish_tool

```text
finish_tool(result: Any, *, name: str | None = None) -> Step

Return the result of a call from the run before, once the user approved it.

Args:
    result: What the tool returns, any JSON value.
    name: Name of the tool, when the run before asked for more than one approval.

Returns:
    The step.
```

### patch_state

```text
patch_state(operations: list[dict[str, Any]]) -> Step

Change a part of the shared state.

Args:
    operations: A JSON Patch, such as `[{"op": "remove", "path": "/orders/0"}]`.

Returns:
    The step.
```

### say

```text
say(text: str) -> Step

Stream a text, word by word.

Args:
    text: The text, with Markdown formatting.

Returns:
    The step.
```

### set_state

```text
set_state(state: Any) -> Step

Send the whole shared state.

Args:
    state: The state, any JSON value.

Returns:
    The step.
```

### show_activity

```text
show_activity(activity_type: str, content: dict[str, Any]) -> Step

Report progress that is not part of the conversation.

Args:
    activity_type: The type of the activity.
    content: What it holds.

Returns:
    The step.
```

## ag_ui_kit.channels

### Delivery

```text
Delivery(session: ChatSession, channel: Channel) -> None

Shows one session on one channel.

Args:
    session: The conversation.
    channel: Where to show it.

Members:
    start() -> None: Start the channel, show what the session holds and follow its changes.
    stop() -> None: Stop following the session, and stop the channel.
    item_added(item: Item) -> None: Post a new item, or wait until it is complete on a channel without edits.
    item_changed(item: Item) -> None: Update an item, or post it now that it is complete.
    text_added(item: MessageItem, delta: str) -> None: Pass a piece of text on. Without streaming, the text goes out when it is complete.
    item_removed(item: Item) -> None: Remove an item that was posted.
    status_changed(status: Status, suggestions: list[str]) -> None: Pass the status and the suggestions on.
```

## ag_ui_kit.web

### WebChannel

```text
WebChannel(components: ComponentRegistry | None = None, *, on_interaction: Callable[[Interaction], Any] | None = None, on_status: Callable[[Status, list[str]], None] | None = None) -> None

Draws the items of a chat into the current place of a NiceGUI page.

Args:
    components: Functions that draw NiceGUI elements in place of a card.
    on_interaction: Called with each click and choice of the user. When it returns
        False, a list goes back to the choice it had before.
    on_status: Called with the status of the chat and the messages to offer.

Members:
    start() -> None: Draw the empty list of items at the current place of the page.
    stop() -> None: Let go of the page. Its elements go with the page.
    render(card: Card) -> ui.card: Draw a card at the current place of the page, without passing clicks on.
    post(item: Item) -> _View: Add an item at the end of the list.
    update(ref: _View, item: Item) -> None: Draw an item again, if something visible changed.
    stream(ref: _View, item: MessageItem, delta: str) -> None: Show the text of a message up to now.
    delete(ref: _View) -> None: Remove an item from the page.
    decode_interaction(payload: _Action) -> Interaction: Read a click or a choice on a card.
    set_status(status: Status, suggestions: list[str]) -> None: Pass the status on to the page around the list.
```

### chat

```text
chat(agent: str | Agent, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: Mapping[str, str] | None = None) -> ChatSession

Put a chat with an agent into the current place of a NiceGUI page.

The chat fills the height of the element around it, which needs a height of its own. The
conversation ends with the page.

Example:
    ```python
    @ui.page("/")
    def page():
        with ui.column().classes("w-full h-screen"):
            web.chat("http://127.0.0.1:8000/")
    ```

Args:
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
    title: Title of the chat. Without it, the name the agent gives.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw NiceGUI elements in place of a card.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them after
        each run.
    context: What the agent should know, as a description and a value, or a function that
        returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button that
        starts them.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization.

Returns:
    The conversation, for example to send a message from another part of the page.
```

### draw_card

```text
draw_card(card: models.Card, on_action: OnAction | None = None) -> ui.card

Draw a card at the current place of the page.

Args:
    card: The card.
    on_action: Called when the user clicks a button, or picks an option in a card
        without a button.

Returns:
    The NiceGUI element that holds the card.
```

### run

```text
run(agent: str | Agent, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: Mapping[str, str] | None = None, host: str = '127.0.0.1', port: int = 8080, show: bool = True) -> None

Serve a chat with an agent as a web app, until the program is stopped.

Each browser tab has a conversation of its own, which a reload of the page keeps.

Example:
    ```python
    from ag_ui_kit import web

    web.run("http://127.0.0.1:8000/", title="Shop Assistant")
    ```

Args:
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`.
    title: Title of the chat. Without it, the name the agent gives.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw NiceGUI elements in place of a card.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them after
        each run.
    context: What the agent should know, as a description and a value, or a function that
        returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button that
        starts them.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization.
    host: Address to listen on. The default is reached from this computer only.
    port: Port to listen on.
    show: Whether to open the chat in a browser.
```

## ag_ui_kit.terminal

### ChatApp

```text
ChatApp(agent: str | Agent, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Sequence[str] | Callable[[ChatSession], Any] = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, Callable[[Interaction, ChatSession], Any]] | None = None, state: Any = None, headers: Mapping[str, str] | None = None) -> None

A chat with one agent in the terminal.

Args:
    agent (str | Agent): Address of an AG-UI agent, or an agent such as
        `ScriptedAgent`.
    title (str | None): Title of the chat. Without it, the name the agent gives.
    cards (ComponentRegistry | None): Functions that turn a result, a state or an
        activity into a card.
    components (ComponentRegistry | None): Functions that return a Textual widget in
        place of a card.
    tools (Iterable[FrontendTool]): Front-end tools the agent may call.
    suggestions (Suggestions): Messages to offer, or a function of the session that
        returns them after each run.
    context (Mapping[str, Any] | None): What the agent should know, as a description
        and a value, or a function that returns the value at each run.
    actions (Mapping[str, ActionHandler] | None): Functions of an interaction and the
        session, by the id of the button that starts them.
    state (Any): The shared state the conversation starts from.
    headers (Mapping[str, str] | None): Headers for every request to an address, such
        as an authorization.

Members:
    compose() -> Iterable[Widget]: Lay out the screen.
    on_mount() -> None: Start to draw the chat.
    on_unmount() -> None: Stop the run and close the connection to the agent.
    ask(text: str) -> None: Send a message of the user. The chat shows the answer as it arrives.
    action_stop_run() -> None: Stop the agent's run.
```

### TerminalChannel

```text
TerminalChannel(session: ChatSession, components: ComponentRegistry | None = None) -> None

Draws a chat in a Textual app. The app mounts `view` and passes its clicks on.

Args:
    session (ChatSession): The chat to draw.
    components (ComponentRegistry | None): Functions that return a Textual widget
        in place of a card.

Members:
    start() -> None: Keep the newest item in sight. The view must be mounted.
    stop() -> None: End the open text streams.
    render(card: Card) -> Widget: Draw a card.
    post(item: Item) -> ItemView: Add an item at the end of the chat.
    update(ref: ItemView, item: Item) -> None: Draw a changed item in its place.
    stream(ref: ItemView, item: MessageItem, delta: str) -> None: Add streamed text to a message.
    delete(ref: ItemView) -> None: Remove an item.
    decode_interaction(payload: Pressed | Changed) -> Interaction: Turn a click on a card's button, or a choice in its list, into an interaction.
    set_status(status: Literal['idle', 'running', 'waiting'], suggestions: Sequence[str]) -> None: Tell the app what the chat does now.
```

### draw_card

```text
draw_card(card: Card) -> Widget

Draw a card.

Args:
    card (models.Card): The card.

Returns:
    Widget: One widget that holds the drawn card.
```

### run

```text
run(agent: str | Agent, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Sequence[str] | Callable[[ChatSession], Any] = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, Callable[[Interaction, ChatSession], Any]] | None = None, state: Any = None, headers: Mapping[str, str] | None = None) -> None

Open a chat with an agent in the terminal, until the user quits.

Args:
    agent (str | Agent): Address of an AG-UI agent, or an agent such as
        `ScriptedAgent`.
    title (str | None): Title of the chat. Without it, the name the agent gives.
    cards (ComponentRegistry | None): Functions that turn a result, a state or an
        activity into a card.
    components (ComponentRegistry | None): Functions that return a Textual widget in
        place of a card.
    tools (Iterable[FrontendTool]): Front-end tools the agent may call.
    suggestions (Suggestions): Messages to offer, or a function of the session that
        returns them after each run.
    context (Mapping[str, Any] | None): What the agent should know, as a description
        and a value, or a function that returns the value at each run.
    actions (Mapping[str, ActionHandler] | None): Functions of an interaction and the
        session, by the id of the button that starts them.
    state (Any): The shared state the conversation starts from.
    headers (Mapping[str, str] | None): Headers for every request to an address, such
        as an authorization.
```
