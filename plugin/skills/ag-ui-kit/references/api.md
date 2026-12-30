# Python API

Every public name with its signature and its docstring, grouped by the module to import it from. The widgets are in [widgets.md](widgets.md).

## ag_ui_kit

### A2UI

```text
A2UI(*, tool: bool = False, picture_hosts: Sequence[str] = (), catalog: Catalog | None = None, agent_values: bool = False) -> None

Lets the agent draw interfaces in the chat, such as a form or a table.

Example:
    ```python
    web.run("http://127.0.0.1:8000/", a2ui=A2UI())
    ```
```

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

### AppRequest

```text
AppRequest(*, method: str, params: dict[str, Any], server_id: str = '', server_hash: str = '') -> None

What a chat asks the MCP server of an app for.
```

### Apps

```text
Apps(*, tool: bool = False, allowed_servers: Iterable[str] = (), allowed_tools: Iterable[str] = (), full_screen: bool = True, context_servers: Iterable[str] = (), request: Callable[[AppRequest], Any] | None = None) -> None

Shows pages of the agent: MCP Apps, and HTML that it writes itself.

On the web, each page has a frame of its own, without access to the chat, its cookies or
its storage. It reaches no server that is not named here. The terminal shows the text.

Example:
    ```python
    web.run("http://127.0.0.1:8000/", apps=Apps())
    ```
```

### Attachment

```text
Attachment(*, name: str, media_type: str, data: bytes) -> None

A file that the user sends with a message.

Members:
    size: property: The size in bytes.
    is_picture: property: Whether every browser can show it as an image.
```

### AttachmentError

```text
AttachmentError: class

A file cannot be sent. The message is a sentence for the user.
```

### Attachments

```text
Attachments(*, types: Sequence[str] = ('image/png', 'image/jpeg', 'image/gif', 'image/webp', 'application/pdf', 'text/*'), max_size: int = 5242880, max_count: int = 5) -> None

Lets the user send files, and says which ones.

Example:
    ```python
    photos = Attachments(types=["image/*"], max_count=3)
    web.run("http://127.0.0.1:8000/", attachments=photos)
    ```

Members:
    refusal(name: str, media_type: str, size: int, *, count: int = 1, inputs: MultimodalInputCapabilities | None = None, labels: Labels | None = None) -> str: Say why a file cannot be sent.
    are_taken(inputs: MultimodalInputCapabilities | None) -> bool: Tell whether the agent takes any of these files.
```

### Badge

```text
Badge: model

One short word of a `Badges` widget.

Members:
    text: str: The word or words
    style: Literal['muted', 'info', 'success', 'warning', 'danger'] = 'muted': Colour of the badge by its meaning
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
    widgets: list[Text | Markdown | Header | Section | Fields | Alert | Badges | Code | BarChart | LineChart | PieChart | ScatterChart | RadarChart | GaugeChart | HeatmapChart | Table | Metrics | Progress | Tasks | Timeline | Tree | Diagram | Divider | Columns | Carousel | Tabs | Collapsible | Actions | Button | Select | Input | NumberInput | DateInput | TimeInput | PasswordInput | TagsInput | Checkbox | Slider | Rating | Image | Gallery | Video | Audio | Links | Map | CustomWidget | UnknownWidget]: The widgets, from top to bottom
    actions() -> list[Button | Box]: List every widget the user acts on, wherever it stands in the card.
```

### Catalog

```text
Catalog(*, widgets: Sequence[type[Model]] = (<class 'ag_ui_kit.models.text.Text'>, <class 'ag_ui_kit.models.text.Markdown'>, <class 'ag_ui_kit.models.text.Header'>, <class 'ag_ui_kit.models.text.Section'>, <class 'ag_ui_kit.models.text.Fields'>, <class 'ag_ui_kit.models.text.Alert'>, <class 'ag_ui_kit.models.text.Badges'>, <class 'ag_ui_kit.models.text.Code'>, <class 'ag_ui_kit.models.charts.BarChart'>, <class 'ag_ui_kit.models.charts.LineChart'>, <class 'ag_ui_kit.models.charts.PieChart'>, <class 'ag_ui_kit.models.charts.ScatterChart'>, <class 'ag_ui_kit.models.charts.RadarChart'>, <class 'ag_ui_kit.models.charts.GaugeChart'>, <class 'ag_ui_kit.models.charts.HeatmapChart'>, <class 'ag_ui_kit.models.data.Table'>, <class 'ag_ui_kit.models.data.Metrics'>, <class 'ag_ui_kit.models.data.Progress'>, <class 'ag_ui_kit.models.data.Tasks'>, <class 'ag_ui_kit.models.data.Timeline'>, <class 'ag_ui_kit.models.data.Tree'>, <class 'ag_ui_kit.models.data.Diagram'>, <class 'ag_ui_kit.models.layout.Divider'>, <class 'ag_ui_kit.models.layout.Columns'>, <class 'ag_ui_kit.models.layout.Carousel'>, <class 'ag_ui_kit.models.layout.Tabs'>, <class 'ag_ui_kit.models.layout.Collapsible'>, <class 'ag_ui_kit.models.forms.Actions'>, <class 'ag_ui_kit.models.forms.Button'>, <class 'ag_ui_kit.models.forms.Select'>, <class 'ag_ui_kit.models.forms.Input'>, <class 'ag_ui_kit.models.forms.NumberInput'>, <class 'ag_ui_kit.models.forms.DateInput'>, <class 'ag_ui_kit.models.forms.TimeInput'>, <class 'ag_ui_kit.models.forms.PasswordInput'>, <class 'ag_ui_kit.models.forms.TagsInput'>, <class 'ag_ui_kit.models.forms.Checkbox'>, <class 'ag_ui_kit.models.forms.Slider'>, <class 'ag_ui_kit.models.forms.Rating'>, <class 'ag_ui_kit.models.media.Image'>, <class 'ag_ui_kit.models.media.Gallery'>, <class 'ag_ui_kit.models.media.Video'>, <class 'ag_ui_kit.models.media.Audio'>, <class 'ag_ui_kit.models.media.Links'>, <class 'ag_ui_kit.models.media.Map'>), id: str = 'https://jaehyeon.me/ag-ui-kit/latest/a2ui/v1/catalog.json', functions: Sequence[Callable[..., Any] | CatalogFunction] = ()) -> None

The widgets that an agent may draw with, as a catalog of A2UI.

Offer only what the agent needs, because an agent chooses worse from a long list.

Example:
    ```python
    catalog = Catalog(widgets=[Header, Table, BarChart])
    web.run("http://127.0.0.1:8000/", a2ui=A2UI(tool=True, catalog=catalog))
    ```

Members:
    find(name: str) -> type[Model] | None: Return the class that a component names.
    function(name: str) -> CatalogFunction | None: Return a function of the application.
    names() -> list[str]: List the components.
    fields(name: str) -> list[str]: List what a component takes beside its id and its type.
    children(name: str) -> list[str]: List what may stand in a component.
    as_json() -> dict[str, Any]: Write the catalog in the format of A2UI 1.0, for an agent or its toolkit.
    as_text() -> str: Write the catalog in a short form, for the instructions of an agent.
    problems(components: Sequence[dict[str, Any]], data: Any) -> list[str]: Find what is wrong between the components of a whole interface.
```

### CatalogFunction

```text
CatalogFunction(function: Callable[..., Any], *, name: str | None = None, description: str | None = None, called_by: Caller = 'card', needs_click: bool = False) -> None

A Python function that an agent names in a card.

Create it with the decorator `catalog_function`, and list it in the `functions` of a
`Catalog`. It can still be called as the function.

Args:
    function: The function, with a type hint for each parameter.
    name: Name the agent sees. Without it, the function's own name.
    description: What it does. Without it, the function's docstring.
    called_by: Who may call it: `card`, `agent` or `both`.
    needs_click: Whether it runs only when the user presses a button.

Raises:
    ValueError: The name is no identifier, `called_by` is unknown, or an agent
        could call a function that needs a click.

Members:
    run(arguments: dict[str, Any]) -> Any: Run the function with the arguments of an agent.
    as_json(properties: dict[str, Any]) -> dict[str, Any]: Write the function in the format of a catalog of A2UI 1.0.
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
    stream(ref: Any, item: MessageItem | ReasoningItem, delta: str) -> None: Add a piece of text to a message or to reasoning.
    delete(ref: Any) -> None: Remove an item.
    decode_interaction(payload: Any) -> Interaction: Read what the user did from an event of the channel's toolkit.
    set_status(status: Status, suggestions: list[str]) -> None: Show whether the chat takes a message. A channel without a place for it does nothing.
```

### ChannelCapabilities

```text
ChannelCapabilities(*, streams: bool = True, edits: bool = True) -> None

What a channel can do.

The delivery engine leaves out the pieces of a text without `streams`, and the changes of
an item without `edits`.
```

### ChatBusyError

```text
ChatBusyError: class

A message or an answer came while a run was going or an approval was open.
```

### ChatSession

```text
ChatSession(agent: str | Agent | Agents, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: SessionHeaders | None = None, settings: Card | None = None, forwarded_props: Mapping[str, Any] | None = None, labels: Labels | None = None, message_actions: Mapping[str, MessageHandler] | None = None, on_rating: MessageHandler | None = None, on_error: ErrorHandler | None = None, on_usage: UsageHandler | None = None, show_usage: bool = False, conversations: Store | None = None, user: str = '', attachments: Attachments | None = None, commands: Iterable[Command] = (), a2ui: A2UI | None = None, apps: Apps | None = None, media: Media | None = None, inspector: bool = False) -> None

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
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. For
        several agents to choose from, a mapping of a name and an agent, which
        starts with the first one.
    title: Title of the chat. Without it, the name of the chosen agent, or the name
        that a single agent's capabilities give.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw with the toolkit of one channel instead.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them
        after each run. The chat does not wait for an async one.
    context: What the agent should know, as a description and a value, or a function
        that returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button
        that starts them. A click without one sends the value or label of the button
        as the user's message.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization, or a
        function of the session that returns them, sync or async. It is called before
        each request, so each user can have a token of their own. With several agents,
        each address gets them.
    settings: A card of lists and boxes, such as one for the model, that the user
        opens beside the message box. The agent gets the values with each run, in
        `forwarded_props` by the id of the box.
    forwarded_props: Values that the agent gets with each run, in the field of AG-UI
        with this name. The user does not see them.
    labels: The texts of the interface, for another language.
    message_actions: Functions of an answer and the session, by the label of the
        button that each answer shows for them.
    on_rating: Takes an answer that the user rated good or bad, with the session.
        Without it, no rating is asked for.
    on_error: Takes each error of a run, a front-end tool or a card, for example to
        report it.
    on_usage: Takes the tokens of each run that the agent reports, with the session,
        for example to count them for each user.
    show_usage: Whether a line below each answer says how many tokens it took.
    conversations: Where to keep the conversation and the earlier ones. Without
        it, nothing is kept.
    user: Whose conversations these are. A session sees no others.
    attachments: Which files the user may send. Without it, none.
    commands: What the user can start with a slash in the message box.
    a2ui: Lets the agent draw interfaces such as forms and tables. Without it, what
        the agent sends for them is shown as any other activity or result.
    apps: Shows pages of the agent, which are MCP Apps or HTML. Without it, what the
        agent sends for them is shown as any other activity.
    media: From which servers pictures in the terminal and the images of a map
        come. Without it, from none.
    inspector: Whether to keep the events of the last runs, and to show them with
        the tools and the state. It is for the one who builds the agent.

Raises:
    ValueError: `headers` is given without an address, `settings` has a button, a
        password, no box or a box without a value that it needs, two tools or commands
        have the same name, or `agent` is a mapping without an agent.

Members:
    agent: property: The agent that the chat talks to.
    title: property: The title of the chat.
    state: property: The shared state as the last event left it.
    messages: property: The messages of the conversation, as AG-UI holds them.
    add_listener(listener: SessionListener) -> None: Tell a listener about every change from now on.
    remove_listener(listener: SessionListener) -> None: Stop telling a listener.
    start() -> None: Ask the agent for its capabilities and work out the first suggestions.
    send(text: str, attachments: Iterable[Attachment] = ()) -> None: Send a message of the user and follow the run until it ends or asks something.
    enter(text: str, attachments: Iterable[Attachment] = ()) -> bool: Take what the user typed into the message box: a command or a message.
    find_commands(text: str) -> list[Command]: List the commands to offer for what is in the message box.
    file_refusal(name: str, media_type: str | None, size: int, *, count: int = 1) -> str: Say why a file cannot be sent, before it is read.
    takes_files: property: Whether the user may send files, and the agent does not refuse all of them.
    attach(name: str, data: bytes, media_type: str | None = None, *, count: int = 1) -> Attachment: Check a file that the user chose, for `send`.
    attach_path(path: str | Path, *, count: int = 1) -> Attachment: Read a file of this computer, for `send`.
    send_later(text: str, attachments: Iterable[Attachment] = ()) -> None: Send a message once the run that is going has ended, or at once without a run.
    take_back(message_id: str) -> WaitingMessage: Take a message out of `waiting`, to change it or not to send it.
    take_waiting() -> WaitingMessage: Empty `waiting` and return its messages as one, for the message box of a channel.
    can_edit(item: Item) -> bool: Tell whether an item is a message that the user can change now.
    edit(message_id: str, text: str) -> None: Change a message of the user and run again from there.
    can_act_on(item: Item) -> bool: Tell whether an item is an answer that the user can copy, rate or ask for again.
    tool_groups() -> list[ToolGroup]: List the tool calls that a channel shows as one line.
    regenerate(message_id: str | None = None) -> None: Ask for an answer again. The old one and all that followed it are taken away.
    retry() -> None: Start the run again that ended with an error.
    rate(message_id: str, rating: Literal['up', 'down'] | None, comment: str = '') -> None: Keep what the user thinks of an answer, and tell the application.
    run_message_action(label: str, message_id: str) -> None: Run a function of the application for an answer.
    stop() -> None: Stop the run that is going, or cancel the approvals that are open.
    interact(interaction: Interaction) -> None: Take what the user did with a widget.
    set_state(state: Any) -> None: Replace the shared state, which the agent receives with the next run.
    has_settings: property: Whether the application gave a card of settings.
    settings_card() -> tuple[Card, Kept]: Return the settings as a channel draws them.
    settings_summary() -> str: Say in a few words what is chosen, such as "Fast · Short answers".
    settings: property: What the user chose in the settings, by the id of the box.
    set_settings(values: Mapping[str, Any]) -> None: Change the settings, which the agent gets with the next run.
    list_conversations(*, limit: int | None = None, search: str = '') -> list[Conversation]: List the conversations of the user: the pinned ones, then the latest change first.
    choose_agent(name: str) -> None: Talk to another agent, and go on with the conversation that it had.
    new() -> None: Start another conversation, with the state that the session started from.
    open(conversation_id: str) -> None: Go on with an earlier conversation of the user, and with its agent.
    rename(conversation_id: str, title: str) -> None: Give a conversation another title.
    delete(conversation_id: str) -> None: Delete a conversation. When it is the open one, a new one starts.
    pin(conversation_id: str, pinned: bool = True) -> None: Keep a conversation at the top of the list, or let go of it.
    delete_all(*, older_than: timedelta | None = None) -> int: Delete the conversations of the user, all or the older ones.
    export(conversation_id: str, form: Form = 'markdown') -> Export: Write a conversation as a file to keep, without the passwords typed into a card.
    can_branch(item: Item) -> bool: Tell whether a new conversation can go on from an item now.
    branch(message_id: str) -> WaitingMessage: Go on from a message in a new conversation. This one stays as it is.
    close() -> None: Stop the run that is going, without telling the agent or the listeners.
    inspected_tools() -> list[InspectedTool]: List the tools of the interface, those the agent names, and those it has called.
    is_page(item: Item) -> bool: Tell whether an item holds a page of the agent that the application allows.
    open_page(item: Item) -> Page: Get the page of an item, for a frame that keeps it apart from everything else.
    call_page_tool(item: Item, name: Any, arguments: Any) -> dict[str, Any]: Call a tool of the MCP server for an app that the chat shows.
    set_page_context(item: Item, params: dict[str, Any]) -> str: Take what an app tells the agent, which goes with each run from now on.
    page_context(item: Item) -> str: Return what the agent gets from an app with the next run.
    stop_page_context(item: Item) -> None: Tell the agent nothing more from an app, also when the app is loaded again.
    save_page_state(item: Item, params: dict[str, Any]) -> None: Keep the state of an app with the conversation, for the next time it is shown.
    report(error: Exception) -> None: Give an error to the `on_error` of the application, for example one of its own part.
```

### Command

```text
Command(name: str, description: str, run: Callable[[str, Any], Any]) -> None

Something of the application that the user starts with `/name`.

Example:
    ```python
    def late(argument, session):
        return f"Which orders of {argument or 'all shops'} are late?"

    web.run("http://127.0.0.1:8000/", commands=[Command("late", "Late orders", late)])
    ```
```

### ComponentRegistry

```text
ComponentRegistry() -> None

The functions that draw the items of a chat, by tool, state path or activity type.

As the `cards` of a chat, each function returns a `Card`, or None to show nothing. As the
`components` of one channel, each function draws with the toolkit of that channel instead.
`widget` adds a function that draws a custom widget there.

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
    widget(widget: type[CustomWidget]) -> Callable[[FunctionT], FunctionT]: Register a function that draws a custom widget, for one channel.
    find(kind: str, name: str) -> Callable[..., Any] | None: Return the function for an item.
    names(kind: str) -> list[str]: List what is registered for one kind of item.
    draw(item: Item) -> Any: Call the function for an item with the item's data.
```

### Conversation

```text
Conversation(*, id: str, title: str, agent: str = '', created_at: datetime, updated_at: datetime, status: Literal['idle', 'running', 'waiting'] = 'idle', pinned: bool = False) -> None

One entry in the list of a user's conversations.
```

### ConversationStore

```text
ConversationStore(path: str | Path, *, keep_days: float | None = None) -> None

The conversations of a chat in a SQLite file.

Every method takes the user, and none returns or changes what belongs to another one.

Example:
    ```python
    store = ConversationStore("chats.db")
    web.run("http://127.0.0.1:8000/", conversations=store)
    ```

On Windows, a new file has the access rights of its folder.

Args:
    path: The file. Its folder has to exist. A file of an older version is brought
        up to date, and that version cannot open it any more.
    keep_days: After how many days without a change a conversation is deleted, for
        every user and also when it is pinned. Without it, none is.

Raises:
    StoreError: The file cannot be opened, is not a file of ag-ui-kit, or was
        written by a newer version.
    ValueError: `keep_days` is not above 0.

Members:
    list_conversations(user: str = '', *, limit: int | None = None, search: str = '') -> list[Conversation]: List the conversations of a user: the pinned ones, then the latest change first.
    find(user: str, conversation_id: str) -> Conversation: Return the entry of one conversation.
    users() -> list[str]: List the users who have a conversation in the file, for a tool that reads it.
    agent_of(user: str, conversation_id: str) -> str: Return the name of the agent that a conversation belongs to.
    rename(user: str, conversation_id: str, title: str) -> None: Give a conversation another title.
    pin(user: str, conversation_id: str, pinned: bool = True) -> None: Keep a conversation at the top of the list, or let go of it.
    delete(user: str, conversation_id: str) -> None: Delete a conversation. One that is gone already is no error.
    load(user: str, conversation_id: str, *, after: int = 0) -> tuple[int, str] | None: Read what a conversation holds.
    save(user: str, conversation_id: str, content: str, *, revision: int, title: str = '', agent: str = '', text: str = '', status: Literal['idle', 'waiting'] = 'idle') -> bool: Write what a conversation holds, unless somebody else changed it.
    hold(user: str, conversation_id: str, holder: object) -> bool: Keep a conversation for one session, until `release`.
    is_held(user: str, conversation_id: str) -> bool: Tell whether a session works on a conversation now.
    release(holder: object) -> None: Let go of what a session holds.
```

### CustomWidget

```text
CustomWidget: model

The base of a custom widget, which a card checks, holds and sends as any other.

Its type holds a point, so that it is never the name of a later widget of ag-ui-kit.
Register a function that draws it with `ComponentRegistry.widget` for each channel. A
channel without one shows its `text`.

Example:
    ```python
    class SeatMap(CustomWidget):
        type: Literal["shop.seat_map"] = "shop.seat_map"
        rows: list[str]

    Card(widgets=[SeatMap(rows=["A", "B"], text="Rows A and B are free")])
    ```

Members:
    type: str
    text: str = '': What the widget shows, for a channel that has no function to draw it
```

### DiagramEdge

```text
DiagramEdge: model

One arrow of a `Diagram`.

Members:
    source: str: The id of the box where the arrow starts
    target: str: The id of the box where it ends
    label: str | None = None: Text on the arrow
```

### DiagramNode

```text
DiagramNode: model

One box of a `Diagram`.

Members:
    id: str: Name that the edges use, unique in the diagram
    label: str | None = None: Text in the box. Without it, the id
    style: Literal['normal', 'muted', 'info', 'success', 'warning', 'danger'] = 'normal': Colour of the box by its meaning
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
HttpAgent(url: str, *, headers: Headers | None = None, capabilities: AgentCapabilities | None = None, capabilities_url: str | None = None, transport: httpx.AsyncBaseTransport | None = None, warn: Warn | None = None) -> None

An AG-UI agent behind an HTTP address.

Example:
    ```python
    agent = HttpAgent("http://127.0.0.1:8000/")
    async for event in agent.run(run_input):
        print(event.type)
    ```

Args:
    url: Address of the agent's AG-UI endpoint.
    headers: Headers for every request, such as an authorization, or a function
        that returns them, sync or async. It is called before each request, so it
        can give a new token when the old one runs out. No error and no
        warning shows a secret among them, also when the agent repeats it. That is
        the value of a name such as `Authorization`, `Cookie` or `X-Api-Key`, and
        one that looks as if a program made it.
    capabilities: What the agent supports, when the application knows it.
    capabilities_url: Address that answers with the capabilities as JSON. AG-UI
        defines their shape and no address, so the agent has to name one.
    transport: Transport of httpx, such as `httpx.ASGITransport(app)` in a test.
    warn: Called with a sentence for each part of a stream that is left out. Without
        it, the sentence goes to the logger `ag_ui_kit.client`.

Raises:
    AgentError: The address does not start with http:// or https://, or it cannot
        be right, for example its port.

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

### Labels

```text
Labels(*, language: str = 'en', welcome: str = 'How can I help?', hint: str = '', placeholder: str = 'Write a message', message: str = 'Message', send: str = 'Send', stop: str = 'Stop', commands: str = 'Commands', command_failed: str = '/{name} failed', attach: str = 'Add files', attachments: str = 'Files', remove_file: str = 'Remove {name}', file_type: str = '{name} is not a type of file that this chat takes.', file_size: str = '{name} is larger than {limit}, the limit.', file_count: str = 'A message takes up to {count} files.', file_empty: str = '{name} is empty.', file_damaged: str = '{name} is damaged, or its name has the wrong ending.', file_unreadable: str = '{name} cannot be read.', file_unsupported: str = 'The agent does not take files such as {name}.', files_unsupported: str = 'The agent takes no files.', record: str = 'Speak a message', stop_recording: str = 'Finish speaking', microphone_asked: str = 'Waiting for the microphone. Your browser may ask for it.', listening: str = 'Listening. Press the button again to finish, or Escape to discard.', transcribing: str = 'Turning your words into text', speech_empty: str = 'No words were heard.', speech_failed: str = 'Your words could not be turned into text. Try again, or write.', microphone_refused: str = 'The browser does not let this page use the microphone.', microphone_missing: str = 'No microphone was found.', microphone_insecure: str = 'The microphone needs a page over https.', read_aloud: str = 'Read aloud', stop_reading: str = 'Stop reading', no_voice: str = 'This device has no voice for the language of the answer.', working: str = 'The agent is working.', press_to_stop: str = 'Press {key} to stop it.', waiting: str = 'Answer the question above, or press {key} to cancel it.', busy_running: str = 'The agent is still answering. Wait or stop it first.', busy_waiting: str = 'The agent waits for an answer. Give it first.', stopped: str = 'Stopped', stopped_alone: str = 'Stopped, because nobody had this conversation open', agent_stopped: str = 'The agent stopped the run', run_ended: str = 'The run ended before the result.', try_again: str = 'Try again', copy: str = 'Copy', copied: str = 'Copied', copy_code: str = 'Copy the code', regenerate: str = 'Answer again', edit: str = 'Edit', edit_note: str = 'The messages below this one are removed.', waiting_messages: str = 'Sent when the agent is done', remove: str = 'Remove', good_answer: str = 'Good answer', bad_answer: str = 'Bad answer', rating_comment: str = 'What was wrong? (optional)', newest_message: str = 'Go to the newest message', answers: str = 'Answers', back: str = 'Back', tokens: str = 'Tokens: {count}', tokens_split: str = '{input} in, {output} out', tokens_unknown: str = 'unknown', tokens_at_least: str = 'at least {count}', thinking: str = 'Thinking', thought: str = 'Thought for {seconds} seconds', thought_briefly: str = 'Thought for a moment', tools: Mapping[str, str] = <factory>, tool_running: str = 'running', tool_waiting: str = 'waiting for you', tool_done: str = 'done', tool_denied: str = 'denied', tool_failed: str = 'failed', tools_used: str = 'Used {count} tools', tools_failed: str = '{count} failed', tool_function: str = 'Function', tool_arguments: str = 'Arguments', tool_result: str = 'Result', no_rows: str = 'No rows', inspector: str = 'Inspector', close_inspector: str = 'Close the inspector', inspector_events: str = 'Events', inspector_tools: str = 'Tools', inspector_state: str = 'State', inspector_runs: str = 'Inspector run', inspector_run: str = 'Run {number}', inspector_save: str = 'Save the events', inspector_saved: str = 'Saved as {file}', inspector_not_saved: str = 'The events were not saved: {reason}', inspector_failed: str = 'The run failed: {error}', inspector_stopped: str = 'The run was stopped.', inspector_left_out: str = '{count} more events are not kept, because the run is long.', inspector_not_shown: str = '{count} more lines are only in the saved file.', inspector_no_events: str = 'No events yet. Send a message.', inspector_no_tools: str = 'The agent has named and called no tool.', inspector_no_state: str = 'The agent and the interface share no state.', inspector_frontend: str = 'runs in the interface', inspector_calls: str = 'calls: {count}', inspector_model: str = 'Another model', inspector_cached: str = '{count} from the cache', inspector_cache_write: str = '{count} written to the cache', inspector_reasoning: str = '{count} to think', inspector_conversation: str = 'In this conversation: {count}', subagent: str = 'Sub-agent', subagent_running: str = '{name}: working', subagent_waiting: str = '{name}: waiting for you', subagent_done: str = '{name}: done', subagent_failed: str = '{name}: failed', agent: str = 'Agent', settings: str = 'Settings', question: str = '{tool}?', agent_asks: str = 'The agent asks', approve: str = 'Approve', deny: str = 'Deny', submit: str = 'Send', cancel: str = 'Cancel', approved: str = 'Approved', denied: str = 'Denied', answered: str = 'Sent', cancelled: str = 'Cancelled', expired: str = 'Expired', yes: str = 'Yes', no: str = 'No', choose: str = 'Choose', value_missing: str = '{field} is missing', value_no_number: str = '{field} takes a number, not {value}', value_no_json: str = '{field} takes JSON such as {example}, not {value}', value_invalid: str = '{field} is not valid', value_low: str = '{field} must be {limit} or more', value_high: str = '{field} must be {limit} or less', value_early: str = '{field} must be {limit} or later', value_late: str = '{field} must be {limit} or earlier', value_step: str = '{field} goes up in steps of {limit}', value_order: str = '{field} ends before it starts', required: str = 'required', range_start: str = 'From', range_end: str = 'To', limits: str = '{min} to {max}', search: str = 'Search', no_match: str = 'Nothing found', stars: str = '{count} of {max}', task_waiting: str = 'waiting', task_running: str = 'running', task_done: str = 'done', task_failed: str = 'failed', task_skipped: str = 'skipped', tasks_done: str = '{done} of {count} done', alert_info: str = 'Note', alert_success: str = 'Success', alert_warning: str = 'Warning', alert_danger: str = 'Error', rise: str = 'up', fall: str = 'down', trend: str = 'Trend: {values}', chart: str = 'Chart', more_values: str = '{count} more', diagram: str = 'Diagram', map: str = 'Map', video: str = 'Video', audio: str = 'Sound', larger: str = 'Show {name} larger', smaller: str = 'Close the large picture', earlier: str = 'Show the ones before', further: str = 'Show the next ones', new_tab: str = 'opens in a new tab', rows_shown: str = '{first} to {last} of {count}', earlier_rows: str = 'Earlier rows', later_rows: str = 'Later rows', not_shown: str = 'This chat cannot show {type}.', interface_building: str = 'Drawing', interface_failed: str = 'The agent could not draw its interface.', interface_refused: str = 'This interface of the agent is not shown: {reason}.', function_waiting: str = 'Waiting for an answer', function_failed: str = '{name} failed.', function_unanswered: str = 'The agent did not answer.', question_function: str = 'This button does not answer the question of the agent.', functions_stopped: str = 'Stopped after {count} runs that the card or the agent started without you.', page: str = 'Page', page_note: str = 'Made by the agent', page_loading: str = 'Loading the page', page_failed: str = 'This page cannot be shown: {reason}.', page_closed: str = 'The page was closed, because it tried to leave its frame or sent too many messages.', page_open_link: str = 'The page wants to open this address:', page_send: str = 'The page wants to send this message for you:', page_download: str = 'The page wants to save this on your device:', page_more: str = 'There is more. Scroll to read all of it.', page_context: str = 'The agent gets this from the page with your messages:', page_context_stop: str = 'Do not send it', page_larger: str = 'Full screen', page_smaller: str = 'Leave full screen', open_link: str = 'Open', page_not_shown: str = 'A page that only the web chat shows.', conversations: str = 'Conversations', new_conversation: str = 'New conversation', close_conversations: str = 'Close the list', no_conversations: str = 'No conversations yet', more_conversations: str = 'Show more', conversation_running: str = 'The agent is working', conversation_waiting: str = 'Waits for your answer', search_conversations: str = 'Search the conversations', no_conversation_found: str = 'No conversation has these words', more_actions: str = 'More', pin: str = 'Pin', unpin: str = 'Unpin', pinned: str = 'Pinned', export_markdown: str = 'Save as Markdown', export_json: str = 'Save as JSON', exported: str = 'Saved as {file}', not_exported: str = 'The conversation was not saved: {reason}', user: str = 'User', branch: str = 'Continue in a new conversation', continued: str = '{title} (continued)', rename: str = 'Rename', delete: str = 'Delete', delete_question: str = 'Delete “{title}”?', delete_many: str = 'Delete conversations', delete_many_question: str = 'Delete all conversations, or those without a change for {days} days? Pinned ones go only with all.', delete_old: str = 'Older ones', delete_all: str = 'All', save: str = 'Save', not_saved: str = 'This conversation is not saved: {reason}', busy_elsewhere: str = 'This conversation goes on in another window. Open it again once the agent is done.', kept_as_copy: str = 'This conversation was changed in another window. Yours goes on as a copy.', answer_ready: str = 'The answer is ready', allow_notices: str = 'Tell me when an answer is ready', open_chat: str = 'Open the chat', close_chat: str = 'Close the chat', earlier_messages: str = 'Earlier messages', open_editor: str = 'Open in the editor', no_editor: str = 'Name your editor in the variable VISUAL or EDITOR first.', editor_failed: str = 'The editor did not open: {reason}', quit: str = 'Quit', press_to_quit: str = 'Press {key} to quit.', switch_theme: str = 'Light or dark', image: str = 'Image') -> None

Every text that a chat shows, in English by default.

A name in braces, such as `{key}`, is filled in by the chat. The messages of errors are
not here, because they help the one who runs the agent.

Example:
    ```python
    labels = Labels(
        welcome="Womit kann ich helfen?",
        placeholder="Nachricht schreiben",
        language="de",
        tools={"list_orders": "Bestellungen"},
    )
    web.run("http://127.0.0.1:8000/", labels=labels)
    ```

Members:
    tool(name: str) -> str: Return the words for a tool.
    reasoning(item: ReasoningItem) -> str: Return the line for what the agent thinks.
    problem(name: str, problem: Problem) -> str: Return why the answer of a box is not sent.
    tool_group(group: ToolGroup) -> str: Return the line for several calls in a row.
    subagent_line(item: SubagentItem) -> str: Return the line for a sub-agent.
    usage(usage: Usage, parts: Sequence[str] = ()) -> str: Return how many tokens something took.
    inspected(line: InspectedLine) -> str: Write what a line of the inspector is about.
    usage_of_models(usage: Usage) -> list[str]: Return a line for the tokens of each model, with the parts of the counts.
    tool_status: property: The word for each status of a tool call.
```

### Limit

```text
Limit: model

A value of a `GaugeChart` from which on it has another meaning.

Members:
    value: int | float: Where the meaning starts
    style: Literal['normal', 'muted', 'info', 'success', 'warning', 'danger']: Colour from there on by its meaning
```

### Link

```text
Link: model

One entry of a `Links` widget.

Members:
    title: str: Text of the link
    url: str: Address that starts with https:// or http://
    text: str | None = None: A smaller line below, such as a quotation
    source: str | None = None: Who wrote the page, such as the name of a site
```

### Media

```text
Media(*, picture_hosts: Sequence[str] = (), map_tiles: str | None = None, map_credit: str = '', map_credit_url: str | None = None) -> None

The servers that a chat loads pictures of a terminal and the images of a map from.

Example:
    ```python
    media = Media(
        picture_hosts=["images.example.com"],
        map_tiles="https://tiles.example.com/{z}/{x}/{y}.png",
        map_credit="Example Maps",
    )
    web.run("http://127.0.0.1:8000/", media=media)
    ```
```

### Metric

```text
Metric: model

One figure of a `Metrics` widget.

Members:
    label: str: What the figure is
    value: str | int | float | None: The figure, as a number or as a text. None shows a dash
    unit: str | None = None: Unit of the figure, such as min
    change: str | int | float | None = None: How the figure changed, such as 3 or -12 %. A minus at the start is a fall
    better: Literal['up', 'down'] | None = None: Whether a rise or a fall is good, which gives the change and the trend their colour
    trend: list[int | float | None] = PydanticUndefined: Earlier numbers up to now, which make a small line. None is a gap
    way: property: Whether the figure rose or fell, by its change or else by its trend.
    is_good: property: Whether the way is the better one, None when the card does not say so.
```

### MissingExtraError

```text
MissingExtraError(user: str, extra: str) -> None

A module needs an extra that is not installed.

Args:
    user: The module or command that needs the extra, such as `ag_ui_kit.web`.
    extra: Name of the extra.
```

### NotSentError

```text
NotSentError: class

The chat took nothing of what the user entered, so it stays in the message box.
```

### Option

```text
Option: model

One choice of a `Select` widget.

Members:
    label: str: Text the user sees
    value: str: Value the agent or the handler receives
    text: str | None = None: A smaller line that explains the option
```

### Page

```text
Page(*, title: str, html: str, is_app: bool = False, connects_to: tuple[str, ...] = (), loads_from: tuple[str, ...] = (), arguments: dict[str, Any] = <factory>, result: dict[str, Any] = <factory>, has_result: bool = True, display_modes: tuple[str, ...] | None = None, prefers_full_screen: bool = False, has_context: bool = False) -> None

A page of the agent, ready for a frame that keeps it apart.
```

### PageError

```text
PageError: class

A page of the agent cannot be shown, or it asked for what it may not have.
```

### Picture

```text
Picture: model

The fields of a picture, alone or in a `Gallery`.

Members:
    url: str: Address that starts with https:// or http://, or a data:image/ address with a PNG, JPEG, GIF or WebP picture in base64
    alt: str: What the picture shows, for a channel or a reader that cannot see it
    caption: str | None = None: A line below the picture
```

### Place

```text
Place: model

One place of a `Map`.

Members:
    label: str: Name of the place
    latitude: int | float: Degrees to the north, below zero to the south
    longitude: int | float: Degrees to the east, below zero to the west
    text: str | None = None: A smaller line, such as the address
    coordinates: property: Both numbers as a map writes them, such as `53.55, 9.99`.
```

### Point

```text
Point: model

One point of a `ScatterChart`.

Members:
    x: int | float: Place from left to right
    y: int | float: Place from bottom to top
```

### PointSeries

```text
PointSeries: model

Points of one kind in a `ScatterChart`.

Members:
    name: str: Name of the series, for the legend
    points: list[Point]: The points, in any order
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
    app: property: The script as an ASGI application, for example for `uvicorn.run(agent.app)`.
```

### Series

```text
Series: model

One row of numbers in a chart, such as the waits of one day.

Members:
    name: str: Name of the series, for the legend
    values: list[int | float | None]: One number for each label. None is a gap, never a zero
```

### Store

```text
Store(*args, **kwargs)

What a chat needs from the place that keeps its conversations.

`ConversationStore` keeps them in a SQLite file. A class of the application with these
methods can keep them elsewhere, such as in the database that it has already. The chat
calls each method in a thread, and two of them can run at the same time. A method that
fails raises a `StoreError`, whose text the user sees.

Every method takes the user, and none may return or change what belongs to another one.

Members:
    list_conversations(user: str = '', *, limit: int | None = None, search: str = '') -> list[Conversation]: List the conversations of a user: the pinned ones, then the latest change first.
    find(user: str, conversation_id: str) -> Conversation: Return the entry of one conversation.
    load(user: str, conversation_id: str, *, after: int = 0) -> tuple[int, str] | None: Read what a conversation holds.
    save(user: str, conversation_id: str, content: str, *, revision: int, title: str = '', agent: str = '', text: str = '', status: Literal['idle', 'waiting'] = 'idle') -> bool: Write what a conversation holds, unless somebody else changed it.
    rename(user: str, conversation_id: str, title: str) -> None: Give a conversation another title.
    pin(user: str, conversation_id: str, pinned: bool = True) -> None: Keep a conversation at the top of the list, or let go of it.
    delete(user: str, conversation_id: str) -> None: Delete a conversation. One that is gone already is no error.
```

### StoreError

```text
StoreError: class

The file of conversations cannot be used, or it has no such conversation.
```

### StreamError

```text
StreamError: class

The agent's stream breaks a rule of the AG-UI protocol.
```

### Tab

```text
Tab: model

One tab of a `Tabs` widget.

Members:
    label: str: Text of the tab
    widgets: list[Text | Markdown | Header | Section | Fields | Alert | Badges | Code | BarChart | LineChart | PieChart | ScatterChart | RadarChart | GaugeChart | HeatmapChart | Table | Metrics | Progress | Tasks | Timeline | Tree | Diagram | Divider | Columns | Carousel | Tabs | Collapsible | Actions | Button | Select | Input | NumberInput | DateInput | TimeInput | PasswordInput | TagsInput | Checkbox | Slider | Rating | Image | Gallery | Video | Audio | Links | Map | CustomWidget | UnknownWidget]: The widgets that the tab shows, from top to bottom
```

### Task

```text
Task: model

One step of a `Tasks` widget.

Members:
    title: str: What is to do
    status: Literal['waiting', 'running', 'done', 'failed', 'skipped'] = 'waiting': How far the step has come
    text: str | None = None: A smaller line below, such as the reason of a fault
```

### TimelineEvent

```text
TimelineEvent: model

One event of a `Timeline`.

Members:
    title: str: What happened
    time: str | None = None: When it happened, as the user reads it
    text: str | None = None: Plain text below the title
    style: Literal['normal', 'muted', 'info', 'success', 'warning', 'danger'] = 'normal': Colour of the event by its meaning
```

### TreeNode

```text
TreeNode: model

One entry of a `Tree`, with the entries below it.

Members:
    label: str: Name of the entry
    value: str | int | float | bool | None = None: What stands beside the name, such as a size
    open: bool = False: Whether the entries below it are shown at first
    nodes: list[TreeNode] = PydanticUndefined: The entries below it, in order
```

### Usage

```text
Usage(*, entries: tuple[TokenUsage, ...] = (), is_complete: bool = True) -> None

The tokens of a run, of an answer or of a conversation.

A count is None when the agent did not report it. That is not 0.

Members:
    total_tokens: property: The input and the output together.
    input_tokens: property: What the model read, with the part from a cache.
    output_tokens: property: What the model wrote, with the part that it thought.
    plus(other: Usage) -> Usage: Add the tokens of something else.
```

### catalog_function

```text
catalog_function(function: Callable[..., Any] | None = None, *, name: str | None = None, description: str | None = None, called_by: Caller = 'card', needs_click: bool = False) -> CatalogFunction | Callable[[Callable[..., Any]], CatalogFunction]

Make a function one that a card of the agent can call.

A value shows what it returns. A check passes when it returns True, or
`{"valid": False, "message": "..."}` says why not. A button runs it, and a text that it
returns stands below the button.

Example:
    ```python
    @catalog_function(needs_click=True)
    def reorder(sku: str, count: int = 1) -> str:
        "Order more of an article."
        return f"Ordered {count} of {sku}"

    catalog = Catalog(functions=[reorder], id="https://example.com/shop/v1")
    ```

Args:
    function: The function, when the decorator is used without brackets.
    name: Name the agent sees. Without it, the function's own name.
    description: What it does. Without it, the function's docstring.
    called_by: Who may call it. `card` is a card that the agent drew, `agent` the
        agent itself, which gets the result in its next run, and `both` either.
    needs_click: Whether it runs only when the user presses a button, for a function
        that changes something.

Returns:
    The function, to list in the `functions` of a `Catalog`.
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

## ag_ui_kit.client.items

### ActivityItem

```text
ActivityItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', view_state: Any = None) -> None

Progress the agent reports. `name` is its type and `data` its content.
```

### ApprovalItem

```text
ApprovalItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', message: str = '', arguments: dict[str, Any] = <factory>, status: Literal['open', 'approved', 'denied', 'answered', 'cancelled', 'expired'] = 'open', controls: Card = <factory>) -> None

A question the agent waits for. `name` is the tool that needs the answer, if any.
```

### Item

```text
Item(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '') -> None

One entry of a chat.
```

### MessageItem

```text
MessageItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', role: str = 'assistant', text: str = '', done: bool = True, rating: Literal['up', 'down'] | None = None, comment: str = '', time: datetime | None = None, attachments: tuple[Attachment, ...] = (), pressed: bool = False, usage: Usage | None = None) -> None

A message of the user or the agent.
```

### NoticeItem

```text
NoticeItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', level: Literal['info', 'error'] = 'info', text: str = '', retry: bool = False) -> None

A line about the chat itself, such as an agent that cannot be reached.
```

### ReasoningItem

```text
ReasoningItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', text: str = '', done: bool = False, seconds: float = 0.0) -> None

What the agent thinks before it answers.
```

### StateItem

```text
StateItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '') -> None

A part of the shared state. `name` is its JSON pointer and `data` its value.
```

### SubagentItem

```text
SubagentItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', description: str = '', status: Literal['running', 'waiting', 'done', 'failed'] = 'running', text: str = '') -> None

An agent that the agent gave a part of the work to. `name` is what the agent calls it.

The items that name it in `subagent` come after it, but not always next to each other,
because two sub-agents can work at once.
```

### ToolGroup

```text
ToolGroup(*, items: list[ToolItem]) -> None

Two or more tool calls in a row, which a channel shows as one line that opens.

Members:
    running: property: The call that goes on now, the latest one when there are several.
    failed: property: How many of the calls failed.
```

### ToolItem

```text
ToolItem(*, id: str, name: str = '', card: Card | None = None, data: Any = None, subagent: str = '', run_id: str = '', arguments: dict[str, Any] = <factory>, status: Literal['running', 'waiting', 'done', 'denied', 'failed'] = 'running', text: str = '') -> None

A tool call of the agent, with its result in `data`.

Members:
    result: property: The parsed result, None before it arrives.
```

### WaitingMessage

```text
WaitingMessage(*, id: str, text: str, attachments: tuple[Attachment, ...] = ()) -> None

A message that the user sent during a run. It goes out when the run ends.
```

## ag_ui_kit.client.scripted

### Step

```text
Step(make: Callable[[RunAgentInput], list[BaseEvent | Interrupt]], usage: TokenUsage | None = None) -> None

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
call_tool(name: str, arguments: dict[str, Any] | None = None, *, result: Any, error: str | None = None) -> Step

Call a tool of the agent and return its result.

Args:
    name: Name of the tool.
    arguments: The arguments of the call.
    result: What the tool returns, any JSON value.
    error: Why the tool failed. The call then looks failed.

Returns:
    The step.
```

### delegate

```text
delegate(name: str, steps: Step | Sequence[Step], *, description: str = '', error: str = '', subagent_id: str = '') -> Step

Let a sub-agent do some steps, which may hold another `delegate`.

Args:
    name: Name of the sub-agent.
    steps: What it does. After a step that asks for an approval, it waits.
    description: What the sub-agent is for.
    error: Why it fails after its steps. Without it, it succeeds.
    subagent_id: Its id. With the id of a sub-agent that waits, that one goes on.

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

### report_usage

```text
report_usage(input_tokens: int | None = None, output_tokens: int | None = None, *, model: str | None = None, provider: str | None = None, **parts: int | None) -> Step

Say at the end of the run how many tokens it took, with those of its sub-agents.

Args:
    input_tokens: What the model read. None leaves the count out.
    output_tokens: What the model wrote.
    model: Name of the model.
    provider: Name of its provider.
    **parts: The other counts of AG-UI: `total_tokens`, `reasoning_tokens`,
        `cached_input_tokens` and `cache_write_input_tokens`.

Returns:
    The step. A second one in a run adds the tokens of another model.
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

### think

```text
think(text: str = '') -> Step

Think before the answer, word by word.

Args:
    text: The thoughts. Without them, the agent only says that it thinks.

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
    text_added(item: MessageItem | ReasoningItem, delta: str) -> None: Pass a piece of text on. Without streaming, the text goes out when it is complete.
    item_removed(item: Item) -> None: Remove an item that was posted.
    status_changed(status: Status, suggestions: list[str]) -> None: Pass the status and the suggestions on.
```

## ag_ui_kit.web

### Brand

```text
Brand(*, logo: str | Path | None = 'ag-ui-kit', logo_dark: str | Path | None = None, icon: str | Path | None = 'ag-ui-kit', assistant: str | Path | None = None, user: str | Path | None = None) -> None

The logo of an application and the pictures of the speakers. Every value is optional.

A picture is the path of a file on the server, or an address that starts with https://,
http:// or data:image/. Only the named file is served, never its folder. The logo and
the icon are those of ag-ui-kit until they are set, and None shows none.

Example:
    ```python
    brand = web.Brand(logo="logo.svg", assistant="SA")
    web.run("http://127.0.0.1:8000/", title="Shop Assistant", brand=brand)
    ```

Members:
    variables() -> dict[str, str]: Write the pictures of the speakers as CSS variables for the element of a chat.
    classes() -> str: Return the CSS classes that make room for the pictures of the speakers.
```

### Colors

```text
Colors(*, primary: str | None = None, page: str | None = None, surface: str | None = None, quiet: str | None = None, text: str | None = None, muted: str | None = None, border: str | None = None, control: str | None = None, success: str | None = None, warning: str | None = None, danger: str | None = None) -> None

The colours of a chat by their role, each as `#rrggbb`. One left out keeps its default.

Members:
    given() -> dict[str, str]: Return the colours that are set, by role.
```

### Recording

```text
Recording(*, data: bytes, media_type: str) -> None

What the user said, as the browser recorded it.

Members:
    file_name: property: A name with the right ending, which many services need.
```

### Theme

```text
Theme(*, light: Colors = <factory>, dark: Colors = <factory>, mode: Literal['light', 'dark', 'system'] = 'system', font: str | None = None, mono_font: str | None = None, radius: int | None = None, css: str | Path | None = None) -> None

The colours, fonts and corners of a chat. Every value is optional.

A theme changes the chat only, and not the page around it.

Example:
    ```python
    theme = web.Theme(light=web.Colors(primary="#0f766e"), radius=4)
    web.run("http://127.0.0.1:8000/", theme=theme)
    ```

Members:
    colors(mode: _Mode) -> dict[str, str]: Return every colour of a mode, as the page shows it.
    variables() -> dict[str, str]: Write the theme as CSS variables for the element around a chat.
    classes() -> str: Return the CSS classes of the element around a chat.
```

### Voice

```text
Voice(*, transcribe: Transcribe | None = None, read_aloud: bool = False, language: str = '', max_seconds: int = 120) -> None

Lets the user speak a message, and hear an answer.

The recording goes to the server of the application and there to `transcribe`, and to
nobody else. An answer is read by a voice of the user's device, so its text goes nowhere.

Example:
    ```python
    async def transcribe(recording):
        file = (recording.file_name, recording.data)
        answer = await client.audio.transcriptions.create(model=MODEL, file=file)
        return answer.text


    web.run("http://127.0.0.1:8000/", voice=web.Voice(transcribe=transcribe))
    ```
```

### WebChannel

```text
WebChannel(components: ComponentRegistry | None = None, *, on_interaction: Callable[[Interaction], Any] | None = None, on_status: Callable[[Status, list[str]], None] | None = None, labels: Labels | None = None, draw_actions: Callable[[MessageItem], None] | None = None, on_retry: Callable[[], Any] | None = None, tool_groups: Callable[[], list[ToolGroup]] | None = None, on_edit: Callable[[MessageItem, str], Any] | None = None, on_branch: Callable[[MessageItem], Any] | None = None, times: bool = False, draw_page: Callable[[ActivityItem], bool] | None = None, show_page: Callable[[str], None] | None = None, close_page: Callable[[str], Awaitable[None]] | None = None, media: Media | None = None) -> None

Draws the items of a chat into the current place of a NiceGUI page.

Args:
    components: Functions that draw NiceGUI elements in place of a card.
    on_interaction: Called with each click and choice of the user. When it returns
        False, a list goes back to the choice it had before.
    on_status: Called with the status of the chat and the messages to offer.
    labels: The texts of the interface.
    draw_actions: Draws the buttons below a complete answer.
    on_retry: Called when the user wants a broken run to start again.
    tool_groups: Returns the tool calls that are shown as one line.
    on_edit: Called with a message of the user and its new text. When it returns a
        task, the box sends nothing more until that has ended.
    on_branch: Called with a message of the user to go on from in a new
        conversation. Without it, no button offers that.
    times: Whether each message shows when it was written.
    draw_page: Draws a page of the agent, and returns False for another activity.
        Without it, a card shows the text beside the page.
    show_page: Called with the id of an item with a page, when the item changed.
    close_page: Called with the id of an item before its page is removed.
    media: From which server the images of a map come.

Members:
    start() -> None: Draw the empty list of items at the current place of the page.
    stop() -> None: Let go of the page. Its elements go with the page.
    render(card: Card) -> ui.card: Draw a card at the current place of the page, without passing clicks on.
    post(item: Item) -> _View: Add an item at the end of the list.
    update(ref: _View, item: Item) -> None: Draw an item again, if something visible changed.
    stream(ref: _View, item: MessageItem | ReasoningItem, delta: str) -> None: Show the text of a message or of reasoning up to now, or a moment later.
    delete(ref: _View) -> None: Remove an item from the page.
    decode_interaction(payload: _Action) -> Interaction: Read a click or a choice on a card.
    set_status(status: Status, suggestions: list[str]) -> None: Pass the status on to the page around the list.
```

### chat

```text
chat(agent: str | Agent | Agents, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: SessionHeaders | None = None, settings: Card | None = None, forwarded_props: Mapping[str, Any] | None = None, labels: Labels | None = None, message_actions: Mapping[str, MessageHandler] | None = None, on_rating: MessageHandler | None = None, on_error: ErrorHandler | None = None, on_usage: UsageHandler | None = None, show_usage: bool = False, conversations: Store | None = None, user: str = '', attachments: Attachments | None = None, commands: Iterable[Command] = (), a2ui: A2UI | None = None, apps: Apps | None = None, media: Media | None = None, inspector: bool = False, theme: Theme | None = None, brand: Brand | None = None, voice: Voice | None = None, parts: Parts | None = None, keep_running: float | None = 3600.0, times: bool = False, notices: bool = True, layout: Layout = 'inline', is_open: bool = False) -> ChatSession

Put a chat with an agent into the current place of a NiceGUI page.

The chat fills the height of the element around it, which needs a height of its own. With
`user`, a reload of the page keeps the conversation, and the agent works on meanwhile.
Without it, nobody can tell who opens the next page, so the conversation ends with this
one.

Example:
    ```python
    @ui.page("/")
    def page():
        with ui.column().classes("w-full h-screen"):
            web.chat("http://127.0.0.1:8000/")
    ```

Args:
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. A mapping of
        a name and an agent lets the user choose between several.
    title: Title of the chat. Without it, the name the agent gives.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw NiceGUI elements in place of a card.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them after
        each run. The chat does not wait for an async one.
    context: What the agent should know, as a description and a value, or a function that
        returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button that
        starts them.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization, or a
        function of the session that returns them, sync or async. It is called before
        each request, so each user can have a token of their own. With several agents,
        each address gets them.
    settings: A card of lists and boxes, such as one for the model, that a button beside
        the message box opens. The agent gets the values with each run, in
        `forwarded_props` by the id of the box.
    forwarded_props: Values that the agent gets with each run, in the field of AG-UI with
        this name. The user does not see them.
    labels: The texts of the interface, for another language.
    message_actions: Functions of an answer and the session, by the label of the button
        that each answer shows for them.
    on_rating: Takes an answer that the user rated good or bad, with the session.
        Without it, no rating is asked for.
    on_error: Takes each error of a run, a front-end tool or a card, for example to
        report it.
    on_usage: Takes the tokens of each run that the agent reports, with the session,
        for example to count them for each user.
    show_usage: Whether a line below each answer says how many tokens it took.
    conversations: Where to keep the conversations, which the chat lists. Without it,
        nothing is kept.
    user: The user of this page, who sees no conversations of others. `conversations`
        needs it.
    attachments: Which files the user may send, by a button, by dropping or by pasting.
        Without it, none.
    commands: What the user can start with a slash in the message box.
    a2ui: Lets the agent draw interfaces such as forms and tables. Without it, it
        cannot.
    apps: Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps
        them apart. Without it, their text.
    media: From which server the images of a map come. Without it, a map is a list of
        its places.
    inspector: Whether to show a button that opens the events, the tools and the
        state of the agent. Leave it out where others use the chat.
    theme: Colours, fonts and corners of the chat.
    brand: Logo and pictures of the speakers.
    voice: Lets the user speak a message, or hear an answer. Without it, neither.
    parts: Functions of the session that draw a part of the chat with NiceGUI elements:
        `title`, `welcome` or `footer`.
    keep_running: How many seconds the agent works on when no page shows its
        conversation, for a chat with `user`. None sets no limit, and with 0 a run ends
        with its page.
    times: Whether each message shows when it was written.
    notices: Whether the browser says that an answer is ready, or that the agent asks,
        while the user looks at another window.
    layout: `inline` for the current place, `sidebar` for a panel at the side of the
        window, or `popup` for a window above a button in the corner. The button opens
        both, and they cover the page without a change to it.
    is_open: Whether a sidebar or a popup is open from the start.

Returns:
    The conversation, for example to send a message from another part of the page.

Raises:
    ValueError: `conversations` comes without `user`, `layout` is unknown, or
        `keep_running` is below 0.
```

### draw_card

```text
draw_card(card: models.Card, on_action: OnAction | None = None, *, no_rows: str | None = None, labels: Labels | None = None, components: ComponentRegistry | None = None, media: Media | None = None) -> ui.card

Draw a card at the current place of the page.

Args:
    card: The card.
    on_action: Called when the user clicks a button, or makes a choice in a card without
        a button.
    no_rows: What an empty table or chart says. Without it, the text of `labels`.
    labels: The texts of the interface, for another language.
    components: Functions that draw custom widgets.
    media: From which server the images of a map come.

Returns:
    The NiceGUI element that holds the card.
```

### draw_logo

```text
draw_logo(brand: Brand | None = None) -> None

Draw the logo of a brand at the current place of a NiceGUI page.

Args:
    brand: The brand. Without it, the icon of ag-ui-kit.
```

### draw_mode_button

```text
draw_mode_button(labels: Labels | None = None) -> None

Draw a button that switches the page between light and dark.

The page follows the system of the user until the first click. The browser keeps the
choice for a year, for every page of the same server. `web.run` draws the button itself.

Args:
    labels: The texts of the chat. `switch_theme` is the name of the button.

Example:
    ```python
    with ui.header():
        web.draw_mode_button()
    web.chat("http://127.0.0.1:8000/", layout="popup")
    ```
```

### favicon

```text
favicon(brand: Brand | None = None) -> str | Path

Return the icon of the browser tab for a page of your own, such as one with `web.chat`.

`web.run` sets the icon itself.

Args:
    brand: The signs of the application. Without it, the icon is that of ag-ui-kit.

Returns:
    An address, a file, or a text as a drawing, because NiceGUI draws one character only.

Example:
    ```python
    ui.run(favicon=web.favicon())
    ```
```

### run

```text
run(agent: str | Agent | Agents, *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Suggestions = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, ActionHandler] | None = None, state: Any = None, headers: SessionHeaders | None = None, settings: Card | None = None, forwarded_props: Mapping[str, Any] | None = None, labels: Labels | None = None, message_actions: Mapping[str, MessageHandler] | None = None, on_rating: MessageHandler | None = None, on_error: ErrorHandler | None = None, on_usage: UsageHandler | None = None, show_usage: bool = False, conversations: Store | None = None, user: Callable[[], Any] | None = None, attachments: Attachments | None = None, commands: Iterable[Command] = (), a2ui: A2UI | None = None, apps: Apps | None = None, media: Media | None = None, inspector: bool = False, theme: Theme | None = None, brand: Brand | None = None, voice: Voice | None = None, parts: Parts | None = None, keep_running: float | None = 3600.0, times: bool = False, notices: bool = True, host: str = '127.0.0.1', port: int = 8080, show: bool = True) -> None

Serve a chat with an agent as a web app, until the program is stopped.

Each browser tab has a conversation of its own, which a reload of the page keeps. With
`conversations`, a user finds the earlier ones in a list beside the chat.

Example:
    ```python
    from ag_ui_kit import web

    web.run("http://127.0.0.1:8000/", title="Shop Assistant")
    ```

Args:
    agent: Address of an AG-UI agent, or an agent such as `ScriptedAgent`. A mapping of
        a name and an agent lets the user choose between several.
    title: Title of the chat. Without it, the name the agent gives.
    cards: Functions that turn a result, a state or an activity into a card.
    components: Functions that draw NiceGUI elements in place of a card.
    tools: Front-end tools the agent may call.
    suggestions: Messages to offer, or a function of the session that returns them after
        each run. The chat does not wait for an async one.
    context: What the agent should know, as a description and a value, or a function that
        returns the value at each run.
    actions: Functions of an interaction and the session, by the id of the button that
        starts them.
    state: The shared state the conversation starts from.
    headers: Headers for every request to an address, such as an authorization, or a
        function of the session that returns them, sync or async. It is called before
        each request, so each user can have a token of their own. With several agents,
        each address gets them.
    settings: A card of lists and boxes, such as one for the model, that a button beside
        the message box opens. The agent gets the values with each run, in
        `forwarded_props` by the id of the box.
    forwarded_props: Values that the agent gets with each run, in the field of AG-UI with
        this name. The user does not see them.
    labels: The texts of the interface, for another language.
    message_actions: Functions of an answer and the session, by the label of the button
        that each answer shows for them.
    on_rating: Takes an answer that the user rated good or bad, with the session.
        Without it, no rating is asked for.
    on_error: Takes each error of a run, a front-end tool or a card, for example to
        report it.
    on_usage: Takes the tokens of each run that the agent reports, with the session,
        for example to count them for each user.
    show_usage: Whether a line below each answer says how many tokens it took.
    conversations: Where to keep the conversations, which the chat lists. Without it,
        nothing is kept.
    user: Returns the name of the user of the current page, who sees no conversations
        of others. For an empty name or None, nothing is kept. `host` has to be this
        computer without it.
    attachments: Which files the user may send, by a button, by dropping or by pasting.
        Without it, none.
    commands: What the user can start with a slash in the message box.
    a2ui: Lets the agent draw interfaces such as forms and tables. Without it, it
        cannot.
    apps: Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps
        them apart. Without it, their text.
    media: From which server the images of a map come. Without it, a map is a list of
        its places.
    inspector: Whether to show a button that opens the events, the tools and the
        state of the agent. Leave it out where others use the chat.
    theme: Colours, fonts and corners of the chat.
    brand: Logo and pictures of the speakers.
    voice: Lets the user speak a message, or hear an answer. Without it, neither.
    parts: Functions of the session that draw a part of the chat with NiceGUI elements:
        `title`, `welcome` or `footer`.
    keep_running: How many seconds the agent works on when no page shows its
        conversation. None sets no limit, and with 0 a run ends with its page.
    times: Whether each message shows when it was written.
    notices: Whether the browser says that an answer is ready, or that the agent asks,
        while the user looks at another window.
    host: Address to listen on. The default is reached from this computer only.
    port: Port to listen on.
    show: Whether to open the chat in a browser.

Raises:
    ValueError: `conversations` comes without `user`, and `host` is not this computer,
        or `keep_running` is below 0.
```

## ag_ui_kit.terminal

### ChatApp

```text
ChatApp(agent: str | Agent | Mapping[str, str | Agent], *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Sequence[str] | Callable[[ChatSession], Any] = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, Callable[[Interaction, ChatSession], Any]] | None = None, state: Any = None, headers: Mapping[str, str] | Callable[[ChatSession], Any] | None = None, settings: Card | None = None, forwarded_props: Mapping[str, Any] | None = None, labels: Labels | None = None, message_actions: Mapping[str, Callable[[MessageItem, ChatSession], Any]] | None = None, on_rating: Callable[[MessageItem, ChatSession], Any] | None = None, on_error: Callable[[Exception], Any] | None = None, on_usage: Callable[[Usage, ChatSession], Any] | None = None, show_usage: bool = False, conversations: Store | None = None, user: str = '', attachments: Attachments | None = None, commands: Iterable[Command] = (), a2ui: A2UI | None = None, apps: Apps | None = None, media: Media | None = None, inspector: bool = False, theme: Theme | Sequence[Theme] | None = None, parts: Mapping[Literal['title', 'welcome', 'footer'], Callable[[ChatSession], Widget]] | None = None, times: bool = False, notices: bool = True) -> None

A chat in the terminal.

Args:
    agent (str | Agent | Agents): Address of an AG-UI agent, or an agent such as
        `ScriptedAgent`. For several agents to choose from, a mapping of a name and
        an agent, which starts with the first one.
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
    headers (SessionHeaders | None): Headers for every request to an address, such as an
        authorization, or a function of the session that returns them, sync or async. It
        is called before each request.
    settings (Card | None): A card of lists and boxes, such as one for the model, that F5
        opens. The agent gets the values with each run, in `forwarded_props` by the id
        of the box.
    forwarded_props (Mapping[str, Any] | None): Values that the agent gets with each run,
        in the field of AG-UI with this name.
    labels (Labels | None): The texts of the interface, for another language.
    message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and
        the session, by their label in the footer. The keys 1 to 9 start them.
    on_rating (MessageHandler | None): Takes an answer that the user rated good or
        bad, with the session. Without it, no rating is asked for.
    on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
        card, for example to report it.
    on_usage (UsageHandler | None): Takes the tokens of each run that the
        agent reports, with the session, for example to count them for each user.
    show_usage (bool): Whether a line below each answer says how many tokens it
        took.
    conversations (Store | None): Where to keep the conversation and the
        earlier ones, which Ctrl+L lists. Without it, nothing is kept.
    user (str): Whose conversations these are. The chat shows no others.
    attachments (Attachments | None): Which files the user may send. Without it,
        none.
    commands (Iterable[Command]): What the user can start with a slash in the
        message box.
    a2ui (A2UI | None): Lets the agent draw interfaces such as forms and tables. Without
        it, it cannot.
    apps (Apps | None): Allows pages of the agent, which are MCP Apps or HTML. The terminal
        shows their text and never opens them.
    media (Media | None): From which servers the terminal draws pictures, where it
        can. Without it, it shows their title and address.
    inspector (bool): Whether F12 opens the events, the tools and the state of the
        agent. Leave it out where others use the chat.
    theme (Theme | Sequence[Theme] | None): The colours of the app, or a dark
        and a light theme that Ctrl+T switches between.
    parts (Parts | None): Functions of the session that return a Textual widget for a
        part of the chat: `title`, `welcome` or `footer`.
    times (bool): Whether each message shows when it was written.
    notices (bool): Whether the terminal rings and marks the title of its window when
        an answer is ready, or the agent asks, while the user looks at another one.

Raises:
    TypeError: `theme` is not a theme.
    ValueError: `theme` holds a value that is not a colour, or two themes that are
        not a dark and a light one. `parts` has an unknown name, or there are more
        than nine `message_actions`.

Members:
    run_async(*, headless: bool = False, **options: Any) -> None: Run the chat until the user leaves it.
    on_event(event: Event) -> None: Pass an event on, but not a second quick Enter that would reach something else.
    compose() -> Iterable[Widget]: Lay out the screen.
    on_mount() -> None: Start to draw the chat.
    on_unmount() -> None: Stop the run and close the connection to the agent.
    on_app_focus() -> None: Take the sign out of the title when the user is back.
    check_action(action: str, parameters: tuple[object, Ellipsis]) -> bool | None: Offer an action in the footer only while it does something.
    ask(text: str) -> None: Send a message of the user. The chat shows the answer as it arrives.
    action_scroll_chat(way: Literal['up', 'down']) -> None: Go one page through the chat.
    action_focus_next() -> None: Go to the next control. The first one is in the question that waits.
    action_help_quit() -> None: Say which key quits, because Ctrl+C does not.
    action_quit() -> None: Close the chat, and save what a run has brought so far.
    action_retry() -> None: Start the run again that ended with an error.
    action_newest_message() -> None: Go to the end of the chat, and follow the answer again.
    action_to_answer() -> None: Go to the newest answer, or from an answer to the one before it.
    action_to_own_message() -> None: Go to the newest message that the user can change, or to the one before it.
    action_add_files() -> None: Open the line for the path of a file.
    action_search_messages() -> None: Look for an earlier message, which then stands in the message box.
    action_open_editor() -> None: Open the message in the editor of the user.
    action_show_conversations() -> None: Show the conversations that the chat keeps.
    action_show_agents() -> None: Show the agents to choose from.
    action_show_settings() -> None: Show the settings of the agent.
    action_show_inspector() -> None: Show the events, the tools and the state of the agent.
    action_to_message() -> None: Go back to the message box.
    action_stop_run() -> None: Stop the agent's run.
    action_switch_theme() -> None: Change between the dark and the light theme.
```

### TerminalChannel

```text
TerminalChannel(session: ChatSession, components: ComponentRegistry | None = None, *, welcome: Callable[[], Widget] | None = None, times: bool = False) -> None

Draws a chat in a Textual app. The app mounts `view` and passes its clicks on.

Args:
    session (ChatSession): The chat to draw.
    components (ComponentRegistry | None): Functions that return a Textual widget
        in place of a card.
    welcome (Callable[[], Widget] | None): Draws what an empty chat shows, in
        place of the greeting.
    times (bool): Whether each message shows when it was written.

Members:
    start() -> None: Keep the newest item in sight. The view must be mounted.
    stop() -> None: End the open text streams.
    render(card: Card) -> Widget: Draw a card.
    post(item: Item) -> ItemView: Add an item at the end of the chat.
    update(ref: ItemView, item: Item) -> None: Draw a changed item in its place.
    stream(ref: ItemView, item: MessageItem | ReasoningItem, delta: str) -> None: Add streamed text to a message or to reasoning.
    delete(ref: ItemView) -> None: Remove an item.
    decode_interaction(payload: Pressed | Given) -> Interaction: Turn a click on a card's button, or a choice in a card without one, into an
    set_status(status: Literal['idle', 'running', 'waiting'], suggestions: Sequence[str]) -> None: Tell the app what the chat does now.
```

### draw_card

```text
draw_card(card: models.Card, labels: Labels | None = None, *, components: ComponentRegistry | None = None, media: Media | None = None, before: Kept | None = None) -> Widget

Draw a card.

Args:
    card (models.Card): The card.
    labels (Labels | None): The texts of the interface, for another language.
    components (ComponentRegistry | None): Functions that draw custom widgets.
    media (Media | None): From which servers pictures are loaded.
    before (Kept | None): What `keep_card` read from the last drawing of the card.

Returns:
    Widget: One widget that holds the drawn card.
```

### run

```text
run(agent: str | Agent | Mapping[str, str | Agent], *, title: str | None = None, cards: ComponentRegistry | None = None, components: ComponentRegistry | None = None, tools: Iterable[FrontendTool] = (), suggestions: Sequence[str] | Callable[[ChatSession], Any] = (), context: Mapping[str, Any] | None = None, actions: Mapping[str, Callable[[Interaction, ChatSession], Any]] | None = None, state: Any = None, headers: Mapping[str, str] | Callable[[ChatSession], Any] | None = None, settings: Card | None = None, forwarded_props: Mapping[str, Any] | None = None, labels: Labels | None = None, message_actions: Mapping[str, Callable[[MessageItem, ChatSession], Any]] | None = None, on_rating: Callable[[MessageItem, ChatSession], Any] | None = None, on_error: Callable[[Exception], Any] | None = None, on_usage: Callable[[Usage, ChatSession], Any] | None = None, show_usage: bool = False, conversations: Store | None = None, user: str = '', attachments: Attachments | None = None, commands: Iterable[Command] = (), a2ui: A2UI | None = None, apps: Apps | None = None, media: Media | None = None, inspector: bool = False, theme: Theme | Sequence[Theme] | None = None, parts: Mapping[Literal['title', 'welcome', 'footer'], Callable[[ChatSession], Widget]] | None = None, times: bool = False, notices: bool = True) -> None

Open a chat with an agent in the terminal, until the user quits.

Args:
    agent (str | Agent | Agents): Address of an AG-UI agent, or an agent such as
        `ScriptedAgent`. For several agents to choose from, a mapping of a name and an
        agent, which starts with the first one.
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
    headers (SessionHeaders | None): Headers for every request to an address, such as an
        authorization, or a function of the session that returns them, sync or async. It
        is called before each request.
    settings (Card | None): A card of lists and boxes, such as one for the model, that F5
        opens. The agent gets the values with each run, in `forwarded_props` by the id
        of the box.
    forwarded_props (Mapping[str, Any] | None): Values that the agent gets with each run,
        in the field of AG-UI with this name.
    labels (Labels | None): The texts of the interface, for another language.
    message_actions (Mapping[str, MessageHandler] | None): Functions of an answer and the
        session, by their label in the footer. The keys 1 to 9 start them.
    on_rating (MessageHandler | None): Takes an answer that the user rated good or bad,
        with the session. Without it, no rating is asked for.
    on_error (ErrorHandler | None): Takes each error of a run, a front-end tool or a
        card, for example to report it.
    on_usage (UsageHandler | None): Takes the tokens of each run that the
        agent reports, with the session, for example to count them for each user.
    show_usage (bool): Whether a line below each answer says how many tokens it
        took.
    conversations (Store | None): Where to keep the conversation and the
        earlier ones, which Ctrl+L lists. Without it, nothing is kept.
    user (str): Whose conversations these are. The chat shows no others.
    attachments (Attachments | None): Which files the user may send. Without it, none.
    commands (Iterable[Command]): What the user can start with a slash in the message
        box.
    a2ui (A2UI | None): Lets the agent draw interfaces such as forms and tables. Without
        it, it cannot.
    apps (Apps | None): Allows pages of the agent, which are MCP Apps or HTML. The terminal
        shows their text and never opens them.
    media (Media | None): From which servers the terminal draws pictures, where it
        can. Without it, it shows their title and address.
    inspector (bool): Whether F12 opens the events, the tools and the state of the
        agent. Leave it out where others use the chat.
    theme (Theme | Sequence[Theme] | None): The colours of the app, or a dark and a
        light theme that Ctrl+T switches between.
    parts (Parts | None): Functions of the session that return a Textual widget for a
        part of the chat: `title`, `welcome` or `footer`.
    times (bool): Whether each message shows when it was written.
    notices (bool): Whether the terminal rings and marks the title of its window when an
        answer is ready, or the agent asks, while the user looks at another one.

Raises:
    TypeError: `theme` is not a theme.
    ValueError: `theme` holds a value that is not a colour, or two themes that are not
        a dark and a light one. `parts` has an unknown name, or there are more than nine
        `message_actions`.
```
