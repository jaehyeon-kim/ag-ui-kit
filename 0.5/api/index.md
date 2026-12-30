# Python API

The public classes and functions of ag-ui-kit, from their docstrings. The names under [Client](#client), [Cards](#cards), [Channels](#channels) and [Errors](#errors) are imported from `ag_ui_kit`, unless an entry shows another module. The [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/index.md) show how the parts work together.

______________________________________________________________________

## Client

`ChatSession` is a conversation with an agent, without a user interface. The other classes are its options, or what it passes to a function.

## ag_ui_kit.ChatSession

```python
ChatSession(
    agent,
    *,
    title=None,
    cards=None,
    components=None,
    tools=(),
    suggestions=(),
    context=None,
    actions=None,
    state=None,
    headers=None,
    settings=None,
    forwarded_props=None,
    labels=None,
    message_actions=None,
    on_rating=None,
    on_error=None,
    on_usage=None,
    show_usage=False,
    conversations=None,
    user="",
    attachments=None,
    commands=(),
    a2ui=None,
    apps=None,
    media=None,
    inspector=False,
)
```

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

| Name              | Type                           | Description                                                                                                                         | Default                                                                                                                                                                                                                                                      |
| ----------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `agent`           | \`str                          | Agent                                                                                                                               | Agents\`                                                                                                                                                                                                                                                     |
| `title`           | \`str                          | None\`                                                                                                                              | Title of the chat. Without it, the name of the chosen agent, or the name that a single agent's capabilities give.                                                                                                                                            |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                              | Functions that turn a result, a state or an activity into a card.                                                                                                                                                                                            |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                              | Functions that draw with the toolkit of one channel instead.                                                                                                                                                                                                 |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                                 | `()`                                                                                                                                                                                                                                                         |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. The chat does not wait for an async one.          | `()`                                                                                                                                                                                                                                                         |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                              | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                                                                                                                  |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                              | Functions of an interaction and the session, by the id of the button that starts them. A click without one sends the value or label of the button as the user's message.                                                                                     |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                      | `None`                                                                                                                                                                                                                                                       |
| `headers`         | \`SessionHeaders               | None\`                                                                                                                              | Headers for every request to an address, such as an authorization, or a function of the session that returns them, sync or async. It is called before each request, so each user can have a token of their own. With several agents, each address gets them. |
| `settings`        | \`Card                         | None\`                                                                                                                              | A card of lists and boxes, such as one for the model, that the user opens beside the message box. The agent gets the values with each run, in forwarded_props by the id of the box.                                                                          |
| `forwarded_props` | \`Mapping[str, Any]            | None\`                                                                                                                              | Values that the agent gets with each run, in the field of AG-UI with this name. The user does not see them.                                                                                                                                                  |
| `labels`          | \`Labels                       | None\`                                                                                                                              | The texts of the interface, for another language.                                                                                                                                                                                                            |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                              | Functions of an answer and the session, by the label of the button that each answer shows for them.                                                                                                                                                          |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                              | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                                                                                                                       |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                              | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                                                                                                             |
| `on_usage`        | \`UsageHandler                 | None\`                                                                                                                              | Takes the tokens of each run that the agent reports, with the session, for example to count them for each user.                                                                                                                                              |
| `show_usage`      | `bool`                         | Whether a line below each answer says how many tokens it took.                                                                      | `False`                                                                                                                                                                                                                                                      |
| `conversations`   | \`Store                        | None\`                                                                                                                              | Where to keep the conversation and the earlier ones. Without it, nothing is kept.                                                                                                                                                                            |
| `user`            | `str`                          | Whose conversations these are. A session sees no others.                                                                            | `''`                                                                                                                                                                                                                                                         |
| `attachments`     | \`Attachments                  | None\`                                                                                                                              | Which files the user may send. Without it, none.                                                                                                                                                                                                             |
| `commands`        | `Iterable[Command]`            | What the user can start with a slash in the message box.                                                                            | `()`                                                                                                                                                                                                                                                         |
| `a2ui`            | \`A2UI                         | None\`                                                                                                                              | Lets the agent draw interfaces such as forms and tables. Without it, what the agent sends for them is shown as any other activity or result.                                                                                                                 |
| `apps`            | \`Apps                         | None\`                                                                                                                              | Shows pages of the agent, which are MCP Apps or HTML. Without it, what the agent sends for them is shown as any other activity.                                                                                                                              |
| `media`           | \`Media                        | None\`                                                                                                                              | From which servers pictures in the terminal and the images of a map come. Without it, from none.                                                                                                                                                             |
| `inspector`       | `bool`                         | Whether to keep the events of the last runs, and to show them with the tools and the state. It is for the one who builds the agent. | `False`                                                                                                                                                                                                                                                      |

Raises:

| Type         | Description                                                                                                                                                                                              |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ValueError` | headers is given without an address, settings has a button, a password, no box or a box without a value that it needs, two tools or commands have the same name, or agent is a mapping without an agent. |

### a2ui

```python
a2ui = a2ui
```

What the agent may draw, or None for nothing.

### agent

```python
agent
```

The agent that the chat talks to.

### agent_name

```python
agent_name = next(iter(agents))
```

The name of the chosen agent, empty with a single agent.

### agent_names

```python
agent_names = (
    list(agents) if isinstance(agent, Mapping) else []
)
```

The names of the agents that the user chooses from, empty with a single agent.

### apps

```python
apps = apps
```

Which pages of the agent are shown, or None for none.

### attachments

```python
attachments = attachments
```

Which files the user may send, or None for no files.

### conversations

```python
conversations = conversations
```

Where the conversation is kept, or None.

### has_settings

```python
has_settings
```

Whether the application gave a card of settings.

### inspector

```python
inspector = Inspector() if inspector else None
```

The events of the last runs, or None when nobody asked for them.

### items

```python
items = []
```

What the chat shows, from top to bottom.

### labels

```python
labels = labels or Labels()
```

The texts of the interface.

### media

```python
media = media or Media()
```

From which servers pictures and the images of a map come.

### message_actions

```python
message_actions = dict(message_actions or {})
```

The functions of the application for an answer, by label.

### messages

```python
messages
```

The messages of the conversation, as AG-UI holds them.

### on_rating

```python
on_rating = on_rating
```

Takes a rated answer. None hides the rating.

### settings

```python
settings
```

What the user chose in the settings, by the id of the box.

### show_usage

```python
show_usage = show_usage
```

Whether a line below each answer says how many tokens it took.

### state

```python
state
```

The shared state as the last event left it.

### suggestions

```python
suggestions = []
```

The messages to offer now, empty while a run goes.

### takes_files

```python
takes_files
```

Whether the user may send files, and the agent does not refuse all of them.

### thread_id

```python
thread_id = str(uuid4())
```

The AG-UI thread, one for each conversation.

### title

```python
title
```

The title of the chat.

### usage

```python
usage = Usage()
```

The tokens that the conversation took, as far as the agent reports them.

### user

```python
user = user
```

Whose conversations the session sees.

### waiting

```python
waiting = []
```

The messages that go out when the run ends, from the first to the last. After a run that failed or was stopped they stay here, see `take_waiting`.

### add_listener

```python
add_listener(listener)
```

Tell a listener about every change from now on.

Parameters:

| Name       | Type              | Description                                                | Default    |
| ---------- | ----------------- | ---------------------------------------------------------- | ---------- |
| `listener` | `SessionListener` | The listener. Its methods are awaited one after the other. | *required* |

### attach

```python
attach(name, data, media_type=None, *, count=1)
```

Check a file that the user chose, for `send`.

Parameters:

| Name         | Type    | Description                                   | Default                                                   |
| ------------ | ------- | --------------------------------------------- | --------------------------------------------------------- |
| `name`       | `str`   | The name of the file.                         | *required*                                                |
| `data`       | `bytes` | Its content.                                  | *required*                                                |
| `media_type` | \`str   | None\`                                        | Its type, as the browser says, or None to go by the name. |
| `count`      | `int`   | How many files the message has with this one. | `1`                                                       |

Returns:

| Type         | Description |
| ------------ | ----------- |
| `Attachment` | The file.   |

Raises:

| Type              | Description                                    |
| ----------------- | ---------------------------------------------- |
| `AttachmentError` | The file cannot be sent. The message says why. |

### attach_path

```python
attach_path(path, *, count=1)
```

Read a file of this computer, for `send`.

Parameters:

| Name    | Type  | Description                                   | Default                                |
| ------- | ----- | --------------------------------------------- | -------------------------------------- |
| `path`  | \`str | Path\`                                        | The file. ~ is the folder of the user. |
| `count` | `int` | How many files the message has with this one. | `1`                                    |

Returns:

| Type         | Description |
| ------------ | ----------- |
| `Attachment` | The file.   |

Raises:

| Type              | Description                                            |
| ----------------- | ------------------------------------------------------ |
| `AttachmentError` | The file cannot be read or sent. The message says why. |

### branch

```python
branch(message_id)
```

Go on from a message in a new conversation. This one stays as it is.

The new one has all up to the answer, or all before a message of the user. It starts from the shared state as it is now.

Parameters:

| Name         | Type  | Description                             | Default    |
| ------------ | ----- | --------------------------------------- | ---------- |
| `message_id` | `str` | The answer, or the message of the user. | *required* |

Returns:

| Type             | Description                                                                       |
| ---------------- | --------------------------------------------------------------------------------- |
| `WaitingMessage` | The message of the user for the message box, in which they change it. It is empty |
| `WaitingMessage` | after an answer.                                                                  |

Raises:

| Type            | Description                                                 |
| --------------- | ----------------------------------------------------------- |
| `ChatBusyError` | A run is going or an approval is open.                      |
| `StoreError`    | The session keeps no conversations, or they cannot be read. |
| `ValueError`    | No message has this id.                                     |

### call_page_tool

```python
call_page_tool(item, name, arguments)
```

Call a tool of the MCP server for an app that the chat shows.

Parameters:

| Name        | Type   | Description                          | Default    |
| ----------- | ------ | ------------------------------------ | ---------- |
| `item`      | `Item` | The item of the app.                 | *required* |
| `name`      | `Any`  | The tool, as the app named it.       | *required* |
| `arguments` | `Any`  | The arguments, as the app gave them. | *required* |

Returns:

| Type             | Description                      |
| ---------------- | -------------------------------- |
| `dict[str, Any]` | The result, as MCP describes it. |

Raises:

| Type           | Description                                                 |
| -------------- | ----------------------------------------------------------- |
| `PageError`    | allowed_tools does not name the tool, or the server failed. |
| `AgUiKitError` | The agent cannot be reached.                                |

### can_act_on

```python
can_act_on(item)
```

Tell whether an item is an answer that the user can copy, rate or ask for again.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | An item of the chat. | *required* |

Returns:

| Type   | Description                                                                 |
| ------ | --------------------------------------------------------------------------- |
| `bool` | True for a complete answer while no run goes on. The text of a sub-agent is |
| `bool` | not an answer.                                                              |

### can_branch

```python
can_branch(item)
```

Tell whether a new conversation can go on from an item now.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | An item of the chat. | *required* |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `bool` | True for a message of the user or the agent while no run goes on, in a session |
| `bool` | that keeps its conversations.                                                  |

### can_edit

```python
can_edit(item)
```

Tell whether an item is a message that the user can change now.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | An item of the chat. | *required* |

Returns:

| Type   | Description                                          |
| ------ | ---------------------------------------------------- |
| `bool` | True for a message of the user while no run goes on. |

### choose_agent

```python
choose_agent(name)
```

Talk to another agent, and go on with the conversation that it had.

Each agent has a conversation, a state and a thread of its own, and the chat sends it nothing of the others.

Parameters:

| Name   | Type  | Description                  | Default    |
| ------ | ----- | ---------------------------- | ---------- |
| `name` | `str` | The agent, from agent_names. | *required* |

Raises:

| Type            | Description             |
| --------------- | ----------------------- |
| `ChatBusyError` | A run is going.         |
| `ValueError`    | No agent has this name. |

### close

```python
close()
```

Stop the run that is going, without telling the agent or the listeners.

A closed session asks for no more suggestions.

### delete

```python
delete(conversation_id)
```

Delete a conversation. When it is the open one, a new one starts.

Parameters:

| Name              | Type  | Description       | Default    |
| ----------------- | ----- | ----------------- | ---------- |
| `conversation_id` | `str` | The conversation. | *required* |

Raises:

| Type            | Description                          |
| --------------- | ------------------------------------ |
| `ChatBusyError` | A run of this conversation is going. |
| `StoreError`    | The file cannot be written.          |

### delete_all

```python
delete_all(*, older_than=None)
```

Delete the conversations of the user, all or the older ones.

Those that the agent works on stay. When the open one goes, a new one starts.

Parameters:

| Name         | Type        | Description | Default                                                                                              |
| ------------ | ----------- | ----------- | ---------------------------------------------------------------------------------------------------- |
| `older_than` | \`timedelta | None\`      | Deletes only what had no change for so long, and leaves pinned ones. Without it, pinned ones go too. |

Returns:

| Type  | Description            |
| ----- | ---------------------- |
| `int` | How many were deleted. |

Raises:

| Type         | Description                                  |
| ------------ | -------------------------------------------- |
| `StoreError` | The conversations cannot be read or deleted. |

### edit

```python
edit(message_id, text)
```

Change a message of the user and run again from there.

All that followed it is taken away. The shared state stays as it is, and what a tool did is not undone.

Parameters:

| Name         | Type  | Description                                 | Default    |
| ------------ | ----- | ------------------------------------------- | ---------- |
| `message_id` | `str` | The message.                                | *required* |
| `text`       | `str` | The new text. An empty one changes nothing. | *required* |

Raises:

| Type            | Description                            |
| --------------- | -------------------------------------- |
| `ChatBusyError` | A run is going or an approval is open. |
| `ValueError`    | No message of the user has this id.    |

### enter

```python
enter(text, attachments=())
```

Take what the user typed into the message box: a command or a message.

A message during a run waits for its end, as with `send_later`. A command runs at once, and a text that it returns goes on as the message.

Parameters:

| Name          | Type                   | Description                                                                | Default    |
| ------------- | ---------------------- | -------------------------------------------------------------------------- | ---------- |
| `text`        | `str`                  | What the user typed. A slash with a name that no command has is a message. | *required* |
| `attachments` | `Iterable[Attachment]` | The files that go with it.                                                 | `()`       |

Returns:

| Type   | Description                                                                 |
| ------ | --------------------------------------------------------------------------- |
| `bool` | Whether a message was sent or waits. After a command without a message, the |
| `bool` | channel puts the files back into its message box.                           |

Raises:

| Type           | Description                                                                                                                    |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `NotSentError` | The command failed or cannot run now, or a file is refused. The channel puts the text and the files back, and shows the error. |
| `AgUiKitError` | The message was taken and could not be sent. It is in the chat or in waiting, so the channel puts nothing back.                |

### export

```python
export(conversation_id, form='markdown')
```

Write a conversation as a file to keep, without the passwords typed into a card.

Parameters:

| Name              | Type   | Description                                       | Default      |
| ----------------- | ------ | ------------------------------------------------- | ------------ |
| `conversation_id` | `str`  | The conversation, as list_conversations names it. | *required*   |
| `form`            | `Form` | markdown to read it, or json for a program.       | `'markdown'` |

Returns:

| Type     | Description                        |
| -------- | ---------------------------------- |
| `Export` | The name and the text of the file. |

Raises:

| Type         | Description                                              |
| ------------ | -------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or it cannot be read. |

### file_refusal

```python
file_refusal(name, media_type, size, *, count=1)
```

Say why a file cannot be sent, before it is read.

Parameters:

| Name         | Type  | Description                                   | Default                                                   |
| ------------ | ----- | --------------------------------------------- | --------------------------------------------------------- |
| `name`       | `str` | The name of the file.                         | *required*                                                |
| `media_type` | \`str | None\`                                        | Its type, as the browser says, or None to go by the name. |
| `size`       | `int` | Its size in bytes.                            | *required*                                                |
| `count`      | `int` | How many files the message has with this one. | `1`                                                       |

Returns:

| Type  | Description                                                            |
| ----- | ---------------------------------------------------------------------- |
| `str` | A sentence for the user, or an empty text for a file that can be sent. |

### find_commands

```python
find_commands(text)
```

List the commands to offer for what is in the message box.

Parameters:

| Name   | Type  | Description                     | Default    |
| ------ | ----- | ------------------------------- | ---------- |
| `text` | `str` | What the user has typed so far. | *required* |

Returns:

| Type            | Description                                                                     |
| --------------- | ------------------------------------------------------------------------------- |
| `list[Command]` | The commands whose name begins with the text after a slash, all of them for the |
| `list[Command]` | slash alone. None once a space follows the name, or for any other text.         |

### inspected_tools

```python
inspected_tools()
```

List the tools of the interface, those the agent names, and those it has called.

Returns:

| Type                  | Description               |
| --------------------- | ------------------------- |
| `list[InspectedTool]` | The tools, in this order. |

### interact

```python
interact(interaction)
```

Take what the user did with a widget.

An answer to a question whose run is still being saved waits for the end of the run.

Parameters:

| Name          | Type          | Description                                      | Default    |
| ------------- | ------------- | ------------------------------------------------ | ---------- |
| `interaction` | `Interaction` | The item, the widget and the values of its card. | *required* |

Raises:

| Type            | Description                                                        |
| --------------- | ------------------------------------------------------------------ |
| `ChatBusyError` | A run is going, or an approval is open and this is not its answer. |

### is_page

```python
is_page(item)
```

Tell whether an item holds a page of the agent that the application allows.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type   | Description                                                                       |
| ------ | --------------------------------------------------------------------------------- |
| `bool` | True for an MCP app or HTML, when apps is given and the application draws such    |
| `bool` | an activity with no function of its own. The card of the item then holds the text |
| `bool` | for a channel that shows no pages.                                                |

### list_conversations

```python
list_conversations(*, limit=None, search='')
```

List the conversations of the user: the pinned ones, then the latest change first.

A conversation is in the list from its first message on.

Parameters:

| Name     | Type  | Description                                                             | Default                                       |
| -------- | ----- | ----------------------------------------------------------------------- | --------------------------------------------- |
| `limit`  | \`int | None\`                                                                  | How many to return at most. None returns all. |
| `search` | `str` | Words that the title or a message has to hold. An empty text finds all. | `''`                                          |

Returns:

| Type                 | Description                                                                   |
| -------------------- | ----------------------------------------------------------------------------- |
| `list[Conversation]` | The conversations, with what each of them does now. It is empty for a session |
| `list[Conversation]` | that keeps none.                                                              |

Raises:

| Type         | Description              |
| ------------ | ------------------------ |
| `StoreError` | The file cannot be read. |

### new

```python
new()
```

Start another conversation, with the state that the session started from.

Raises:

| Type            | Description     |
| --------------- | --------------- |
| `ChatBusyError` | A run is going. |

### open

```python
open(conversation_id)
```

Go on with an earlier conversation of the user, and with its agent.

A question that the agent still waits for is open again. One whose time has passed shows that it expired.

Parameters:

| Name              | Type  | Description                                       | Default    |
| ----------------- | ----- | ------------------------------------------------- | ---------- |
| `conversation_id` | `str` | The conversation, as list_conversations names it. | *required* |

Raises:

| Type            | Description                                                                                   |
| --------------- | --------------------------------------------------------------------------------------------- |
| `ChatBusyError` | A run is going.                                                                               |
| `StoreError`    | The user has no such conversation, it cannot be read, or its agent is not one of agent_names. |

### open_page

```python
open_page(item)
```

Get the page of an item, for a frame that keeps it apart from everything else.

Parameters:

| Name   | Type   | Description                        | Default    |
| ------ | ------ | ---------------------------------- | ---------- |
| `item` | `Item` | An item for which is_page is true. | *required* |

Returns:

| Type   | Description                                   |
| ------ | --------------------------------------------- |
| `Page` | The page, with the servers that it may reach. |

Raises:

| Type           | Description                             |
| -------------- | --------------------------------------- |
| `PageError`    | There is no page, or it breaks a limit. |
| `AgUiKitError` | The agent cannot be reached.            |

### page_context

```python
page_context(item)
```

Return what the agent gets from an app with the next run.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | The item of the app. | *required* |

Returns:

| Type  | Description                                    |
| ----- | ---------------------------------------------- |
| `str` | The text, empty for an app that tells nothing. |

### pin

```python
pin(conversation_id, pinned=True)
```

Keep a conversation at the top of the list, or let go of it.

Parameters:

| Name              | Type   | Description                           | Default    |
| ----------------- | ------ | ------------------------------------- | ---------- |
| `conversation_id` | `str`  | The conversation.                     | *required* |
| `pinned`          | `bool` | Whether it is at the top from now on. | `True`     |

Raises:

| Type         | Description                                                 |
| ------------ | ----------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or it cannot be written. |

### rate

```python
rate(message_id, rating, comment='')
```

Keep what the user thinks of an answer, and tell the application.

Parameters:

| Name         | Type                    | Description                    | Default                                                      |
| ------------ | ----------------------- | ------------------------------ | ------------------------------------------------------------ |
| `message_id` | `str`                   | The answer.                    | *required*                                                   |
| `rating`     | \`Literal['up', 'down'] | None\`                         | up for a good one, down for a bad one, None to take it back. |
| `comment`    | `str`                   | What the user writes about it. | `''`                                                         |

Raises:

| Type            | Description                                    |
| --------------- | ---------------------------------------------- |
| `ChatBusyError` | Another window has a run in this conversation. |
| `ValueError`    | No answer has this id.                         |

### regenerate

```python
regenerate(message_id=None)
```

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

### remove_listener

```python
remove_listener(listener)
```

Stop telling a listener.

Parameters:

| Name       | Type              | Description                                        | Default    |
| ---------- | ----------------- | -------------------------------------------------- | ---------- |
| `listener` | `SessionListener` | The listener. One that was never added is ignored. | *required* |

### rename

```python
rename(conversation_id, title)
```

Give a conversation another title.

Parameters:

| Name              | Type  | Description       | Default    |
| ----------------- | ----- | ----------------- | ---------- |
| `conversation_id` | `str` | The conversation. | *required* |
| `title`           | `str` | The new title.    | *required* |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be written. |
| `ValueError` | The title is empty.                                               |

### report

```python
report(error)
```

Give an error to the `on_error` of the application, for example one of its own part.

Parameters:

| Name    | Type        | Description                                                 | Default    |
| ------- | ----------- | ----------------------------------------------------------- | ---------- |
| `error` | `Exception` | The error. One that on_error raises itself goes to the log. | *required* |

### retry

```python
retry()
```

Start the run again that ended with an error.

What the run did before the error stays, so a tool that has its result is not called a second time.

Raises:

| Type            | Description                             |
| --------------- | --------------------------------------- |
| `ChatBusyError` | A run is going or an approval is open.  |
| `ValueError`    | The last run did not end with an error. |

### run_message_action

```python
run_message_action(label, message_id)
```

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

### save_page_state

```python
save_page_state(item, params)
```

Keep the state of an app with the conversation, for the next time it is shown.

It waits for the end of a run, which saves the conversation too.

Parameters:

| Name     | Type             | Description                          | Default    |
| -------- | ---------------- | ------------------------------------ | ---------- |
| `item`   | `Item`           | The item of the app.                 | *required* |
| `params` | `dict[str, Any]` | The parameters of ui/set-view-state. | *required* |

Raises:

| Type        | Description                                        |
| ----------- | -------------------------------------------------- |
| `PageError` | The state is too large, or it cannot be saved now. |

### send

```python
send(text, attachments=())
```

Send a message of the user and follow the run until it ends or asks something.

Parameters:

| Name          | Type                   | Description                                                 | Default    |
| ------------- | ---------------------- | ----------------------------------------------------------- | ---------- |
| `text`        | `str`                  | The message. An empty one is not sent, unless it has files. | *required* |
| `attachments` | `Iterable[Attachment]` | The files that go with it.                                  | `()`       |

Raises:

| Type              | Description                            |
| ----------------- | -------------------------------------- |
| `AttachmentError` | A file breaks a limit of attachments.  |
| `ChatBusyError`   | A run is going or an approval is open. |

### send_later

```python
send_later(text, attachments=())
```

Send a message once the run that is going has ended, or at once without a run.

It stays in `waiting` until it is in the chat. When the run fails or is stopped, or another window has a run in this conversation, it is not sent and still waits.

Parameters:

| Name          | Type                   | Description                                                 | Default    |
| ------------- | ---------------------- | ----------------------------------------------------------- | ---------- |
| `text`        | `str`                  | The message. An empty one is not kept, unless it has files. | *required* |
| `attachments` | `Iterable[Attachment]` | The files that go with it.                                  | `()`       |

Raises:

| Type              | Description                                    |
| ----------------- | ---------------------------------------------- |
| `AttachmentError` | A file breaks a limit of attachments.          |
| `ChatBusyError`   | Another window has a run in this conversation. |

### set_page_context

```python
set_page_context(item, params)
```

Take what an app tells the agent, which goes with each run from now on.

Parameters:

| Name     | Type             | Description                                | Default    |
| -------- | ---------------- | ------------------------------------------ | ---------- |
| `item`   | `Item`           | The item of the app.                       | *required* |
| `params` | `dict[str, Any]` | The parameters of ui/update-model-context. | *required* |

Returns:

| Type  | Description                                                    |
| ----- | -------------------------------------------------------------- |
| `str` | The text for the user to see, empty when the app took it back. |

Raises:

| Type        | Description                                                                      |
| ----------- | -------------------------------------------------------------------------------- |
| `PageError` | context_servers does not name the server of the app, or the text breaks a limit. |

### set_settings

```python
set_settings(values)
```

Change the settings, which the agent gets with the next run.

A new conversation starts with the settings of the one before it.

Parameters:

| Name     | Type                | Description                                            | Default    |
| -------- | ------------------- | ------------------------------------------------------ | ---------- |
| `values` | `Mapping[str, Any]` | The new values, by the id of the box. The others stay. | *required* |

Raises:

| Type            | Description                                                                              |
| --------------- | ---------------------------------------------------------------------------------------- |
| `ChatBusyError` | Another window has a run in this conversation.                                           |
| `ValueError`    | settings has no such box, or the box does not take the value. Then none of them changes. |

### set_state

```python
set_state(state)
```

Replace the shared state, which the agent receives with the next run.

Parameters:

| Name    | Type  | Description                    | Default    |
| ------- | ----- | ------------------------------ | ---------- |
| `state` | `Any` | The new state, any JSON value. | *required* |

Raises:

| Type            | Description                                    |
| --------------- | ---------------------------------------------- |
| `ChatBusyError` | Another window has a run in this conversation. |

### settings_card

```python
settings_card()
```

Return the settings as a channel draws them.

Returns:

| Type                | Description                                                                 |
| ------------------- | --------------------------------------------------------------------------- |
| `tuple[Card, Kept]` | The card with a button that saves it, and the present values for its boxes. |

### settings_summary

```python
settings_summary()
```

Say in a few words what is chosen, such as "Fast · Short answers".

Returns:

| Type  | Description                              |
| ----- | ---------------------------------------- |
| `str` | The words, empty when nothing is chosen. |

### start

```python
start()
```

Ask the agent for its capabilities and work out the first suggestions.

`send` does this when it was not done before.

### stop

```python
stop()
```

Stop the run that is going, or cancel the approvals that are open.

AG-UI wants an answer to every interrupt, so cancelled approvals go to the agent, which may then say something about them.

### stop_page_context

```python
stop_page_context(item)
```

Tell the agent nothing more from an app, also when the app is loaded again.

It holds for this conversation, and for one that goes on from it. Every window hears of it, and the file gets it, a moment later.

Parameters:

| Name   | Type   | Description          | Default    |
| ------ | ------ | -------------------- | ---------- |
| `item` | `Item` | The item of the app. | *required* |

### take_back

```python
take_back(message_id)
```

Take a message out of `waiting`, to change it or not to send it.

Parameters:

| Name         | Type  | Description                | Default    |
| ------------ | ----- | -------------------------- | ---------- |
| `message_id` | `str` | The message, from waiting. | *required* |

Returns:

| Type             | Description                                                  |
| ---------------- | ------------------------------------------------------------ |
| `WaitingMessage` | The message, for a message box in which the user changes it. |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `ValueError` | No message with this id waits, because it was sent or taken back. |

### take_waiting

```python
take_waiting()
```

Empty `waiting` and return its messages as one, for the message box of a channel.

A channel calls it when the session is idle and messages still wait, which is after a run that failed or was stopped. It also calls it when `thread_id` has changed, because the messages were meant for the conversation before, and otherwise go to the agent of the new one.

Returns:

| Type             | Description                                                       |
| ---------------- | ----------------------------------------------------------------- |
| `WaitingMessage` | The texts, with an empty line between two of them, and all files. |

### tool_groups

```python
tool_groups()
```

List the tool calls that a channel shows as one line.

A group is two or more calls in a row by the same agent or sub-agent. A call with a card or a component of the application, and one that waits for the user or was denied, stands on its own.

Returns:

| Type              | Description                     |
| ----------------- | ------------------------------- |
| `list[ToolGroup]` | The groups, from top to bottom. |

## ag_ui_kit.Agent

Bases: `Protocol`

What a chat needs of an agent. `HttpAgent` and `ScriptedAgent` have it.

### get_capabilities

```python
get_capabilities()
```

Return what the agent says it supports.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |

### run

```python
run(run_input)
```

Start a run and yield its events.

Parameters:

| Name        | Type            | Description                                                     | Default    |
| ----------- | --------------- | --------------------------------------------------------------- | ---------- |
| `run_input` | `RunAgentInput` | The thread, its messages, the tools, the state and the context. | *required* |

Returns:

| Type                       | Description                                   |
| -------------------------- | --------------------------------------------- |
| `AsyncIterator[BaseEvent]` | The events, checked and with chunks expanded. |

## ag_ui_kit.HttpAgent

```python
HttpAgent(
    url,
    *,
    headers=None,
    capabilities=None,
    capabilities_url=None,
    transport=None,
    warn=None,
)
```

An AG-UI agent behind an HTTP address.

Example

```python
agent = HttpAgent("http://127.0.0.1:8000/")
async for event in agent.run(run_input):
    print(event.type)
```

Describe the agent. Nothing is sent before the first run.

Parameters:

| Name               | Type                 | Description                            | Default                                                                                                                                                                                                                                                                                                                                                                                             |
| ------------------ | -------------------- | -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `url`              | `str`                | Address of the agent's AG-UI endpoint. | *required*                                                                                                                                                                                                                                                                                                                                                                                          |
| `headers`          | \`Headers            | None\`                                 | Headers for every request, such as an authorization, or a function that returns them, sync or async. It is called before each request, so it can give a new token when the old one runs out. No error and no warning shows a secret among them, also when the agent repeats it. That is the value of a name such as Authorization, Cookie or X-Api-Key, and one that looks as if a program made it. |
| `capabilities`     | \`AgentCapabilities  | None\`                                 | What the agent supports, when the application knows it.                                                                                                                                                                                                                                                                                                                                             |
| `capabilities_url` | \`str                | None\`                                 | Address that answers with the capabilities as JSON. AG-UI defines their shape and no address, so the agent has to name one.                                                                                                                                                                                                                                                                         |
| `transport`        | \`AsyncBaseTransport | None\`                                 | Transport of httpx, such as httpx.ASGITransport(app) in a test.                                                                                                                                                                                                                                                                                                                                     |
| `warn`             | \`Warn               | None\`                                 | Called with a sentence for each part of a stream that is left out. Without it, the sentence goes to the logger ag_ui_kit.client.                                                                                                                                                                                                                                                                    |

Raises:

| Type         | Description                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------- |
| `AgentError` | The address does not start with http:// or https://, or it cannot be right, for example its port. |

### headers

```python
headers = {} if callable(headers) else dict(headers or {})
```

The headers of every request, empty when a function gives them.

### fetch

```python
fetch(run_input)
```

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

### get_capabilities

```python
get_capabilities()
```

Return what the agent says it supports.

Returns:

| Type                | Description |
| ------------------- | ----------- |
| \`AgentCapabilities | None\`      |
| \`AgentCapabilities | None\`      |
| \`AgentCapabilities | None\`      |

### run

```python
run(run_input)
```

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

## ag_ui_kit.ConversationStore

```python
ConversationStore(path, *, keep_days=None)
```

Bases: `Store`

The conversations of a chat in a SQLite file.

Every method takes the user, and none returns or changes what belongs to another one.

Example

```python
store = ConversationStore("chats.db")
web.run("http://127.0.0.1:8000/", conversations=store)
```

Open the file, or create it so that only its owner can read it.

On Windows, a new file has the access rights of its folder.

Parameters:

| Name        | Type    | Description | Default                                                                                                                         |
| ----------- | ------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `path`      | \`str   | Path\`      | The file. Its folder has to exist. A file of an older version is brought up to date, and that version cannot open it any more.  |
| `keep_days` | \`float | None\`      | After how many days without a change a conversation is deleted, for every user and also when it is pinned. Without it, none is. |

Raises:

| Type         | Description                                                                               |
| ------------ | ----------------------------------------------------------------------------------------- |
| `StoreError` | The file cannot be opened, is not a file of ag-ui-kit, or was written by a newer version. |
| `ValueError` | keep_days is not above 0.                                                                 |

### agent_of

```python
agent_of(user, conversation_id)
```

Return the name of the agent that a conversation belongs to.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

Returns:

| Type  | Description                                     |
| ----- | ----------------------------------------------- |
| `str` | The name, empty for a chat with a single agent. |

Raises:

| Type         | Description                                                    |
| ------------ | -------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be read. |

### delete

```python
delete(user, conversation_id)
```

Delete a conversation. One that is gone already is no error.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

Raises:

| Type         | Description                 |
| ------------ | --------------------------- |
| `StoreError` | The file cannot be written. |

### find

```python
find(user, conversation_id)
```

Return the entry of one conversation.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

Returns:

| Type           | Description                              |
| -------------- | ---------------------------------------- |
| `Conversation` | The entry, as list_conversations has it. |

Raises:

| Type         | Description                                                    |
| ------------ | -------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be read. |

### hold

```python
hold(user, conversation_id, holder)
```

Keep a conversation for one session, until `release`.

This works between the sessions of one program, such as two tabs of a browser.

Parameters:

| Name              | Type     | Description             | Default    |
| ----------------- | -------- | ----------------------- | ---------- |
| `user`            | `str`    | The user it belongs to. | *required* |
| `conversation_id` | `str`    | The conversation.       | *required* |
| `holder`          | `object` | The session.            | *required* |

Returns:

| Type   | Description                          |
| ------ | ------------------------------------ |
| `bool` | False when another session holds it. |

### is_held

```python
is_held(user, conversation_id)
```

Tell whether a session works on a conversation now.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

Returns:

| Type   | Description                    |
| ------ | ------------------------------ |
| `bool` | True between hold and release. |

### list_conversations

```python
list_conversations(user='', *, limit=None, search='')
```

List the conversations of a user: the pinned ones, then the latest change first.

Parameters:

| Name     | Type  | Description                                                                                                                          | Default                                       |
| -------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------- |
| `user`   | `str` | The user.                                                                                                                            | `''`                                          |
| `limit`  | \`int | None\`                                                                                                                               | How many to return at most. None returns all. |
| `search` | `str` | Words that the title or the text has to hold, each in either of them and without regard to capital letters. An empty text finds all. | `''`                                          |

Returns:

| Type                 | Description                                |
| -------------------- | ------------------------------------------ |
| `list[Conversation]` | The conversations, without their messages. |

Raises:

| Type         | Description              |
| ------------ | ------------------------ |
| `StoreError` | The file cannot be read. |

### load

```python
load(user, conversation_id, *, after=0)
```

Read what a conversation holds.

Parameters:

| Name              | Type  | Description                  | Default    |
| ----------------- | ----- | ---------------------------- | ---------- |
| `user`            | `str` | The user it belongs to.      | *required* |
| `conversation_id` | `str` | The conversation.            | *required* |
| `after`           | `int` | The revision the caller has. | `0`        |

Returns:

| Type              | Description |
| ----------------- | ----------- |
| \`tuple[int, str] | None\`      |

Raises:

| Type         | Description                                                    |
| ------------ | -------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be read. |

### pin

```python
pin(user, conversation_id, pinned=True)
```

Keep a conversation at the top of the list, or let go of it.

Parameters:

| Name              | Type   | Description                           | Default    |
| ----------------- | ------ | ------------------------------------- | ---------- |
| `user`            | `str`  | The user it belongs to.               | *required* |
| `conversation_id` | `str`  | The conversation.                     | *required* |
| `pinned`          | `bool` | Whether it is at the top from now on. | `True`     |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be written. |

### release

```python
release(holder)
```

Let go of what a session holds.

Parameters:

| Name     | Type     | Description  | Default    |
| -------- | -------- | ------------ | ---------- |
| `holder` | `object` | The session. | *required* |

### rename

```python
rename(user, conversation_id, title)
```

Give a conversation another title.

Parameters:

| Name              | Type  | Description                       | Default    |
| ----------------- | ----- | --------------------------------- | ---------- |
| `user`            | `str` | The user it belongs to.           | *required* |
| `conversation_id` | `str` | The conversation.                 | *required* |
| `title`           | `str` | The new title. A long one is cut. | *required* |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `StoreError` | The user has no such conversation, or the file cannot be written. |
| `ValueError` | The title is empty.                                               |

### save

```python
save(
    user,
    conversation_id,
    content,
    *,
    revision,
    title="",
    agent="",
    text="",
    status="idle",
)
```

Write what a conversation holds, unless somebody else changed it.

Parameters:

| Name              | Type                         | Description                                                              | Default    |
| ----------------- | ---------------------------- | ------------------------------------------------------------------------ | ---------- |
| `user`            | `str`                        | The user it belongs to.                                                  | *required* |
| `conversation_id` | `str`                        | The conversation.                                                        | *required* |
| `content`         | `str`                        | What to keep.                                                            | *required* |
| `revision`        | `int`                        | The revision the content was made from, 0 for a new conversation.        | *required* |
| `title`           | `str`                        | The title of a new conversation. A later save leaves the title as it is. | `''`       |
| `agent`           | `str`                        | The name of the agent.                                                   | `''`       |
| `text`            | `str`                        | The words of the messages, for the search.                               | `''`       |
| `status`          | `Literal['idle', 'waiting']` | Whether the agent waits for an answer.                                   | `'idle'`   |

Returns:

| Type   | Description                                                                   |
| ------ | ----------------------------------------------------------------------------- |
| `bool` | Whether it was written. The file then holds the next revision. False when the |
| `bool` | file holds another revision, or the conversation was deleted.                 |

Raises:

| Type         | Description                 |
| ------------ | --------------------------- |
| `StoreError` | The file cannot be written. |

### users

```python
users()
```

List the users who have a conversation in the file, for a tool that reads it.

Returns:

| Type        | Description                                         |
| ----------- | --------------------------------------------------- |
| `list[str]` | Their names. A chat without users has an empty one. |

Raises:

| Type         | Description              |
| ------------ | ------------------------ |
| `StoreError` | The file cannot be read. |

## ag_ui_kit.Conversation

```python
Conversation(
    *,
    id,
    title,
    agent="",
    created_at,
    updated_at,
    status="idle",
    pinned=False,
)
```

One entry in the list of a user's conversations.

### agent

```python
agent = ''
```

The name of the agent, empty in a chat with one agent.

### id

```python
id
```

The AG-UI thread of the conversation.

### pinned

```python
pinned = False
```

Whether the user keeps it at the top of the list.

### status

```python
status = 'idle'
```

`running` while the agent works on it, and `waiting` when it asked something. A store keeps only `idle` and `waiting`.

### title

```python
title
```

The start of the first message, or what the user renamed it to. It is plain text.

## ag_ui_kit.Store

Bases: `Protocol`

What a chat needs from the place that keeps its conversations.

`ConversationStore` keeps them in a SQLite file. A class of the application with these methods can keep them elsewhere, such as in the database that it has already. The chat calls each method in a thread, and two of them can run at the same time. A method that fails raises a `StoreError`, whose text the user sees.

Every method takes the user, and none may return or change what belongs to another one.

### delete

```python
delete(user, conversation_id)
```

Delete a conversation. One that is gone already is no error.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

### find

```python
find(user, conversation_id)
```

Return the entry of one conversation.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |

Returns:

| Type           | Description                              |
| -------------- | ---------------------------------------- |
| `Conversation` | The entry, as list_conversations has it. |

Raises:

| Type         | Description                        |
| ------------ | ---------------------------------- |
| `StoreError` | The user has no such conversation. |

### list_conversations

```python
list_conversations(user='', *, limit=None, search='')
```

List the conversations of a user: the pinned ones, then the latest change first.

Parameters:

| Name     | Type  | Description                                                                                                                          | Default                                       |
| -------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------- |
| `user`   | `str` | The user.                                                                                                                            | `''`                                          |
| `limit`  | \`int | None\`                                                                                                                               | How many to return at most. None returns all. |
| `search` | `str` | Words that the title or the text has to hold, each in either of them and without regard to capital letters. An empty text finds all. | `''`                                          |

Returns:

| Type                 | Description                                |
| -------------------- | ------------------------------------------ |
| `list[Conversation]` | The conversations, without their messages. |

### load

```python
load(user, conversation_id, *, after=0)
```

Read what a conversation holds.

Parameters:

| Name              | Type  | Description                  | Default    |
| ----------------- | ----- | ---------------------------- | ---------- |
| `user`            | `str` | The user it belongs to.      | *required* |
| `conversation_id` | `str` | The conversation.            | *required* |
| `after`           | `int` | The revision the caller has. | `0`        |

Returns:

| Type              | Description |
| ----------------- | ----------- |
| \`tuple[int, str] | None\`      |

Raises:

| Type         | Description                        |
| ------------ | ---------------------------------- |
| `StoreError` | The user has no such conversation. |

### pin

```python
pin(user, conversation_id, pinned=True)
```

Keep a conversation at the top of the list, or let go of it.

Parameters:

| Name              | Type   | Description                           | Default    |
| ----------------- | ------ | ------------------------------------- | ---------- |
| `user`            | `str`  | The user it belongs to.               | *required* |
| `conversation_id` | `str`  | The conversation.                     | *required* |
| `pinned`          | `bool` | Whether it is at the top from now on. | `True`     |

Raises:

| Type         | Description                        |
| ------------ | ---------------------------------- |
| `StoreError` | The user has no such conversation. |

### rename

```python
rename(user, conversation_id, title)
```

Give a conversation another title.

Parameters:

| Name              | Type  | Description             | Default    |
| ----------------- | ----- | ----------------------- | ---------- |
| `user`            | `str` | The user it belongs to. | *required* |
| `conversation_id` | `str` | The conversation.       | *required* |
| `title`           | `str` | The new title.          | *required* |

Raises:

| Type         | Description                        |
| ------------ | ---------------------------------- |
| `StoreError` | The user has no such conversation. |
| `ValueError` | The title is empty.                |

### save

```python
save(
    user,
    conversation_id,
    content,
    *,
    revision,
    title="",
    agent="",
    text="",
    status="idle",
)
```

Write what a conversation holds, unless somebody else changed it.

Parameters:

| Name              | Type                         | Description                                                              | Default    |
| ----------------- | ---------------------------- | ------------------------------------------------------------------------ | ---------- |
| `user`            | `str`                        | The user it belongs to.                                                  | *required* |
| `conversation_id` | `str`                        | The conversation.                                                        | *required* |
| `content`         | `str`                        | What to keep. It is JSON, and only the chat reads it.                    | *required* |
| `revision`        | `int`                        | The revision the content was made from, 0 for a new conversation.        | *required* |
| `title`           | `str`                        | The title of a new conversation. A later save leaves the title as it is. | `''`       |
| `agent`           | `str`                        | The name of the agent.                                                   | `''`       |
| `text`            | `str`                        | The words of the messages, for the search.                               | `''`       |
| `status`          | `Literal['idle', 'waiting']` | Whether the agent waits for an answer.                                   | `'idle'`   |

Returns:

| Type   | Description                                                                     |
| ------ | ------------------------------------------------------------------------------- |
| `bool` | Whether it was written. The store then holds the next revision, and 1 for a new |
| `bool` | conversation. False when it holds another revision, or the conversation was     |
| `bool` | deleted. The check and the write have to be one step.                           |

## ag_ui_kit.Attachments

```python
Attachments(
    *,
    types=ATTACHMENT_TYPES,
    max_size=MAX_ATTACHMENT_SIZE,
    max_count=MAX_ATTACHMENTS,
)
```

Lets the user send files, and says which ones.

Example

```python
photos = Attachments(types=["image/*"], max_count=3)
web.run("http://127.0.0.1:8000/", attachments=photos)
```

### max_count

```python
max_count = MAX_ATTACHMENTS
```

The files that one message may have.

### max_size

```python
max_size = MAX_ATTACHMENT_SIZE
```

The largest file, in bytes. Every later run of the conversation sends it again.

### types

```python
types = ATTACHMENT_TYPES
```

The types of the files, such as `image/png`, or `image/*` for every image.

### are_taken

```python
are_taken(inputs)
```

Tell whether the agent takes any of these files.

Parameters:

| Name     | Type                          | Description | Default                                |
| -------- | ----------------------------- | ----------- | -------------------------------------- |
| `inputs` | \`MultimodalInputCapabilities | None\`      | What the agent takes, when it says so. |

Returns:

| Type   | Description                                                |
| ------ | ---------------------------------------------------------- |
| `bool` | False only for an agent that says no to each of the types. |

### refusal

```python
refusal(
    name,
    media_type,
    size,
    *,
    count=1,
    inputs=None,
    labels=None,
)
```

Say why a file cannot be sent.

Parameters:

| Name         | Type                          | Description                                   | Default                                |
| ------------ | ----------------------------- | --------------------------------------------- | -------------------------------------- |
| `name`       | `str`                         | The name of the file.                         | *required*                             |
| `media_type` | `str`                         | Its type, as type_of returns it.              | *required*                             |
| `size`       | `int`                         | Its size in bytes.                            | *required*                             |
| `count`      | `int`                         | How many files the message has with this one. | `1`                                    |
| `inputs`     | \`MultimodalInputCapabilities | None\`                                        | What the agent takes, when it says so. |
| `labels`     | \`Labels                      | None\`                                        | The texts of the interface.            |

Returns:

| Type  | Description                                                            |
| ----- | ---------------------------------------------------------------------- |
| `str` | A sentence for the user, or an empty text for a file that can be sent. |

## ag_ui_kit.Attachment

```python
Attachment(*, name, media_type, data)
```

A file that the user sends with a message.

### data

```python
data = field(repr=False)
```

The content. It is empty when the agent sent the message back without it.

### is_picture

```python
is_picture
```

Whether every browser can show it as an image.

### media_type

```python
media_type
```

The type, such as `image/png`.

### name

```python
name
```

The name without a folder, or "file" when it has none.

### size

```python
size
```

The size in bytes.

## ag_ui_kit.A2UI

```python
A2UI(
    *,
    tool=False,
    picture_hosts=(),
    catalog=None,
    agent_values=False,
)
```

Lets the agent draw interfaces in the chat, such as a form or a table.

Example

```python
web.run("http://127.0.0.1:8000/", a2ui=A2UI())
```

### agent_values

```python
agent_values = False
```

Whether a value and a check of a card may also call a function of the agent, as a button can. Each such call starts a run without a message of the user.

### catalog

```python
catalog = None
```

The widgets of ag-ui-kit that the tool offers, in place of the general components of A2UI. Without it, the tool describes those, and an agent that names the catalog of ag-ui-kit in its own interface may use every widget.

### picture_hosts

```python
picture_hosts = ()
```

The servers whose pictures are loaded, such as `images.example.com`. A picture from another server is a link, because its address can carry data out of the chat.

### tool

```python
tool = False
```

Whether to offer the agent the tool `render_a2ui`, with which an agent that knows nothing of A2UI can draw. Its description is part of every request.

## ag_ui_kit.Carousel

Bases: `Group`

Small cards in a row that moves sideways, such as products to choose from.

### groups

```python
groups()
```

List the widgets of each small card.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.Catalog

```python
Catalog(*, widgets=WIDGETS, id=CATALOG_ID, functions=())
```

The widgets that an agent may draw with, as a catalog of A2UI.

Offer only what the agent needs, because an agent chooses worse from a long list.

Example

```python
catalog = Catalog(widgets=[Header, Table, BarChart])
web.run("http://127.0.0.1:8000/", a2ui=A2UI(tool=True, catalog=catalog))
```

### functions

```python
functions = ()
```

Python functions that a value, a check or a button of a card can call. `catalog_function` sets more for a function, for example that the agent may call it.

### id

```python
id = CATALOG_ID
```

The `catalogId`, with which an agent names the catalog. A catalog with custom widgets or functions needs a separate id.

### widgets

```python
widgets = WIDGETS
```

The classes of the widgets, also subclasses of `CustomWidget`. Without it, all of ag-ui-kit.

### as_json

```python
as_json()
```

Write the catalog in the format of A2UI 1.0, for an agent or its toolkit.

Returns:

| Type             | Description                                                                     |
| ---------------- | ------------------------------------------------------------------------------- |
| `dict[str, Any]` | The catalog. Every component has its fields with their types, what may stand in |
| `dict[str, Any]` | it, and a mark on a field that a later version takes away.                      |

### as_text

```python
as_text()
```

Write the catalog in a short form, for the instructions of an agent.

Returns:

| Type  | Description                                                                     |
| ----- | ------------------------------------------------------------------------------- |
| `str` | How an interface is written, and one line for each component with its fields. A |
| `str` | question mark is behind a field that can be left out.                           |

### children

```python
children(name)
```

List what may stand in a component.

Parameters:

| Name   | Type  | Description                | Default    |
| ------ | ----- | -------------------------- | ---------- |
| `name` | `str` | The type of the component. | *required* |

Returns:

| Type        | Description                                         |
| ----------- | --------------------------------------------------- |
| `list[str]` | The names, none for a component that holds nothing. |

### fields

```python
fields(name)
```

List what a component takes beside its id and its type.

Parameters:

| Name   | Type  | Description                | Default    |
| ------ | ----- | -------------------------- | ---------- |
| `name` | `str` | The type of the component. | *required* |

Returns:

| Type        | Description              |
| ----------- | ------------------------ |
| `list[str]` | The names of the fields. |

### find

```python
find(name)
```

Return the class that a component names.

Parameters:

| Name   | Type  | Description                | Default    |
| ------ | ----- | -------------------------- | ---------- |
| `name` | `str` | The type of the component. | *required* |

Returns:

| Type          | Description |
| ------------- | ----------- |
| \`type[Model] | None\`      |

### function

```python
function(name)
```

Return a function of the application.

Parameters:

| Name   | Type  | Description | Default    |
| ------ | ----- | ----------- | ---------- |
| `name` | `str` | Its name.   | *required* |

Returns:

| Type              | Description |
| ----------------- | ----------- |
| \`CatalogFunction | None\`      |

### names

```python
names()
```

List the components.

Returns:

| Type        | Description                          |
| ----------- | ------------------------------------ |
| `list[str]` | The names, the one at the top first. |

### problems

```python
problems(components, data)
```

Find what is wrong between the components of a whole interface.

The drawing itself checks the fields of each component.

Parameters:

| Name         | Type                       | Description           | Default    |
| ------------ | -------------------------- | --------------------- | ---------- |
| `components` | `Sequence[dict[str, Any]]` | The components.       | *required* |
| `data`       | `Any`                      | The data behind them. | *required* |

Returns:

| Type        | Description                    |
| ----------- | ------------------------------ |
| `list[str]` | One sentence for each mistake. |

## ag_ui_kit.catalog_function

```python
catalog_function(
    function: Callable[..., Any],
    /,
    *,
    name: str | None = None,
    description: str | None = None,
    called_by: Caller = "card",
    needs_click: bool = False,
) -> CatalogFunction
```

```python
catalog_function(
    *,
    name: str | None = None,
    description: str | None = None,
    called_by: Caller = "card",
    needs_click: bool = False,
) -> Callable[[Callable[..., Any]], CatalogFunction]
```

```python
catalog_function(
    function=None,
    /,
    *,
    name=None,
    description=None,
    called_by="card",
    needs_click=False,
)
```

Make a function one that a card of the agent can call.

A value shows what it returns. A check passes when it returns True, or `{"valid": False, "message": "..."}` says why not. A button runs it, and a text that it returns stands below the button.

Example

```python
@catalog_function(needs_click=True)
def reorder(sku: str, count: int = 1) -> str:
    "Order more of an article."
    return f"Ordered {count} of {sku}"

catalog = Catalog(functions=[reorder], id="https://example.com/shop/v1")
```

Parameters:

| Name          | Type                 | Description                                                                                                                          | Default                                                    |
| ------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------- |
| `function`    | \`Callable[..., Any] | None\`                                                                                                                               | The function, when the decorator is used without brackets. |
| `name`        | \`str                | None\`                                                                                                                               | Name the agent sees. Without it, the function's own name.  |
| `description` | \`str                | None\`                                                                                                                               | What it does. Without it, the function's docstring.        |
| `called_by`   | `Caller`             | Who may call it. card is a card that the agent drew, agent the agent itself, which gets the result in its next run, and both either. | `'card'`                                                   |
| `needs_click` | `bool`               | Whether it runs only when the user presses a button, for a function that changes something.                                          | `False`                                                    |

Returns:

| Type              | Description                                           |
| ----------------- | ----------------------------------------------------- |
| \`CatalogFunction | Callable\[\[Callable[..., Any]\], CatalogFunction\]\` |

## ag_ui_kit.CatalogFunction

```python
CatalogFunction(
    function,
    *,
    name=None,
    description=None,
    called_by="card",
    needs_click=False,
)
```

A Python function that an agent names in a card.

Create it with the decorator `catalog_function`, and list it in the `functions` of a `Catalog`. It can still be called as the function.

Read the name, the description and the parameters from a function.

Parameters:

| Name          | Type                 | Description                                          | Default                                                   |
| ------------- | -------------------- | ---------------------------------------------------- | --------------------------------------------------------- |
| `function`    | `Callable[..., Any]` | The function, with a type hint for each parameter.   | *required*                                                |
| `name`        | \`str                | None\`                                               | Name the agent sees. Without it, the function's own name. |
| `description` | \`str                | None\`                                               | What it does. Without it, the function's docstring.       |
| `called_by`   | `Caller`             | Who may call it: card, agent or both.                | `'card'`                                                  |
| `needs_click` | `bool`               | Whether it runs only when the user presses a button. | `False`                                                   |

Raises:

| Type         | Description                                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------------ |
| `ValueError` | The name is no identifier, called_by is unknown, or an agent could call a function that needs a click. |

### is_async

```python
is_async = inspect.iscoroutinefunction(function)
```

Whether only a button and the agent can call it. The value of a card cannot wait.

### returns

```python
returns = _type_of_result(function)
```

The type of the result, as A2UI names it.

### as_json

```python
as_json(properties)
```

Write the function in the format of a catalog of A2UI 1.0.

Parameters:

| Name         | Type             | Description                                                | Default    |
| ------------ | ---------------- | ---------------------------------------------------------- | ---------- |
| `properties` | `dict[str, Any]` | The schemas of its parameters, as the catalog writes them. | *required* |

Returns:

| Type             | Description                 |
| ---------------- | --------------------------- |
| `dict[str, Any]` | The schema of a call of it. |

### run

```python
run(arguments)
```

Run the function with the arguments of an agent.

Parameters:

| Name        | Type             | Description                        | Default    |
| ----------- | ---------------- | ---------------------------------- | ---------- |
| `arguments` | `dict[str, Any]` | The arguments, worked out already. | *required* |

Returns:

| Type  | Description                                                             |
| ----- | ----------------------------------------------------------------------- |
| `Any` | What the function returns, as values of JSON. An async function returns |
| `Any` | something to await.                                                     |

Raises:

| Type             | Description                                          |
| ---------------- | ---------------------------------------------------- |
| `ArgumentsError` | An argument is missing, unknown or has a wrong type. |

## ag_ui_kit.Apps

```python
Apps(
    *,
    tool=False,
    allowed_servers=(),
    allowed_tools=(),
    full_screen=True,
    context_servers=(),
    request=None,
)
```

Shows pages of the agent: MCP Apps, and HTML that it writes itself.

On the web, each page has a frame of its own, without access to the chat, its cookies or its storage. It reaches no server that is not named here. The terminal shows the text.

Example

```python
web.run("http://127.0.0.1:8000/", apps=Apps())
```

### allowed_servers

```python
allowed_servers = ()
```

The servers that a page may load from and send to, such as `https://api.example.com` or `https://*.example.com`. An MCP app reaches those of them that it names itself.

### allowed_tools

```python
allowed_tools = ()
```

The tools of its MCP server that an app may call by itself, without asking the user.

### context_servers

```python
context_servers = ()
```

The MCP servers whose apps may add a text for the agent to each run, such as what the user selected. A server is named as in `serverId` of the activity, or as in the address `ui://name/page`, which the server chooses itself. So let the agent send `serverId` when it uses a server that you do not trust. The user sees the text and can stop it.

### full_screen

```python
full_screen = True
```

Whether a page may fill the window after the user has clicked or typed in it.

### request

```python
request = None
```

Asks the MCP server, and returns the result as MCP describes it. It may be async, and only then can it use the page with NiceGUI, because another function runs in a thread. Without it, the agent is asked, as AG-UI's middleware for MCP Apps expects it.

### tool

```python
tool = False
```

Whether the agent gets a tool with which it can show HTML that it writes.

## ag_ui_kit.AppRequest

```python
AppRequest(*, method, params, server_id='', server_hash='')
```

What a chat asks the MCP server of an app for.

### method

```python
method
```

`resources/read` for the page, or `tools/call`.

### params

```python
params
```

The parameters of the method, as MCP describes them.

### server_hash

```python
server_hash = ''
```

What the agent recognises the server by, empty when it gave nothing.

### server_id

```python
server_id = ''
```

The name of the server, empty when the agent gave none.

## ag_ui_kit.Page

```python
Page(
    *,
    title,
    html,
    is_app=False,
    connects_to=(),
    loads_from=(),
    arguments=dict(),
    result=dict(),
    has_result=True,
    display_modes=None,
    prefers_full_screen=False,
    has_context=False,
)
```

A page of the agent, ready for a frame that keeps it apart.

### arguments

```python
arguments = field(default_factory=dict)
```

The arguments of the tool call that the app belongs to.

### connects_to

```python
connects_to = ()
```

The servers that its scripts may ask.

### display_modes

```python
display_modes = None
```

How the app can be shown, None when its server does not say.

### has_context

```python
has_context = False
```

Whether the app may tell the agent something with each run.

### has_result

```python
has_result = True
```

Whether the call has ended. An app may be shown before.

### html

```python
html = field(repr=False)
```

The page. It is code of somebody else, so it never becomes a part of the chat.

### is_app

```python
is_app = False
```

Whether it speaks the protocol of MCP Apps.

### loads_from

```python
loads_from = ()
```

The servers that it may load pictures, scripts, styles and fonts from.

### prefers_full_screen

```python
prefers_full_screen = False
```

Whether the app is mainly useful in the whole window.

### result

```python
result = field(default_factory=dict)
```

The result of that call, as MCP describes it.

## ag_ui_kit.Command

```python
Command(name, description, run)
```

Something of the application that the user starts with `/name`.

Example

```python
def late(argument, session):
    return f"Which orders of {argument or 'all shops'} are late?"

web.run("http://127.0.0.1:8000/", commands=[Command("late", "Late orders", late)])
```

### description

```python
description
```

What the list of commands says about it.

### name

```python
name
```

What the user types after the slash.

### run

```python
run
```

Gets the text after the name and the `ChatSession`, and may be async. A text that it returns is sent as the user's message.

## ag_ui_kit.Usage

```python
Usage(*, entries=(), is_complete=True)
```

The tokens of a run, of an answer or of a conversation.

A count is None when the agent did not report it. That is not 0.

### entries

```python
entries = ()
```

The counts, one entry for each provider and model.

### input_tokens

```python
input_tokens
```

What the model read, with the part from a cache.

### is_complete

```python
is_complete = True
```

Whether the agent reported every run. Otherwise the counts are the least it can be.

### output_tokens

```python
output_tokens
```

What the model wrote, with the part that it thought.

### total_tokens

```python
total_tokens
```

The input and the output together.

### plus

```python
plus(other)
```

Add the tokens of something else.

Parameters:

| Name    | Type    | Description        | Default    |
| ------- | ------- | ------------------ | ---------- |
| `other` | `Usage` | The tokens to add. | *required* |

Returns:

| Type    | Description    |
| ------- | -------------- |
| `Usage` | Both together. |

## ag_ui_kit.Labels

```python
Labels(
    *,
    language="en",
    welcome="How can I help?",
    hint="",
    placeholder="Write a message",
    message="Message",
    send="Send",
    stop="Stop",
    commands="Commands",
    command_failed="/{name} failed",
    attach="Add files",
    attachments="Files",
    remove_file="Remove {name}",
    file_type="{name} is not a type of file that this chat takes.",
    file_size="{name} is larger than {limit}, the limit.",
    file_count="A message takes up to {count} files.",
    file_empty="{name} is empty.",
    file_damaged="{name} is damaged, or its name has the wrong ending.",
    file_unreadable="{name} cannot be read.",
    file_unsupported="The agent does not take files such as {name}.",
    files_unsupported="The agent takes no files.",
    record="Speak a message",
    stop_recording="Finish speaking",
    microphone_asked="Waiting for the microphone. Your browser may ask for it.",
    listening="Listening. Press the button again to finish, or Escape to discard.",
    transcribing="Turning your words into text",
    speech_empty="No words were heard.",
    speech_failed="Your words could not be turned into text. Try again, or write.",
    microphone_refused="The browser does not let this page use the microphone.",
    microphone_missing="No microphone was found.",
    microphone_insecure="The microphone needs a page over https.",
    read_aloud="Read aloud",
    stop_reading="Stop reading",
    no_voice="This device has no voice for the language of the answer.",
    working="The agent is working.",
    press_to_stop="Press {key} to stop it.",
    waiting="Answer the question above, or press {key} to cancel it.",
    busy_running="The agent is still answering. Wait or stop it first.",
    busy_waiting="The agent waits for an answer. Give it first.",
    stopped="Stopped",
    stopped_alone="Stopped, because nobody had this conversation open",
    agent_stopped="The agent stopped the run",
    run_ended="The run ended before the result.",
    try_again="Try again",
    copy="Copy",
    copied="Copied",
    copy_code="Copy the code",
    regenerate="Answer again",
    edit="Edit",
    edit_note="The messages below this one are removed.",
    waiting_messages="Sent when the agent is done",
    remove="Remove",
    good_answer="Good answer",
    bad_answer="Bad answer",
    rating_comment="What was wrong? (optional)",
    newest_message="Go to the newest message",
    answers="Answers",
    back="Back",
    tokens="Tokens: {count}",
    tokens_split="{input} in, {output} out",
    tokens_unknown="unknown",
    tokens_at_least="at least {count}",
    thinking="Thinking",
    thought="Thought for {seconds} seconds",
    thought_briefly="Thought for a moment",
    tools=dict(),
    tool_running="running",
    tool_waiting="waiting for you",
    tool_done="done",
    tool_denied="denied",
    tool_failed="failed",
    tools_used="Used {count} tools",
    tools_failed="{count} failed",
    tool_function="Function",
    tool_arguments="Arguments",
    tool_result="Result",
    no_rows="No rows",
    inspector="Inspector",
    close_inspector="Close the inspector",
    inspector_events="Events",
    inspector_tools="Tools",
    inspector_state="State",
    inspector_runs="Inspector run",
    inspector_run="Run {number}",
    inspector_save="Save the events",
    inspector_saved="Saved as {file}",
    inspector_not_saved="The events were not saved: {reason}",
    inspector_failed="The run failed: {error}",
    inspector_stopped="The run was stopped.",
    inspector_left_out="{count} more events are not kept, because the run is long.",
    inspector_not_shown="{count} more lines are only in the saved file.",
    inspector_no_events="No events yet. Send a message.",
    inspector_no_tools="The agent has named and called no tool.",
    inspector_no_state="The agent and the interface share no state.",
    inspector_frontend="runs in the interface",
    inspector_calls="calls: {count}",
    inspector_model="Another model",
    inspector_cached="{count} from the cache",
    inspector_cache_write="{count} written to the cache",
    inspector_reasoning="{count} to think",
    inspector_conversation="In this conversation: {count}",
    subagent="Sub-agent",
    subagent_running="{name}: working",
    subagent_waiting="{name}: waiting for you",
    subagent_done="{name}: done",
    subagent_failed="{name}: failed",
    agent="Agent",
    settings="Settings",
    question="{tool}?",
    agent_asks="The agent asks",
    approve="Approve",
    deny="Deny",
    submit="Send",
    cancel="Cancel",
    approved="Approved",
    denied="Denied",
    answered="Sent",
    cancelled="Cancelled",
    expired="Expired",
    yes="Yes",
    no="No",
    choose="Choose",
    value_missing="{field} is missing",
    value_no_number="{field} takes a number, not {value}",
    value_no_json="{field} takes JSON such as {example}, not {value}",
    value_invalid="{field} is not valid",
    value_low="{field} must be {limit} or more",
    value_high="{field} must be {limit} or less",
    value_early="{field} must be {limit} or later",
    value_late="{field} must be {limit} or earlier",
    value_step="{field} goes up in steps of {limit}",
    value_order="{field} ends before it starts",
    required="required",
    range_start="From",
    range_end="To",
    limits="{min} to {max}",
    search="Search",
    no_match="Nothing found",
    stars="{count} of {max}",
    task_waiting="waiting",
    task_running="running",
    task_done="done",
    task_failed="failed",
    task_skipped="skipped",
    tasks_done="{done} of {count} done",
    alert_info="Note",
    alert_success="Success",
    alert_warning="Warning",
    alert_danger="Error",
    rise="up",
    fall="down",
    trend="Trend: {values}",
    chart="Chart",
    more_values="{count} more",
    diagram="Diagram",
    map="Map",
    video="Video",
    audio="Sound",
    larger="Show {name} larger",
    smaller="Close the large picture",
    earlier="Show the ones before",
    further="Show the next ones",
    new_tab="opens in a new tab",
    rows_shown="{first} to {last} of {count}",
    earlier_rows="Earlier rows",
    later_rows="Later rows",
    not_shown="This chat cannot show {type}.",
    interface_building="Drawing",
    interface_failed="The agent could not draw its interface.",
    interface_refused="This interface of the agent is not shown: {reason}.",
    function_waiting="Waiting for an answer",
    function_failed="{name} failed.",
    function_unanswered="The agent did not answer.",
    question_function="This button does not answer the question of the agent.",
    functions_stopped="Stopped after {count} runs that the card or the agent started without you.",
    page="Page",
    page_note="Made by the agent",
    page_loading="Loading the page",
    page_failed="This page cannot be shown: {reason}.",
    page_closed="The page was closed, because it tried to leave its frame or sent too many messages.",
    page_open_link="The page wants to open this address:",
    page_send="The page wants to send this message for you:",
    page_download="The page wants to save this on your device:",
    page_more="There is more. Scroll to read all of it.",
    page_context="The agent gets this from the page with your messages:",
    page_context_stop="Do not send it",
    page_larger="Full screen",
    page_smaller="Leave full screen",
    open_link="Open",
    page_not_shown="A page that only the web chat shows.",
    conversations="Conversations",
    new_conversation="New conversation",
    close_conversations="Close the list",
    no_conversations="No conversations yet",
    more_conversations="Show more",
    conversation_running="The agent is working",
    conversation_waiting="Waits for your answer",
    search_conversations="Search the conversations",
    no_conversation_found="No conversation has these words",
    more_actions="More",
    pin="Pin",
    unpin="Unpin",
    pinned="Pinned",
    export_markdown="Save as Markdown",
    export_json="Save as JSON",
    exported="Saved as {file}",
    not_exported="The conversation was not saved: {reason}",
    user="User",
    branch="Continue in a new conversation",
    continued="{title} (continued)",
    rename="Rename",
    delete="Delete",
    delete_question="Delete “{title}”?",
    delete_many="Delete conversations",
    delete_many_question="Delete all conversations, or those without a change for {days} days? Pinned ones go only with all.",
    delete_old="Older ones",
    delete_all="All",
    save="Save",
    not_saved="This conversation is not saved: {reason}",
    busy_elsewhere="This conversation goes on in another window. Open it again once the agent is done.",
    kept_as_copy="This conversation was changed in another window. Yours goes on as a copy.",
    answer_ready="The answer is ready",
    allow_notices="Tell me when an answer is ready",
    open_chat="Open the chat",
    close_chat="Close the chat",
    earlier_messages="Earlier messages",
    open_editor="Open in the editor",
    no_editor="Name your editor in the variable VISUAL or EDITOR first.",
    editor_failed="The editor did not open: {reason}",
    quit="Quit",
    press_to_quit="Press {key} to quit.",
    switch_theme="Light or dark",
    image="Image",
)
```

Every text that a chat shows, in English by default.

A name in braces, such as `{key}`, is filled in by the chat. The messages of errors are not here, because they help the one who runs the agent.

Example

```python
labels = Labels(
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    language="de",
    tools={"list_orders": "Bestellungen"},
)
web.run("http://127.0.0.1:8000/", labels=labels)
```

### agent

```python
agent = 'Agent'
```

The name of the choice, for a screen reader.

### agent_asks

```python
agent_asks = 'The agent asks'
```

The title of a question that is not about a tool.

### alert_info

```python
alert_info = 'Note'
```

The four names of the sign of an alert, for a screen reader.

### allow_notices

```python
allow_notices = 'Tell me when an answer is ready'
```

The button that asks the browser for its permission.

### answers

```python
answers = 'Answers'
```

Goes from the message box of the terminal to the newest answer.

### attachments

```python
attachments = 'Files'
```

The name of the list of files, for a screen reader.

### back

```python
back = 'Back'
```

Goes from an answer back to the message box.

### chart

```python
chart = 'Chart'
```

The name of a chart without a title and a text, for a screen reader.

### choose

```python
choose = 'Choose'
```

Stands in a list without a choice.

### commands

```python
commands = 'Commands'
```

The name of the list that a slash opens, for a screen reader.

### continued

```python
continued = '{title} (continued)'
```

The title of a conversation that goes on from a message of another one.

### conversation_running

```python
conversation_running = 'The agent is working'
```

Stands in the list at a conversation whose agent works.

### conversation_waiting

```python
conversation_waiting = 'Waits for your answer'
```

Stands in the list at a conversation whose agent asked something.

### conversations

```python
conversations = 'Conversations'
```

The title of the list, and the name of the button that shows it.

### earlier_messages

```python
earlier_messages = 'Earlier messages'
```

The key, and the title of the list that it opens.

### edit_note

```python
edit_note = 'The messages below this one are removed.'
```

Stands beside a message that the user changes.

### function_failed

```python
function_failed = '{name} failed.'
```

Stands below a button whose function raised an error.

### function_waiting

```python
function_waiting = 'Waiting for an answer'
```

Stands below a button whose function is not done, and below a value that the agent has yet to work out.

### hint

```python
hint = ''
```

A line below the greeting.

### image

```python
image = 'Image'
```

Stands before the description of a picture, which a terminal cannot show.

### inspector

```python
inspector = 'Inspector'
```

The name of the panel, and of the button that opens it.

### inspector_conversation

```python
inspector_conversation = 'In this conversation: {count}'
```

The tokens of all runs of the conversation.

### inspector_model

```python
inspector_model = 'Another model'
```

Stands in place of the name of a model that the agent did not give.

### inspector_run

```python
inspector_run = 'Run {number}'
```

The name of one run in it.

### inspector_runs

```python
inspector_runs = 'Inspector run'
```

The name of the list of runs, for a screen reader.

### inspector_saved

```python
inspector_saved = 'Saved as {file}'
```

Where the terminal has written the events.

### interface_building

```python
interface_building = 'Drawing'
```

Stands in the place of an interface until it is there.

### language

```python
language = 'en'
```

The language of the texts, such as `de` or `pt-BR`. A screen reader on the web takes the pronunciation from it.

### limits

```python
limits = '{min} to {max}'
```

Stands in the empty number box that the terminal draws for a slider.

### message

```python
message = 'Message'
```

The name of the message box, for a screen reader.

### more_values

```python
more_values = '{count} more'
```

Ends a list of numbers that is too long to show or to read aloud.

### no_rows

```python
no_rows = 'No rows'
```

Stands in an empty table.

### not_shown

```python
not_shown = 'This chat cannot show {type}.'
```

Stands in place of a widget that is not known and brings no text.

### page

```python
page = 'Page'
```

The title of a page that has none.

### page_note

```python
page_note = 'Made by the agent'
```

Stands beside the title, so that nobody takes the page for a part of the chat.

### pinned

```python
pinned = 'Pinned'
```

Stands at a conversation that the user keeps at the top of the list.

### press_to_quit

```python
press_to_quit = 'Press {key} to quit.'
```

Answers Ctrl+C, which does not quit.

### question

```python
question = '{tool}?'
```

The title of the question whether a tool may run.

### question_function

```python
question_function = (
    "This button does not answer the question of the agent."
)
```

Tells the user of a button that calls a function, while the agent waits.

### rating_comment

```python
rating_comment = 'What was wrong? (optional)'
```

The box below an answer that the user has just rated as a bad one.

### required

```python
required = 'required'
```

Stands beside the label of a box that has to be filled in.

### rise

```python
rise = 'up'
```

Reads the sign of a change aloud, as `fall` does.

### rows_shown

```python
rows_shown = '{first} to {last} of {count}'
```

Stands below a table with pages.

### settings

```python
settings = 'Settings'
```

The name of the button beside the message box, and of the card that it opens.

### stars

```python
stars = '{count} of {max}'
```

The name of each star of a rating, for a screen reader.

### stopped_alone

```python
stopped_alone = (
    "Stopped, because nobody had this conversation open"
)
```

Stands in place of `stopped` when the time limit for such a run has ended it.

### subagent

```python
subagent = 'Sub-agent'
```

Stands in place of a name that the agent did not give.

### switch_theme

```python
switch_theme = 'Light or dark'
```

The name of the button on the web too.

### thought_briefly

```python
thought_briefly = 'Thought for a moment'
```

Stands in place of `thought` below two seconds.

### tokens_at_least

```python
tokens_at_least = 'at least {count}'
```

Stands in place of the count when the agent did not report every run.

### tokens_split

```python
tokens_split = '{input} in, {output} out'
```

Follows `tokens` when the agent reports both.

### tokens_unknown

```python
tokens_unknown = 'unknown'
```

Stands in place of a count that the agent does not report.

### tool_status

```python
tool_status
```

The word for each status of a tool call.

### tools

```python
tools = field(default_factory=dict)
```

The words for a tool or a sub-agent, by its name. Without them, `list_orders` is "List orders".

### tools_failed

```python
tools_failed = '{count} failed'
```

Follows `tools_used` when a call of the group failed.

### tools_used

```python
tools_used = 'Used {count} tools'
```

Two or more calls in a row, which open.

### user

```python
user = 'User'
```

Stands above the messages of the user in a saved conversation.

### waiting_messages

```python
waiting_messages = 'Sent when the agent is done'
```

The title of the messages that the user sent during a run.

### welcome

```python
welcome = 'How can I help?'
```

The greeting of an empty chat. The suggestions stand below it.

### inspected

```python
inspected(line)
```

Write what a line of the inspector is about.

Parameters:

| Name   | Type            | Description | Default    |
| ------ | --------------- | ----------- | ---------- |
| `line` | `InspectedLine` | The line.   | *required* |

Returns:

| Type  | Description                                         |
| ----- | --------------------------------------------------- |
| `str` | The text. The result of a tool that failed says so. |

### problem

```python
problem(name, problem)
```

Return why the answer of a box is not sent.

Parameters:

| Name      | Type      | Description           | Default    |
| --------- | --------- | --------------------- | ---------- |
| `name`    | `str`     | The label of the box. | *required* |
| `problem` | `Problem` | What is wrong.        | *required* |

Returns:

| Type  | Description                         |
| ----- | ----------------------------------- |
| `str` | The line that stands below the box. |

### reasoning

```python
reasoning(item)
```

Return the line for what the agent thinks.

Parameters:

| Name   | Type            | Description    | Default    |
| ------ | --------------- | -------------- | ---------- |
| `item` | `ReasoningItem` | The reasoning. | *required* |

Returns:

| Type  | Description                                             |
| ----- | ------------------------------------------------------- |
| `str` | "Thinking" while it goes on, and then how long it took. |

### subagent_line

```python
subagent_line(item)
```

Return the line for a sub-agent.

Parameters:

| Name   | Type           | Description    | Default    |
| ------ | -------------- | -------------- | ---------- |
| `item` | `SubagentItem` | The sub-agent. | *required* |

Returns:

| Type  | Description                                                 |
| ----- | ----------------------------------------------------------- |
| `str` | Its name and what it does now, such as "Research: working". |

### tool

```python
tool(name)
```

Return the words for a tool.

Parameters:

| Name   | Type  | Description           | Default    |
| ------ | ----- | --------------------- | ---------- |
| `name` | `str` | The name of the tool. | *required* |

Returns:

| Type  | Description                                 |
| ----- | ------------------------------------------- |
| `str` | The words from tools, or the name as words. |

### tool_group

```python
tool_group(group)
```

Return the line for several calls in a row.

Parameters:

| Name    | Type        | Description | Default    |
| ------- | ----------- | ----------- | ---------- |
| `group` | `ToolGroup` | The calls.  | *required* |

Returns:

| Type  | Description                                                        |
| ----- | ------------------------------------------------------------------ |
| `str` | The words for the tool that runs now, or how many tools were used. |

### usage

```python
usage(usage, parts=())
```

Return how many tokens something took.

Parameters:

| Name    | Type            | Description                                       | Default    |
| ------- | --------------- | ------------------------------------------------- | ---------- |
| `usage` | `Usage`         | The tokens.                                       | *required* |
| `parts` | `Sequence[str]` | Words that stand behind the input and the output. | `()`       |

Returns:

| Type  | Description                                                            |
| ----- | ---------------------------------------------------------------------- |
| `str` | The count, such as "1 204 (1 100 in, 104 out)", or that it is unknown. |

### usage_of_models

```python
usage_of_models(usage)
```

Return a line for the tokens of each model, with the parts of the counts.

Parameters:

| Name    | Type    | Description | Default    |
| ------- | ------- | ----------- | ---------- |
| `usage` | `Usage` | The tokens. | *required* |

Returns:

| Type        | Description                                                     |
| ----------- | --------------------------------------------------------------- |
| `list[str]` | The lines, or a single one that says that the count is unknown. |

## ag_ui_kit.Media

```python
Media(
    *,
    picture_hosts=(),
    map_tiles=None,
    map_credit="",
    map_credit_url=None,
)
```

The servers that a chat loads pictures of a terminal and the images of a map from.

Example

```python
media = Media(
    picture_hosts=["images.example.com"],
    map_tiles="https://tiles.example.com/{z}/{x}/{y}.png",
    map_credit="Example Maps",
)
web.run("http://127.0.0.1:8000/", media=media)
```

### map_credit

```python
map_credit = ''
```

Whom the map shows as its source, as most servers ask for.

### map_credit_url

```python
map_credit_url = None
```

The page that the source leads to.

### map_tiles

```python
map_tiles = None
```

The address of the images of a map, with `{z}`, `{x}` and `{y}`. The server sees which part of the world a user looks at. Without it, a `Map` is a list of its places.

### picture_hosts

```python
picture_hosts = ()
```

The servers whose pictures the terminal draws, such as `images.example.com`. Of another picture it shows the description and the address. A browser loads each picture of a card itself.

## ag_ui_kit.ComponentRegistry

```python
ComponentRegistry()
```

The functions that draw the items of a chat, by tool, state path or activity type.

As the `cards` of a chat, each function returns a `Card`, or None to show nothing. As the `components` of one channel, each function draws with the toolkit of that channel instead. `widget` adds a function that draws a custom widget there.

Example

```python
cards = ComponentRegistry()

@cards.tool("list_orders")
def orders(result):
    return Card(widgets=[Table.from_records(result)])
```

Start without functions.

### activity

```python
activity(activity_type)
```

Register a function for a type of activity.

Parameters:

| Name            | Type  | Description                                   | Default    |
| --------------- | ----- | --------------------------------------------- | ---------- |
| `activity_type` | `str` | The type the agent sends, such as web_search. | *required* |

Returns:

| Type                               | Description                                           |
| ---------------------------------- | ----------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the activity's content. |

### approval

```python
approval(tool)
```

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

### draw

```python
draw(item)
```

Call the function for an item with the item's data.

Parameters:

| Name   | Type   | Description                                               | Default    |
| ------ | ------ | --------------------------------------------------------- | ---------- |
| `item` | `Item` | The item. A tool call is drawn only once it has a result. | *required* |

Returns:

| Type  | Description                                                        |
| ----- | ------------------------------------------------------------------ |
| `Any` | What the function returns, or None without a function or a result. |

### find

```python
find(kind, name)
```

Return the function for an item.

Parameters:

| Name   | Type  | Description                                      | Default    |
| ------ | ----- | ------------------------------------------------ | ---------- |
| `kind` | `str` | The kind of the item, or widget.                 | *required* |
| `name` | `str` | The name of the item, or the type of the widget. | *required* |

Returns:

| Type                 | Description |
| -------------------- | ----------- |
| \`Callable[..., Any] | None\`      |

### names

```python
names(kind)
```

List what is registered for one kind of item.

Parameters:

| Name   | Type  | Description                           | Default    |
| ------ | ----- | ------------------------------------- | ---------- |
| `kind` | `str` | The kind of the items, such as state. | *required* |

Returns:

| Type        | Description                                   |
| ----------- | --------------------------------------------- |
| `list[str]` | The names, in the order they were registered. |

### state

```python
state(path='')
```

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

### tool

```python
tool(name)
```

Register a function for the result of a tool.

Parameters:

| Name   | Type  | Description       | Default    |
| ------ | ----- | ----------------- | ---------- |
| `name` | `str` | Name of the tool. | *required* |

Returns:

| Type                               | Description                                                                   |
| ---------------------------------- | ----------------------------------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the result, or of the result and the arguments. |

### widget

```python
widget(widget)
```

Register a function that draws a custom widget, for one channel.

Parameters:

| Name     | Type                 | Description              | Default    |
| -------- | -------------------- | ------------------------ | ---------- |
| `widget` | `type[CustomWidget]` | The class of the widget. | *required* |

Returns:

| Type                               | Description                                                             |
| ---------------------------------- | ----------------------------------------------------------------------- |
| `Callable[[FunctionT], FunctionT]` | A decorator for a function of the widget. On the web it draws NiceGUI   |
| `Callable[[FunctionT], FunctionT]` | elements at the current place, and in the terminal it returns a Textual |
| `Callable[[FunctionT], FunctionT]` | widget.                                                                 |

Raises:

| Type        | Description                      |
| ----------- | -------------------------------- |
| `TypeError` | The class is not a CustomWidget. |

## ag_ui_kit.frontend_tool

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

```python
frontend_tool(
    function=None,
    /,
    *,
    name=None,
    description=None,
    approval=False,
)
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

## ag_ui_kit.FrontendTool

```python
FrontendTool(
    function, *, name=None, description=None, approval=False
)
```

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

### definition

```python
definition()
```

Return the tool as the agent receives it.

Returns:

| Type   | Description                                                      |
| ------ | ---------------------------------------------------------------- |
| `Tool` | The name, the description and the JSON Schema of the parameters. |

### run

```python
run(arguments)
```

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

## ag_ui_kit.check_stream

```python
check_stream(text)
```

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

## ag_ui_kit.client.inspector.Inspector

```python
Inspector()
```

The last runs of a chat, with every event as the agent sent it.

A `ChatSession` with `inspector=True` has one as `session.inspector`.

Example

```python
session = ChatSession("http://127.0.0.1:8000/", inspector=True)
await session.send("Which orders are late?")
run = session.inspector.runs[-1]
Path(run.file_name()).write_text(run.as_stream(), encoding="utf-8")
```

Start without a run.

### hidden

```python
hidden = {}
```

The messages with a password, each with what is kept in its place. An agent can send a message of the user back.

### runs

```python
runs = []
```

The runs, from the oldest to the newest. Old ones are left out.

### version

```python
version = 0
```

Goes up with each change, so that a panel knows when to draw again.

### add

```python
add(run, data)
```

Keep one event.

Parameters:

| Name   | Type           | Description                 | Default    |
| ------ | -------------- | --------------------------- | ---------- |
| `run`  | `InspectedRun` | The run that it belongs to. | *required* |
| `data` | `str`          | Its JSON text.              | *required* |

### run

```python
run(agent)
```

Keep the events that are read inside the block.

Parameters:

| Name    | Type  | Description            | Default    |
| ------- | ----- | ---------------------- | ---------- |
| `agent` | `str` | The name of the agent. | *required* |

Yields:

| Type           | Description |
| -------------- | ----------- |
| `InspectedRun` | The run.    |

## ag_ui_kit.client.inspector.InspectedRun

```python
InspectedRun(
    *,
    number,
    agent,
    started,
    events=list(),
    end="",
    error="",
    usage=None,
    left_out=0,
    size=0,
)
```

The events of one run.

### agent

```python
agent
```

The name of the agent, empty when the chat has a single one.

### end

```python
end = ''
```

How it ended, empty while it goes.

### error

```python
error = ''
```

Why it failed.

### left_out

```python
left_out = 0
```

How many events were not kept, because the run passed the limit on its size.

### number

```python
number
```

Its place in the chat, from 1.

### size

```python
size = 0
```

How many bytes the events take in memory.

### usage

```python
usage = None
```

The tokens that it took, None until it ends.

### as_stream

```python
as_stream()
```

Write the events as Server-Sent Events, which `ag-ui-kit check` reads.

Returns:

| Type  | Description            |
| ----- | ---------------------- |
| `str` | The content of a file. |

### file_name

```python
file_name()
```

Return a name for the file with the events.

Returns:

| Type  | Description                                     |
| ----- | ----------------------------------------------- |
| `str` | The name, such as events-20261229-143055-2.sse. |

### lines

```python
lines()
```

Put the pieces of one text that follow each other into one line.

Returns:

| Type                  | Description                            |
| --------------------- | -------------------------------------- |
| `list[InspectedLine]` | The lines, from the first to the last. |

## ag_ui_kit.client.inspector.InspectedEvent

```python
InspectedEvent(
    *,
    number,
    seconds,
    type,
    about,
    text,
    piece_of="",
    is_error=False,
)
```

One event of an agent.

### about

```python
about
```

What it is about, in a few words.

### is_error

```python
is_error = False
```

Whether it says that the run or a tool failed.

### number

```python
number
```

Its place in the run, from 1. `ag-ui-kit check` counts in the same way.

### piece_of

```python
piece_of = ''
```

The id of the text that it adds a piece to, or an empty text.

### seconds

```python
seconds
```

How long after the start of the run it came.

### text

```python
text
```

The JSON as the agent sent it.

### type

```python
type
```

Its type, or `?` when it cannot be read.

## ag_ui_kit.client.inspector.InspectedTool

```python
InspectedTool(
    *,
    name,
    description="",
    parameters=dict(),
    is_frontend=False,
    calls=0,
)
```

A tool that the agent has, or that it has called.

### calls

```python
calls = 0
```

How often the conversation shows a call of it.

### is_frontend

```python
is_frontend = False
```

Whether it runs in the interface, and not in the agent.

### details

```python
details()
```

Write the parameters as indented JSON Schema, to read them.

Returns:

| Type  | Description                                       |
| ----- | ------------------------------------------------- |
| `str` | The text, empty when the agent did not tell them. |

______________________________________________________________________

## Items

The entries of a chat. `session.items` holds them from top to bottom, and options such as `answer_actions` and `on_rating` take one.

## ag_ui_kit.client.items.Item

```python
Item(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
)
```

One entry of a chat.

### card

```python
card = None
```

The card that shows the item, or None when it has none.

### data

```python
data = None
```

The value behind the card, such as the parsed result of a tool.

### id

```python
id
```

Identifies the item in its chat.

### kind

```python
kind
```

What the item is: message, reasoning, tool, subagent, state, activity, approval or notice.

### name

```python
name = ''
```

What a component registry finds the item by, such as the name of the tool.

### run_id

```python
run_id = ''
```

The run that brought it, as the agent and its trace name it. It is empty for what the user wrote, and in conversations from before version 0.5.0.

### subagent

```python
subagent = ''
```

The id of the `SubagentItem` that it belongs to, empty for the agent itself.

## ag_ui_kit.client.items.MessageItem

```python
MessageItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    role="assistant",
    text="",
    done=True,
    rating=None,
    comment="",
    time=None,
    attachments=(),
    pressed=False,
    usage=None,
)
```

Bases: `Item`

A message of the user or the agent.

### attachments

```python
attachments = ()
```

The files that the user sent with it.

### comment

```python
comment = ''
```

What the user wrote about a rating of `down`.

### done

```python
done = True
```

Whether the text is complete.

### pressed

```python
pressed = False
```

Whether the user pressed a button of an interface in place of writing. `text` is then what the button says, and the message cannot be changed.

### rating

```python
rating = None
```

What the user thinks of the answer.

### role

```python
role = 'assistant'
```

`user` or `assistant`.

### text

```python
text = ''
```

The text so far, with Markdown formatting.

### time

```python
time = None
```

When it began, or None in conversations from before version 0.5.0.

### usage

```python
usage = None
```

The tokens of the runs that led to the answer. The last message of an answer has them.

## ag_ui_kit.client.items.ReasoningItem

```python
ReasoningItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    text="",
    done=False,
    seconds=0.0,
)
```

Bases: `Item`

What the agent thinks before it answers.

### done

```python
done = False
```

Whether the agent has finished to think.

### seconds

```python
seconds = 0.0
```

How long the agent thought, once it is done.

### text

```python
text = ''
```

The thoughts so far, with Markdown formatting. Some agents keep them to themselves, and the text stays empty.

## ag_ui_kit.client.items.ToolItem

```python
ToolItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    arguments=dict(),
    status="running",
    text="",
)
```

Bases: `Item`

A tool call of the agent, with its result in `data`.

### arguments

```python
arguments = field(default_factory=dict)
```

The arguments, empty until the agent has sent all of them.

### result

```python
result
```

The parsed result, None before it arrives.

### status

```python
status = 'running'
```

`waiting` is a call that waits for the user's approval.

### text

```python
text = ''
```

The result as text, or why the call failed.

## ag_ui_kit.client.items.SubagentItem

```python
SubagentItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    description="",
    status="running",
    text="",
)
```

Bases: `Item`

An agent that the agent gave a part of the work to. `name` is what the agent calls it.

The items that name it in `subagent` come after it, but not always next to each other, because two sub-agents can work at once.

### description

```python
description = ''
```

What it does, in the words of the agent.

### status

```python
status = 'running'
```

`waiting` is a sub-agent that waits for an answer of the user.

### text

```python
text = ''
```

Why it failed.

## ag_ui_kit.client.items.StateItem

```python
StateItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
)
```

Bases: `Item`

A part of the shared state. `name` is its JSON pointer and `data` its value.

## ag_ui_kit.client.items.ActivityItem

```python
ActivityItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    view_state=None,
)
```

Bases: `Item`

Progress the agent reports. `name` is its type and `data` its content.

### view_state

```python
view_state = None
```

What an MCP app keeps for the next time that it is shown. The agent never gets it.

## ag_ui_kit.client.items.ApprovalItem

```python
ApprovalItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    message="",
    arguments=dict(),
    status="open",
    controls=(lambda: Card(widgets=[]))(),
)
```

Bases: `Item`

A question the agent waits for. `name` is the tool that needs the answer, if any.

### arguments

```python
arguments = field(default_factory=dict)
```

The arguments of the tool call to approve.

### controls

```python
controls = field(default_factory=lambda: Card(widgets=[]))
```

The buttons, or the answer once it is given. `card` ends with the same widgets, so a channel shows `controls` only below a component it draws in place of the card.

### message

```python
message = ''
```

What the agent asks.

### status

```python
status = 'open'
```

`answered` is a form that the user has sent, or a button of the agent's card that neither approves nor denies.

## ag_ui_kit.client.items.NoticeItem

```python
NoticeItem(
    *,
    id,
    name="",
    card=None,
    data=None,
    subagent="",
    run_id="",
    level="info",
    text="",
    retry=False,
)
```

Bases: `Item`

A line about the chat itself, such as an agent that cannot be reached.

### retry

```python
retry = False
```

Whether `ChatSession.retry` can start the broken run again.

## ag_ui_kit.client.items.ToolGroup

```python
ToolGroup(*, items)
```

Two or more tool calls in a row, which a channel shows as one line that opens.

### failed

```python
failed
```

How many of the calls failed.

### items

```python
items
```

The calls, from the first to the last.

### running

```python
running
```

The call that goes on now, the latest one when there are several.

## ag_ui_kit.client.items.WaitingMessage

```python
WaitingMessage(*, id, text, attachments=())
```

A message that the user sent during a run. It goes out when the run ends.

### id

```python
id
```

Identifies the message until it is sent.

______________________________________________________________________

## Cards

A `Card` and the widgets that it holds. [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) shows each of them with its pictures and code.

## ag_ui_kit.Card

Bases: `Model`

A list of widgets that a channel draws as one block.

Example

```python
Card(widgets=[Header(text="Late orders"), Table(columns=["Order"], rows=[[1042]])])
```

### levels

```python
levels = MOST_LEVELS
```

How deep widgets stand inside each other: the card, a container, and one inside it.

### actions

```python
actions()
```

List every widget the user acts on, wherever it stands in the card.

Returns:

| Type           | Description |
| -------------- | ----------- |
| \`list\[Button | Box\]\`     |

## ag_ui_kit.validate_card

```python
validate_card(data)
```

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

## ag_ui_kit.Actions

Bases: `Group`

Buttons, lists and boxes side by side.

A click on a button carries the answers of every list and box of the same card.

### groups

```python
groups()
```

List the buttons, lists and boxes.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.Alert

Bases: `Model`

A message that stands out, such as a warning before a step that cannot be undone.

## ag_ui_kit.Audio

Bases: `Model`

A sound from the web, which loads when the user starts it.

## ag_ui_kit.Badge

Bases: `Model`

One short word of a `Badges` widget.

## ag_ui_kit.Badges

Bases: `Model`

Short words side by side, such as the states or the tags of an order.

## ag_ui_kit.BarChart

Bases: `SeriesChart`

Numbers as bars, to compare a few things with each other.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Button

Bases: `Model`

A button that starts an action.

## ag_ui_kit.Checkbox

Bases: `Box`

One box to tick, such as a consent, or a switch.

### answer

```python
answer(given)
```

Return whether the box is ticked.

Parameters:

| Name    | Type  | Description           | Default    |
| ------- | ----- | --------------------- | ---------- |
| `given` | `Any` | The state of the box. | *required* |

Returns:

| Type        | Description                                          |
| ----------- | ---------------------------------------------------- |
| `JsonValue` | True or False. With required, only True can be sent. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Code

Bases: `Model`

Code, a file or the changes of one, with the colours of its language.

## ag_ui_kit.Collapsible

Bases: `Group`

A part of a card that the user opens and closes.

### groups

```python
groups()
```

List the widgets of the part.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.Columns

Bases: `Group`

Widgets side by side, which stand below each other where there is no room.

### groups

```python
groups()
```

List the widgets of each column.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.CustomWidget

Bases: `Model`

The base of a custom widget, which a card checks, holds and sends as any other.

Its type holds a point, so that it is never the name of a later widget of ag-ui-kit. Register a function that draws it with `ComponentRegistry.widget` for each channel. A channel without one shows its `text`.

Example

```python
class SeatMap(CustomWidget):
    type: Literal["shop.seat_map"] = "shop.seat_map"
    rows: list[str]

Card(widgets=[SeatMap(rows=["A", "B"], text="Rows A and B are free")])
```

## ag_ui_kit.DateInput

Bases: `Box`

A box that takes a date, or a date with its time.

### answer

```python
answer(given)
```

Return the date as ISO 8601 writes it.

Parameters:

| Name    | Type  | Description                                            | Default    |
| ------- | ----- | ------------------------------------------------------ | ---------- |
| `given` | `Any` | The text in the box. With range, a list of both texts. | *required* |

Returns:

| Type        | Description                                                                |
| ----------- | -------------------------------------------------------------------------- |
| `JsonValue` | The date, such as 2026-12-30, or 2026-12-30T14:30 with time. With range, a |
| `JsonValue` | list of two dates. None for an empty box and for a text that is no date.   |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |
| \`Problem | None\`      |

## ag_ui_kit.Diagram

Bases: `Model`

Boxes with arrows between them, such as the steps of a process.

### lines

```python
lines(signs=None)
```

Write each arrow as a line, for a reader that has no picture.

Parameters:

| Name    | Type                | Description | Default                                             |
| ------- | ------------------- | ----------- | --------------------------------------------------- |
| `signs` | \`Mapping[str, str] | None\`      | What stands before the name of a box, by its style. |

Returns:

| Type        | Description                                                                   |
| ----------- | ----------------------------------------------------------------------------- |
| `list[str]` | Lines such as "Pack → Ship: 95 %", and the name of each box without an arrow. |

## ag_ui_kit.DiagramEdge

Bases: `Model`

One arrow of a `Diagram`.

## ag_ui_kit.DiagramNode

Bases: `Model`

One box of a `Diagram`.

## ag_ui_kit.Divider

Bases: `Model`

A line between two parts of a card.

## ag_ui_kit.Field

Bases: `Model`

One label with its value, as a `Fields` widget holds them.

## ag_ui_kit.Fields

Bases: `Model`

Labels with their values, such as the details of one order.

### from_mapping

```python
from_mapping(values, *, labels=None)
```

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

## ag_ui_kit.Gallery

Bases: `Model`

Several pictures in a row, each of which opens large.

## ag_ui_kit.GaugeChart

Bases: `Chart`

One number between two ends, such as how full a warehouse is.

## ag_ui_kit.Header

Bases: `Model`

The title of a card, with an optional line below it.

## ag_ui_kit.HeatmapChart

Bases: `Chart`

A grid whose cells are darker the higher their number is.

## ag_ui_kit.Image

Bases: `Picture`

A picture from the web, or one held in the card itself.

## ag_ui_kit.Input

Bases: `Box`

A box in which the user types text.

### answer

```python
answer(given)
```

Return the text.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                       |
| ----------- | --------------------------------- |
| `JsonValue` | The text, empty for an empty box. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Limit

Bases: `Model`

A value of a `GaugeChart` from which on it has another meaning.

## ag_ui_kit.LineChart

Bases: `SeriesChart`

Numbers as lines, to show how they change.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Link

Bases: `Model`

One entry of a `Links` widget.

## ag_ui_kit.Links

Bases: `Model`

Links to pages, such as the sources of an answer.

## ag_ui_kit.Map

Bases: `Model`

Places on a map, or as a list where the application names no server for maps.

## ag_ui_kit.Markdown

Bases: `Model`

Text with Markdown formatting, such as lists, links, code and formulas.

## ag_ui_kit.Metric

Bases: `Model`

One figure of a `Metrics` widget.

### is_good

```python
is_good
```

Whether the way is the better one, None when the card does not say so.

### way

```python
way
```

Whether the figure rose or fell, by its change or else by its trend.

## ag_ui_kit.Metrics

Bases: `Model`

A few figures side by side, each with its change.

## ag_ui_kit.NumberInput

Bases: `Box`

A box that takes a number.

### answer

```python
answer(given)
```

Return the number that the text writes.

Parameters:

| Name    | Type  | Description                       | Default    |
| ------- | ----- | --------------------------------- | ---------- |
| `given` | `Any` | The text in the box, or a number. | *required* |

Returns:

| Type        | Description                                                         |
| ----------- | ------------------------------------------------------------------- |
| `JsonValue` | The number, None for an empty box and for a text that is no number. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Option

Bases: `Model`

One choice of a `Select` widget.

## ag_ui_kit.PasswordInput

Bases: `Box`

A box whose text is hidden. The chat neither keeps the text nor shows it again.

It has no `value`, because a password never stands in a card.

### answer

```python
answer(given)
```

Return the text.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                       |
| ----------- | --------------------------------- |
| `JsonValue` | The text, empty for an empty box. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Picture

Bases: `Model`

The fields of a picture, alone or in a `Gallery`.

## ag_ui_kit.PieChart

Bases: `Chart`

The parts of a whole, each with its share.

## ag_ui_kit.Place

Bases: `Model`

One place of a `Map`.

### coordinates

```python
coordinates
```

Both numbers as a map writes them, such as `53.55, 9.99`.

## ag_ui_kit.Point

Bases: `Model`

One point of a `ScatterChart`.

## ag_ui_kit.PointSeries

Bases: `Model`

Points of one kind in a `ScatterChart`.

## ag_ui_kit.Progress

Bases: `Model`

How far one piece of work has come.

## ag_ui_kit.RadarChart

Bases: `SeriesChart`

A few things compared by several numbers, each on an axis of its own.

### from_records

```python
from_records(
    records,
    *,
    labels,
    series,
    title=None,
    unit=None,
    text=None,
    **settings,
)
```

Build the chart from a list of dictionaries, such as a tool's result.

Parameters:

| Name       | Type                          | Description                                                             | Default                                                         |
| ---------- | ----------------------------- | ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| `records`  | `Iterable[Mapping[str, Any]]` | One dictionary for each label.                                          | *required*                                                      |
| `labels`   | `str`                         | The key that holds the label.                                           | *required*                                                      |
| `series`   | `Mapping[str, str]`           | The keys that hold the numbers, in order, with the name of each series. | *required*                                                      |
| `title`    | \`str                         | None\`                                                                  | A line above the chart.                                         |
| `unit`     | \`str                         | None\`                                                                  | Unit of the numbers.                                            |
| `text`     | \`str                         | None\`                                                                  | What the chart shows, for a screen reader and for the terminal. |
| `settings` | `Any`                         | The other fields of the chart, such as stacked.                         | `{}`                                                            |

Returns:

| Type   | Description                                                   |
| ------ | ------------------------------------------------------------- |
| `Self` | The chart. A key that a record lacks, None and NaN are a gap. |

Raises:

| Type         | Description                          |
| ------------ | ------------------------------------ |
| `ValueError` | A value of a series is not a number. |

## ag_ui_kit.Rating

Bases: `Box`

A row of stars that the user gives.

### answer

```python
answer(given)
```

Return the number of stars.

Parameters:

| Name    | Type  | Description | Default    |
| ------- | ----- | ----------- | ---------- |
| `given` | `Any` | The number. | *required* |

Returns:

| Type        | Description                      |
| ----------- | -------------------------------- |
| `JsonValue` | The number, None without a star. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.ScatterChart

Bases: `Chart`

Points with two numbers each, to show whether one depends on the other.

## ag_ui_kit.Section

Bases: `Model`

A titled paragraph inside a card.

## ag_ui_kit.Select

Bases: `Box`

A list from which the user picks one option, or several.

### is_menu

```python
is_menu
```

Whether the options stand in a menu, by `look` or by what fits `multiple`.

### answer

```python
answer(given)
```

Return the value of the option, or a list of values with `multiple`.

Parameters:

| Name    | Type  | Description                                   | Default    |
| ------- | ----- | --------------------------------------------- | ---------- |
| `given` | `Any` | The value or the values that the user picked. | *required* |

Returns:

| Type        | Description                                                         |
| ----------- | ------------------------------------------------------------------- |
| `JsonValue` | The answer, None when nothing is picked from a list for one option. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Series

Bases: `Model`

One row of numbers in a chart, such as the waits of one day.

## ag_ui_kit.Slider

Bases: `Box`

A number, or a range of numbers, that the user sets by moving a handle.

### answer

```python
answer(given)
```

Return the number, or both ends with `range`.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | A number or its text. With range, a list of two of them. | *required* |

Returns:

| Type        | Description                                   |
| ----------- | --------------------------------------------- |
| `JsonValue` | The answer, None before the user has set one. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |
| \`Problem | None\`      |

## ag_ui_kit.Tab

Bases: `Model`

One tab of a `Tabs` widget.

## ag_ui_kit.Table

Bases: `Model`

Rows of values under named columns.

### from_records

```python
from_records(
    records,
    *,
    columns=None,
    caption=None,
    badges=None,
    page_size=None,
)
```

Build the table from a list of dictionaries, such as a tool's result.

Parameters:

| Name        | Type                          | Description                  | Default                                                                                                                          |
| ----------- | ----------------------------- | ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `records`   | `Iterable[Mapping[str, Any]]` | One dictionary for each row. | *required*                                                                                                                       |
| `columns`   | \`Mapping[str, str]           | None\`                       | The keys to show, in order, with the name of each column. Without it, every key of the first record is shown under its own name. |
| `caption`   | \`str                         | None\`                       | A line that says what the table holds.                                                                                           |
| `badges`    | \`Mapping[str, BadgeStyle]    | None\`                       | Texts of cells to show as a badge, each with the meaning of its colour.                                                          |
| `page_size` | \`int                         | None\`                       | How many rows to show at once. Without it, all of them.                                                                          |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `Self` | The table. A key that a record lacks gives an empty value, and a value that is |
| `Self` | not text, a number or a truth value is shown as its text.                      |

Raises:

| Type         | Description                                                       |
| ------------ | ----------------------------------------------------------------- |
| `ValueError` | columns is missing and there is no record to read the names from. |

### is_numeric

```python
is_numeric(column)
```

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

## ag_ui_kit.Tabs

Bases: `Group`

Parts of a card of which the user sees one at a time.

### groups

```python
groups()
```

List the widgets of each tab.

Returns:

| Type                      | Description                     |
| ------------------------- | ------------------------------- |
| \`list\[tuple\[tuple\[str | int, ...\], Sequence[Any]\]\]\` |

## ag_ui_kit.TagsInput

Bases: `Box`

A box that takes several words, such as the tags of an order.

### answer

```python
answer(given)
```

Return the words.

Parameters:

| Name    | Type  | Description                                                         | Default    |
| ------- | ----- | ------------------------------------------------------------------- | ---------- |
| `given` | `Any` | The words as a list, or as a text with a comma between two of them. | *required* |

Returns:

| Type        | Description               |
| ----------- | ------------------------- |
| `JsonValue` | Each word once, in order. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Task

Bases: `Model`

One step of a `Tasks` widget.

## ag_ui_kit.Tasks

Bases: `Model`

The steps of a piece of work, each with its status.

## ag_ui_kit.Text

Bases: `Model`

A line or a paragraph of plain text.

## ag_ui_kit.TimeInput

Bases: `Box`

A box that takes a time of the day.

### answer

```python
answer(given)
```

Return the time with its hours and minutes.

Parameters:

| Name    | Type  | Description          | Default    |
| ------- | ----- | -------------------- | ---------- |
| `given` | `Any` | The text in the box. | *required* |

Returns:

| Type        | Description                                                                    |
| ----------- | ------------------------------------------------------------------------------ |
| `JsonValue` | The time, such as 14:30. None for an empty box and for a text that is no time. |

### problem

```python
problem(given)
```

Tell why a button cannot send what the user gave.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `given` | `Any` | What the control of a channel holds, as answer takes it. | *required* |

Returns:

| Type      | Description |
| --------- | ----------- |
| \`Problem | None\`      |

## ag_ui_kit.Timeline

Bases: `Model`

What happened one after the other, such as the way of an order.

## ag_ui_kit.TimelineEvent

Bases: `Model`

One event of a `Timeline`.

## ag_ui_kit.Tree

Bases: `Model`

Entries with others below them, such as folders, that open and close.

### from_value

```python
from_value(value, *, label='value')
```

Build the tree from JSON data, such as a nested result of a tool.

Parameters:

| Name    | Type  | Description                                              | Default    |
| ------- | ----- | -------------------------------------------------------- | ---------- |
| `value` | `Any` | Dictionaries, lists and single values inside each other. | *required* |
| `label` | `str` | Name of the entry at the top.                            | `'value'`  |

Returns:

| Type   | Description                                                                    |
| ------ | ------------------------------------------------------------------------------ |
| `Self` | The tree. Its first level is open. A key is the name of an entry, and an entry |
| `Self` | of a list has its number.                                                      |

## ag_ui_kit.TreeNode

Bases: `Model`

One entry of a `Tree`, with the entries below it.

## ag_ui_kit.Video

Bases: `Model`

A video from the web, which loads when the user starts it.

______________________________________________________________________

## Channels

`Channel` is the interface that draws a `ChatSession`. The web and the terminal implement it.

## ag_ui_kit.Channel

Bases: `ABC`

Shows the items of a chat in one place, such as a browser page or a terminal.

The delivery engine awaits the methods one at a time, in the order of the changes.

### decode_interaction

```python
decode_interaction(payload)
```

Read what the user did from an event of the channel's toolkit.

A button sends its value with the answers of every list and box of its card. A select in a card without a button sends its choice at once.

Parameters:

| Name      | Type  | Description | Default    |
| --------- | ----- | ----------- | ---------- |
| `payload` | `Any` | The event.  | *required* |

Returns:

| Type          | Description                                |
| ------------- | ------------------------------------------ |
| `Interaction` | The interaction, for ChatSession.interact. |

### delete

```python
delete(ref)
```

Remove an item.

Parameters:

| Name  | Type  | Description                | Default    |
| ----- | ----- | -------------------------- | ---------- |
| `ref` | `Any` | What post returned for it. | *required* |

### post

```python
post(item)
```

Show a new item at the end.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type  | Description                                           |
| ----- | ----------------------------------------------------- |
| `Any` | What update, stream and delete need to find it again. |

### render

```python
render(card)
```

Draw a card.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Type  | Description                          |
| ----- | ------------------------------------ |
| `Any` | The card in the form of the channel. |

### set_status

```python
set_status(status, suggestions)
```

Show whether the chat takes a message. A channel without a place for it does nothing.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### start

```python
start()
```

Get ready to show items.

### stop

```python
stop()
```

Release what `start` took.

### stream

```python
stream(ref, item, delta)
```

Add a piece of text to a message or to reasoning.

Parameters:

| Name    | Type          | Description                | Default                                                           |
| ------- | ------------- | -------------------------- | ----------------------------------------------------------------- |
| `ref`   | `Any`         | What post returned for it. | *required*                                                        |
| `item`  | \`MessageItem | ReasoningItem\`            | The message or the reasoning, whose text holds the piece already. |
| `delta` | `str`         | The piece.                 | *required*                                                        |

### update

```python
update(ref, item)
```

Show an item that changed.

Parameters:

| Name   | Type   | Description                | Default    |
| ------ | ------ | -------------------------- | ---------- |
| `ref`  | `Any`  | What post returned for it. | *required* |
| `item` | `Item` | The item as it is now.     | *required* |

## ag_ui_kit.ChannelCapabilities

```python
ChannelCapabilities(*, streams=True, edits=True)
```

What a channel can do.

The delivery engine leaves out the pieces of a text without `streams`, and the changes of an item without `edits`.

### edits

```python
edits = True
```

Whether an item can change after it was posted.

### streams

```python
streams = True
```

Whether text can be added to a message piece by piece.

## ag_ui_kit.Interaction

```python
Interaction(
    *, item_id, widget_id, value=None, values=dict()
)
```

What the user did with a widget of a card.

### item_id

```python
item_id
```

The item whose card holds the widget.

### value

```python
value = None
```

The value of the button, or what was picked or typed.

### values

```python
values = field(default_factory=dict)
```

The answer of every list and box of the same card, by id. A number is a number, and an empty number, date or time is None.

### widget_id

```python
widget_id
```

The button, select or input.

## ag_ui_kit.channels.Delivery

```python
Delivery(session, channel)
```

Shows one session on one channel.

Connect the two. Nothing is shown before `start`.

Parameters:

| Name      | Type          | Description       | Default    |
| --------- | ------------- | ----------------- | ---------- |
| `session` | `ChatSession` | The conversation. | *required* |
| `channel` | `Channel`     | Where to show it. | *required* |

### item_added

```python
item_added(item)
```

Post a new item, or wait until it is complete on a channel without edits.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### item_changed

```python
item_changed(item)
```

Update an item, or post it now that it is complete.

Parameters:

| Name   | Type   | Description            | Default    |
| ------ | ------ | ---------------------- | ---------- |
| `item` | `Item` | The item as it is now. | *required* |

### item_removed

```python
item_removed(item)
```

Remove an item that was posted.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

### start

```python
start()
```

Start the channel, show what the session holds and follow its changes.

### status_changed

```python
status_changed(status, suggestions)
```

Pass the status and the suggestions on.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### stop

```python
stop()
```

Stop following the session, and stop the channel.

### text_added

```python
text_added(item, delta)
```

Pass a piece of text on. Without streaming, the text goes out when it is complete.

Parameters:

| Name    | Type          | Description     | Default                       |
| ------- | ------------- | --------------- | ----------------------------- |
| `item`  | \`MessageItem | ReasoningItem\` | The message or the reasoning. |
| `delta` | `str`         | The piece.      | *required*                    |

______________________________________________________________________

## Web

The module `ag_ui_kit.web`, which needs the extra `web`.

## ag_ui_kit.web.run

```python
run(
    agent,
    *,
    title=None,
    cards=None,
    components=None,
    tools=(),
    suggestions=(),
    context=None,
    actions=None,
    state=None,
    headers=None,
    settings=None,
    forwarded_props=None,
    labels=None,
    message_actions=None,
    on_rating=None,
    on_error=None,
    on_usage=None,
    show_usage=False,
    conversations=None,
    user=None,
    attachments=None,
    commands=(),
    a2ui=None,
    apps=None,
    media=None,
    inspector=False,
    theme=None,
    brand=None,
    voice=None,
    parts=None,
    keep_running=KEEP_RUNNING,
    times=False,
    notices=True,
    host="127.0.0.1",
    port=8080,
    show=True,
)
```

Serve a chat with an agent as a web app, until the program is stopped.

Each browser tab has a conversation of its own, which a reload of the page keeps. With `conversations`, a user finds the earlier ones in a list beside the chat.

Example

```python
from ag_ui_kit import web

web.run("http://127.0.0.1:8000/", title="Shop Assistant")
```

Parameters:

| Name              | Type                           | Description                                                                                                                   | Default                                                                                                                                                                                                                                                      |
| ----------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `agent`           | \`str                          | Agent                                                                                                                         | Agents\`                                                                                                                                                                                                                                                     |
| `title`           | \`str                          | None\`                                                                                                                        | Title of the chat. Without it, the name the agent gives.                                                                                                                                                                                                     |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                        | Functions that turn a result, a state or an activity into a card.                                                                                                                                                                                            |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                        | Functions that draw NiceGUI elements in place of a card.                                                                                                                                                                                                     |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                           | `()`                                                                                                                                                                                                                                                         |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. The chat does not wait for an async one.    | `()`                                                                                                                                                                                                                                                         |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                        | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                                                                                                                  |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                        | Functions of an interaction and the session, by the id of the button that starts them.                                                                                                                                                                       |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                | `None`                                                                                                                                                                                                                                                       |
| `headers`         | \`SessionHeaders               | None\`                                                                                                                        | Headers for every request to an address, such as an authorization, or a function of the session that returns them, sync or async. It is called before each request, so each user can have a token of their own. With several agents, each address gets them. |
| `settings`        | \`Card                         | None\`                                                                                                                        | A card of lists and boxes, such as one for the model, that a button beside the message box opens. The agent gets the values with each run, in forwarded_props by the id of the box.                                                                          |
| `forwarded_props` | \`Mapping[str, Any]            | None\`                                                                                                                        | Values that the agent gets with each run, in the field of AG-UI with this name. The user does not see them.                                                                                                                                                  |
| `labels`          | \`Labels                       | None\`                                                                                                                        | The texts of the interface, for another language.                                                                                                                                                                                                            |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                        | Functions of an answer and the session, by the label of the button that each answer shows for them.                                                                                                                                                          |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                        | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                                                                                                                       |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                        | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                                                                                                             |
| `on_usage`        | \`UsageHandler                 | None\`                                                                                                                        | Takes the tokens of each run that the agent reports, with the session, for example to count them for each user.                                                                                                                                              |
| `show_usage`      | `bool`                         | Whether a line below each answer says how many tokens it took.                                                                | `False`                                                                                                                                                                                                                                                      |
| `conversations`   | \`Store                        | None\`                                                                                                                        | Where to keep the conversations, which the chat lists. Without it, nothing is kept.                                                                                                                                                                          |
| `user`            | \`Callable\[[], Any\]          | None\`                                                                                                                        | Returns the name of the user of the current page, who sees no conversations of others. For an empty name or None, nothing is kept. host has to be this computer without it.                                                                                  |
| `attachments`     | \`Attachments                  | None\`                                                                                                                        | Which files the user may send, by a button, by dropping or by pasting. Without it, none.                                                                                                                                                                     |
| `commands`        | `Iterable[Command]`            | What the user can start with a slash in the message box.                                                                      | `()`                                                                                                                                                                                                                                                         |
| `a2ui`            | \`A2UI                         | None\`                                                                                                                        | Lets the agent draw interfaces such as forms and tables. Without it, it cannot.                                                                                                                                                                              |
| `apps`            | \`Apps                         | None\`                                                                                                                        | Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps them apart. Without it, their text.                                                                                                                                              |
| `media`           | \`Media                        | None\`                                                                                                                        | From which server the images of a map come. Without it, a map is a list of its places.                                                                                                                                                                       |
| `inspector`       | `bool`                         | Whether to show a button that opens the events, the tools and the state of the agent. Leave it out where others use the chat. | `False`                                                                                                                                                                                                                                                      |
| `theme`           | \`Theme                        | None\`                                                                                                                        | Colours, fonts and corners of the chat.                                                                                                                                                                                                                      |
| `brand`           | \`Brand                        | None\`                                                                                                                        | Logo and pictures of the speakers.                                                                                                                                                                                                                           |
| `voice`           | \`Voice                        | None\`                                                                                                                        | Lets the user speak a message, or hear an answer. Without it, neither.                                                                                                                                                                                       |
| `parts`           | \`Parts                        | None\`                                                                                                                        | Functions of the session that draw a part of the chat with NiceGUI elements: title, welcome or footer.                                                                                                                                                       |
| `keep_running`    | \`float                        | None\`                                                                                                                        | How many seconds the agent works on when no page shows its conversation. None sets no limit, and with 0 a run ends with its page.                                                                                                                            |
| `times`           | `bool`                         | Whether each message shows when it was written.                                                                               | `False`                                                                                                                                                                                                                                                      |
| `notices`         | `bool`                         | Whether the browser says that an answer is ready, or that the agent asks, while the user looks at another window.             | `True`                                                                                                                                                                                                                                                       |
| `host`            | `str`                          | Address to listen on. The default is reached from this computer only.                                                         | `'127.0.0.1'`                                                                                                                                                                                                                                                |
| `port`            | `int`                          | Port to listen on.                                                                                                            | `8080`                                                                                                                                                                                                                                                       |
| `show`            | `bool`                         | Whether to open the chat in a browser.                                                                                        | `True`                                                                                                                                                                                                                                                       |

Raises:

| Type         | Description                                                                                  |
| ------------ | -------------------------------------------------------------------------------------------- |
| `ValueError` | conversations comes without user, and host is not this computer, or keep_running is below 0. |

## ag_ui_kit.web.chat

```python
chat(
    agent,
    *,
    title=None,
    cards=None,
    components=None,
    tools=(),
    suggestions=(),
    context=None,
    actions=None,
    state=None,
    headers=None,
    settings=None,
    forwarded_props=None,
    labels=None,
    message_actions=None,
    on_rating=None,
    on_error=None,
    on_usage=None,
    show_usage=False,
    conversations=None,
    user="",
    attachments=None,
    commands=(),
    a2ui=None,
    apps=None,
    media=None,
    inspector=False,
    theme=None,
    brand=None,
    voice=None,
    parts=None,
    keep_running=KEEP_RUNNING,
    times=False,
    notices=True,
    layout="inline",
    is_open=False,
)
```

Put a chat with an agent into the current place of a NiceGUI page.

The chat fills the height of the element around it, which needs a height of its own. With `user`, a reload of the page keeps the conversation, and the agent works on meanwhile. Without it, nobody can tell who opens the next page, so the conversation ends with this one.

Example

```python
@ui.page("/")
def page():
    with ui.column().classes("w-full h-screen"):
        web.chat("http://127.0.0.1:8000/")
```

Parameters:

| Name              | Type                           | Description                                                                                                                                                                                             | Default                                                                                                                                                                                                                                                      |
| ----------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `agent`           | \`str                          | Agent                                                                                                                                                                                                   | Agents\`                                                                                                                                                                                                                                                     |
| `title`           | \`str                          | None\`                                                                                                                                                                                                  | Title of the chat. Without it, the name the agent gives.                                                                                                                                                                                                     |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                                                                                                  | Functions that turn a result, a state or an activity into a card.                                                                                                                                                                                            |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                                                                                                  | Functions that draw NiceGUI elements in place of a card.                                                                                                                                                                                                     |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                                                                                                     | `()`                                                                                                                                                                                                                                                         |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run. The chat does not wait for an async one.                                                                              | `()`                                                                                                                                                                                                                                                         |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                                                                                                  | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                                                                                                                  |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                                                                                                  | Functions of an interaction and the session, by the id of the button that starts them.                                                                                                                                                                       |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                                                                                          | `None`                                                                                                                                                                                                                                                       |
| `headers`         | \`SessionHeaders               | None\`                                                                                                                                                                                                  | Headers for every request to an address, such as an authorization, or a function of the session that returns them, sync or async. It is called before each request, so each user can have a token of their own. With several agents, each address gets them. |
| `settings`        | \`Card                         | None\`                                                                                                                                                                                                  | A card of lists and boxes, such as one for the model, that a button beside the message box opens. The agent gets the values with each run, in forwarded_props by the id of the box.                                                                          |
| `forwarded_props` | \`Mapping[str, Any]            | None\`                                                                                                                                                                                                  | Values that the agent gets with each run, in the field of AG-UI with this name. The user does not see them.                                                                                                                                                  |
| `labels`          | \`Labels                       | None\`                                                                                                                                                                                                  | The texts of the interface, for another language.                                                                                                                                                                                                            |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                                                                                                  | Functions of an answer and the session, by the label of the button that each answer shows for them.                                                                                                                                                          |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                                                                                                  | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                                                                                                                       |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                                                                                                  | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                                                                                                             |
| `on_usage`        | \`UsageHandler                 | None\`                                                                                                                                                                                                  | Takes the tokens of each run that the agent reports, with the session, for example to count them for each user.                                                                                                                                              |
| `show_usage`      | `bool`                         | Whether a line below each answer says how many tokens it took.                                                                                                                                          | `False`                                                                                                                                                                                                                                                      |
| `conversations`   | \`Store                        | None\`                                                                                                                                                                                                  | Where to keep the conversations, which the chat lists. Without it, nothing is kept.                                                                                                                                                                          |
| `user`            | `str`                          | The user of this page, who sees no conversations of others. conversations needs it.                                                                                                                     | `''`                                                                                                                                                                                                                                                         |
| `attachments`     | \`Attachments                  | None\`                                                                                                                                                                                                  | Which files the user may send, by a button, by dropping or by pasting. Without it, none.                                                                                                                                                                     |
| `commands`        | `Iterable[Command]`            | What the user can start with a slash in the message box.                                                                                                                                                | `()`                                                                                                                                                                                                                                                         |
| `a2ui`            | \`A2UI                         | None\`                                                                                                                                                                                                  | Lets the agent draw interfaces such as forms and tables. Without it, it cannot.                                                                                                                                                                              |
| `apps`            | \`Apps                         | None\`                                                                                                                                                                                                  | Shows pages of the agent, which are MCP Apps or HTML, in a frame that keeps them apart. Without it, their text.                                                                                                                                              |
| `media`           | \`Media                        | None\`                                                                                                                                                                                                  | From which server the images of a map come. Without it, a map is a list of its places.                                                                                                                                                                       |
| `inspector`       | `bool`                         | Whether to show a button that opens the events, the tools and the state of the agent. Leave it out where others use the chat.                                                                           | `False`                                                                                                                                                                                                                                                      |
| `theme`           | \`Theme                        | None\`                                                                                                                                                                                                  | Colours, fonts and corners of the chat.                                                                                                                                                                                                                      |
| `brand`           | \`Brand                        | None\`                                                                                                                                                                                                  | Logo and pictures of the speakers.                                                                                                                                                                                                                           |
| `voice`           | \`Voice                        | None\`                                                                                                                                                                                                  | Lets the user speak a message, or hear an answer. Without it, neither.                                                                                                                                                                                       |
| `parts`           | \`Parts                        | None\`                                                                                                                                                                                                  | Functions of the session that draw a part of the chat with NiceGUI elements: title, welcome or footer.                                                                                                                                                       |
| `keep_running`    | \`float                        | None\`                                                                                                                                                                                                  | How many seconds the agent works on when no page shows its conversation, for a chat with user. None sets no limit, and with 0 a run ends with its page.                                                                                                      |
| `times`           | `bool`                         | Whether each message shows when it was written.                                                                                                                                                         | `False`                                                                                                                                                                                                                                                      |
| `notices`         | `bool`                         | Whether the browser says that an answer is ready, or that the agent asks, while the user looks at another window.                                                                                       | `True`                                                                                                                                                                                                                                                       |
| `layout`          | `Layout`                       | inline for the current place, sidebar for a panel at the side of the window, or popup for a window above a button in the corner. The button opens both, and they cover the page without a change to it. | `'inline'`                                                                                                                                                                                                                                                   |
| `is_open`         | `bool`                         | Whether a sidebar or a popup is open from the start.                                                                                                                                                    | `False`                                                                                                                                                                                                                                                      |

Returns:

| Type          | Description                                                                    |
| ------------- | ------------------------------------------------------------------------------ |
| `ChatSession` | The conversation, for example to send a message from another part of the page. |

Raises:

| Type         | Description                                                                      |
| ------------ | -------------------------------------------------------------------------------- |
| `ValueError` | conversations comes without user, layout is unknown, or keep_running is below 0. |

## ag_ui_kit.web.Theme

```python
Theme(
    *,
    light=Colors(),
    dark=Colors(),
    mode="system",
    font=None,
    mono_font=None,
    radius=None,
    css=None,
)
```

The colours, fonts and corners of a chat. Every value is optional.

A theme changes the chat only, and not the page around it.

Example

```python
theme = web.Theme(light=web.Colors(primary="#0f766e"), radius=4)
web.run("http://127.0.0.1:8000/", theme=theme)
```

### css

```python
css = None
```

A stylesheet, as the path of a file or as text. Its styles are stronger than the styles of the chat.

### dark

```python
dark = field(default_factory=Colors)
```

The colours of the dark mode. Without them, it takes the primary, success, warning and danger colours of the light mode, in a shade that can be read on a dark ground.

### font

```python
font = None
```

The font of the text, as CSS writes it, such as `"Inter, sans-serif"`. The page has to load it. Without it, the chat has the font of the user's system.

### light

```python
light = field(default_factory=Colors)
```

The colours of the light mode.

### mode

```python
mode = 'system'
```

With `system`, the page of `web.run` follows the system of the user, and `web.chat` the page around it.

### mono_font

```python
mono_font = None
```

The font of code.

### radius

```python
radius = None
```

The radius of a card's corners in pixels, from 0 to 24. The other corners follow it.

### classes

```python
classes()
```

Return the CSS classes of the element around a chat.

### colors

```python
colors(mode)
```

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

### variables

```python
variables()
```

Write the theme as CSS variables for the element around a chat.

Returns:

| Type             | Description                                       |
| ---------------- | ------------------------------------------------- |
| `dict[str, str]` | The variables that differ from chat.css, by name. |

## ag_ui_kit.web.Colors

```python
Colors(
    *,
    primary=None,
    page=None,
    surface=None,
    quiet=None,
    text=None,
    muted=None,
    border=None,
    control=None,
    success=None,
    warning=None,
    danger=None,
)
```

The colours of a chat by their role, each as `#rrggbb`. One left out keeps its default.

### border

```python
border = None
```

The border of a card and the lines of a table.

### control

```python
control = None
```

The border of a list and of a box in a card. A button and the message box have it in a lighter shade.

### danger

```python
danger = None
```

An error, a failed tool call and a button that destroys something.

### muted

```python
muted = None
```

Secondary text: tool calls, labels and the header of a table.

### page

```python
page = None
```

The background of the page of `web.run`. With `web.chat`, the chat has none.

### primary

```python
primary = None
```

The main button, the ring around what has the focus, and links.

### quiet

```python
quiet = None
```

The ground of the user's messages and of code.

### success

```python
success = None
```

What went well, such as an approval.

### surface

```python
surface = None
```

The ground of a card and of the message box.

### text

```python
text = None
```

The text.

### warning

```python
warning = None
```

What waits for the user.

### given

```python
given()
```

Return the colours that are set, by role.

## ag_ui_kit.web.Brand

```python
Brand(
    *,
    logo="ag-ui-kit",
    logo_dark=None,
    icon="ag-ui-kit",
    assistant=None,
    user=None,
)
```

The logo of an application and the pictures of the speakers. Every value is optional.

A picture is the path of a file on the server, or an address that starts with https://, http:// or data:image/. Only the named file is served, never its folder. The logo and the icon are those of ag-ui-kit until they are set, and None shows none.

Example

```python
brand = web.Brand(logo="logo.svg", assistant="SA")
web.run("http://127.0.0.1:8000/", title="Shop Assistant", brand=brand)
```

### assistant

```python
assistant = None
```

What stands beside the answers: a picture, or up to three letters.

### icon

```python
icon = 'ag-ui-kit'
```

The icon of the browser tab, for `web.run`: a picture, an emoji or up to three letters.

### logo

```python
logo = 'ag-ui-kit'
```

The picture before the title, and above the greeting of an empty chat.

### logo_dark

```python
logo_dark = None
```

The logo in dark mode, when the first one cannot be seen on a dark ground.

### user

```python
user = None
```

What stands beside the user's messages: a picture, or up to three letters.

### classes

```python
classes()
```

Return the CSS classes that make room for the pictures of the speakers.

### variables

```python
variables()
```

Write the pictures of the speakers as CSS variables for the element of a chat.

Returns:

| Type             | Description             |
| ---------------- | ----------------------- |
| `dict[str, str]` | The variables, by name. |

## ag_ui_kit.web.Voice

```python
Voice(
    *,
    transcribe=None,
    read_aloud=False,
    language="",
    max_seconds=120,
)
```

Lets the user speak a message, and hear an answer.

The recording goes to the server of the application and there to `transcribe`, and to nobody else. An answer is read by a voice of the user's device, so its text goes nowhere.

Example

```python
async def transcribe(recording):
    file = (recording.file_name, recording.data)
    answer = await client.audio.transcriptions.create(model=MODEL, file=file)
    return answer.text


web.run("http://127.0.0.1:8000/", voice=web.Voice(transcribe=transcribe))
```

### language

```python
language = ''
```

The language of the answers, such as `de-DE`. Without it, that of the browser.

### max_seconds

```python
max_seconds = 120
```

After how many seconds a recording ends by itself.

### read_aloud

```python
read_aloud = False
```

Whether each answer has a button that reads it aloud.

### transcribe

```python
transcribe = None
```

Turns a recording into text, which the user can correct before sending it. Without it, there is no microphone.

## ag_ui_kit.web.Recording

```python
Recording(*, data, media_type)
```

What the user said, as the browser recorded it.

### data

```python
data = field(repr=False)
```

The sound.

### file_name

```python
file_name
```

A name with the right ending, which many services need.

### media_type

```python
media_type
```

`audio/webm`, `audio/mp4` or `audio/ogg`, as the browser likes it.

## ag_ui_kit.web.WebChannel

```python
WebChannel(
    components=None,
    *,
    on_interaction=None,
    on_status=None,
    labels=None,
    draw_actions=None,
    on_retry=None,
    tool_groups=None,
    on_edit=None,
    on_branch=None,
    times=False,
    draw_page=None,
    show_page=None,
    close_page=None,
    media=None,
)
```

Bases: `Channel`

Draws the items of a chat into the current place of a NiceGUI page.

Prepare the channel. `start` draws it.

Parameters:

| Name             | Type                                      | Description                                     | Default                                                                                                                      |
| ---------------- | ----------------------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `components`     | \`ComponentRegistry                       | None\`                                          | Functions that draw NiceGUI elements in place of a card.                                                                     |
| `on_interaction` | \`Callable\[[Interaction], Any\]          | None\`                                          | Called with each click and choice of the user. When it returns False, a list goes back to the choice it had before.          |
| `on_status`      | \`Callable\[\[Status, list[str]\], None\] | None\`                                          | Called with the status of the chat and the messages to offer.                                                                |
| `labels`         | \`Labels                                  | None\`                                          | The texts of the interface.                                                                                                  |
| `draw_actions`   | \`Callable\[[MessageItem], None\]         | None\`                                          | Draws the buttons below a complete answer.                                                                                   |
| `on_retry`       | \`Callable\[[], Any\]                     | None\`                                          | Called when the user wants a broken run to start again.                                                                      |
| `tool_groups`    | \`Callable\[[], list[ToolGroup]\]         | None\`                                          | Returns the tool calls that are shown as one line.                                                                           |
| `on_edit`        | \`Callable\[[MessageItem, str], Any\]     | None\`                                          | Called with a message of the user and its new text. When it returns a task, the box sends nothing more until that has ended. |
| `on_branch`      | \`Callable\[[MessageItem], Any\]          | None\`                                          | Called with a message of the user to go on from in a new conversation. Without it, no button offers that.                    |
| `times`          | `bool`                                    | Whether each message shows when it was written. | `False`                                                                                                                      |
| `draw_page`      | \`Callable\[[ActivityItem], bool\]        | None\`                                          | Draws a page of the agent, and returns False for another activity. Without it, a card shows the text beside the page.        |
| `show_page`      | \`Callable\[[str], None\]                 | None\`                                          | Called with the id of an item with a page, when the item changed.                                                            |
| `close_page`     | \`Callable\[[str], Awaitable[None]\]      | None\`                                          | Called with the id of an item before its page is removed.                                                                    |
| `media`          | \`Media                                   | None\`                                          | From which server the images of a map come.                                                                                  |

### decode_interaction

```python
decode_interaction(payload)
```

Read a click or a choice on a card.

Parameters:

| Name      | Type      | Description                         | Default    |
| --------- | --------- | ----------------------------------- | ---------- |
| `payload` | `_Action` | The action, as the card reports it. | *required* |

Returns:

| Type          | Description      |
| ------------- | ---------------- |
| `Interaction` | The interaction. |

### delete

```python
delete(ref)
```

Remove an item from the page.

Parameters:

| Name  | Type    | Description           | Default    |
| ----- | ------- | --------------------- | ---------- |
| `ref` | `_View` | The view of the item. | *required* |

### post

```python
post(item)
```

Add an item at the end of the list.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `item` | `Item` | The item.   | *required* |

Returns:

| Type    | Description           |
| ------- | --------------------- |
| `_View` | The view of the item. |

### render

```python
render(card)
```

Draw a card at the current place of the page, without passing clicks on.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Type   | Description          |
| ------ | -------------------- |
| `card` | The NiceGUI element. |

### set_status

```python
set_status(status, suggestions)
```

Pass the status on to the page around the list.

Parameters:

| Name          | Type        | Description                | Default    |
| ------------- | ----------- | -------------------------- | ---------- |
| `status`      | `Status`    | The status of the session. | *required* |
| `suggestions` | `list[str]` | The messages to offer.     | *required* |

### start

```python
start()
```

Draw the empty list of items at the current place of the page.

### stop

```python
stop()
```

Let go of the page. Its elements go with the page.

### stream

```python
stream(ref, item, delta)
```

Show the text of a message or of reasoning up to now, or a moment later.

Parameters:

| Name    | Type          | Description                                  | Default                       |
| ------- | ------------- | -------------------------------------------- | ----------------------------- |
| `ref`   | `_View`       | The view of the item.                        | *required*                    |
| `item`  | \`MessageItem | ReasoningItem\`                              | The message or the reasoning. |
| `delta` | `str`         | The new piece, which the text holds already. | *required*                    |

### update

```python
update(ref, item)
```

Draw an item again, if something visible changed.

Parameters:

| Name   | Type    | Description            | Default    |
| ------ | ------- | ---------------------- | ---------- |
| `ref`  | `_View` | The view of the item.  | *required* |
| `item` | `Item`  | The item as it is now. | *required* |

## ag_ui_kit.web.draw_card

```python
draw_card(
    card,
    on_action=None,
    *,
    no_rows=None,
    labels=None,
    components=None,
    media=None,
)
```

Draw a card at the current place of the page.

Parameters:

| Name         | Type                | Description | Default                                                                             |
| ------------ | ------------------- | ----------- | ----------------------------------------------------------------------------------- |
| `card`       | `Card`              | The card.   | *required*                                                                          |
| `on_action`  | \`OnAction          | None\`      | Called when the user clicks a button, or makes a choice in a card without a button. |
| `no_rows`    | \`str               | None\`      | What an empty table or chart says. Without it, the text of labels.                  |
| `labels`     | \`Labels            | None\`      | The texts of the interface, for another language.                                   |
| `components` | \`ComponentRegistry | None\`      | Functions that draw custom widgets.                                                 |
| `media`      | \`Media             | None\`      | From which server the images of a map come.                                         |

Returns:

| Type   | Description                              |
| ------ | ---------------------------------------- |
| `card` | The NiceGUI element that holds the card. |

## ag_ui_kit.web.draw_logo

```python
draw_logo(brand=None)
```

Draw the logo of a brand at the current place of a NiceGUI page.

Parameters:

| Name    | Type    | Description | Default                                       |
| ------- | ------- | ----------- | --------------------------------------------- |
| `brand` | \`Brand | None\`      | The brand. Without it, the icon of ag-ui-kit. |

## ag_ui_kit.web.draw_mode_button

```python
draw_mode_button(labels=None)
```

Draw a button that switches the page between light and dark.

The page follows the system of the user until the first click. The browser keeps the choice for a year, for every page of the same server. `web.run` draws the button itself.

Parameters:

| Name     | Type     | Description | Default                                                        |
| -------- | -------- | ----------- | -------------------------------------------------------------- |
| `labels` | \`Labels | None\`      | The texts of the chat. switch_theme is the name of the button. |

Example

```python
with ui.header():
    web.draw_mode_button()
web.chat("http://127.0.0.1:8000/", layout="popup")
```

## ag_ui_kit.web.favicon

```python
favicon(brand=None)
```

Return the icon of the browser tab for a page of your own, such as one with `web.chat`.

`web.run` sets the icon itself.

Parameters:

| Name    | Type    | Description | Default                                                                  |
| ------- | ------- | ----------- | ------------------------------------------------------------------------ |
| `brand` | \`Brand | None\`      | The signs of the application. Without it, the icon is that of ag-ui-kit. |

Returns:

| Type  | Description |
| ----- | ----------- |
| \`str | Path\`      |

Example

```python
ui.run(favicon=web.favicon())
```

______________________________________________________________________

## Terminal

The module `ag_ui_kit.terminal`, which needs the extra `terminal`.

## ag_ui_kit.terminal.run

```python
run(
    agent,
    *,
    title=None,
    cards=None,
    components=None,
    tools=(),
    suggestions=(),
    context=None,
    actions=None,
    state=None,
    headers=None,
    settings=None,
    forwarded_props=None,
    labels=None,
    message_actions=None,
    on_rating=None,
    on_error=None,
    on_usage=None,
    show_usage=False,
    conversations=None,
    user="",
    attachments=None,
    commands=(),
    a2ui=None,
    apps=None,
    media=None,
    inspector=False,
    theme=None,
    parts=None,
    times=False,
    notices=True,
)
```

Open a chat with an agent in the terminal, until the user quits.

Parameters:

| Name              | Type                           | Description                                                                                                                                   | Default                                                                                                                                                             |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent                                                                                                                                         | Agents\`                                                                                                                                                            |
| `title`           | \`str                          | None\`                                                                                                                                        | Title of the chat. Without it, the name the agent gives.                                                                                                            |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                                        | Functions that turn a result, a state or an activity into a card.                                                                                                   |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                                        | Functions that return a Textual widget in place of a card.                                                                                                          |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                                           | `()`                                                                                                                                                                |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run.                                                             | `()`                                                                                                                                                                |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                                        | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                         |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                                        | Functions of an interaction and the session, by the id of the button that starts them.                                                                              |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                                | `None`                                                                                                                                                              |
| `headers`         | \`SessionHeaders               | None\`                                                                                                                                        | Headers for every request to an address, such as an authorization, or a function of the session that returns them, sync or async. It is called before each request. |
| `settings`        | \`Card                         | None\`                                                                                                                                        | A card of lists and boxes, such as one for the model, that F5 opens. The agent gets the values with each run, in forwarded_props by the id of the box.              |
| `forwarded_props` | \`Mapping[str, Any]            | None\`                                                                                                                                        | Values that the agent gets with each run, in the field of AG-UI with this name.                                                                                     |
| `labels`          | \`Labels                       | None\`                                                                                                                                        | The texts of the interface, for another language.                                                                                                                   |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                                        | Functions of an answer and the session, by their label in the footer. The keys 1 to 9 start them.                                                                   |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                                        | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                              |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                                        | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                    |
| `on_usage`        | \`UsageHandler                 | None\`                                                                                                                                        | Takes the tokens of each run that the agent reports, with the session, for example to count them for each user.                                                     |
| `show_usage`      | `bool`                         | Whether a line below each answer says how many tokens it took.                                                                                | `False`                                                                                                                                                             |
| `conversations`   | \`Store                        | None\`                                                                                                                                        | Where to keep the conversation and the earlier ones, which Ctrl+L lists. Without it, nothing is kept.                                                               |
| `user`            | `str`                          | Whose conversations these are. The chat shows no others.                                                                                      | `''`                                                                                                                                                                |
| `attachments`     | \`Attachments                  | None\`                                                                                                                                        | Which files the user may send. Without it, none.                                                                                                                    |
| `commands`        | `Iterable[Command]`            | What the user can start with a slash in the message box.                                                                                      | `()`                                                                                                                                                                |
| `a2ui`            | \`A2UI                         | None\`                                                                                                                                        | Lets the agent draw interfaces such as forms and tables. Without it, it cannot.                                                                                     |
| `apps`            | \`Apps                         | None\`                                                                                                                                        | Allows pages of the agent, which are MCP Apps or HTML. The terminal shows their text and never opens them.                                                          |
| `media`           | \`Media                        | None\`                                                                                                                                        | From which servers the terminal draws pictures, where it can. Without it, it shows their title and address.                                                         |
| `inspector`       | `bool`                         | Whether F12 opens the events, the tools and the state of the agent. Leave it out where others use the chat.                                   | `False`                                                                                                                                                             |
| `theme`           | \`Theme                        | Sequence[Theme]                                                                                                                               | None\`                                                                                                                                                              |
| `parts`           | \`Parts                        | None\`                                                                                                                                        | Functions of the session that return a Textual widget for a part of the chat: title, welcome or footer.                                                             |
| `times`           | `bool`                         | Whether each message shows when it was written.                                                                                               | `False`                                                                                                                                                             |
| `notices`         | `bool`                         | Whether the terminal rings and marks the title of its window when an answer is ready, or the agent asks, while the user looks at another one. | `True`                                                                                                                                                              |

Raises:

| Type         | Description                                                                                                                                                          |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TypeError`  | theme is not a theme.                                                                                                                                                |
| `ValueError` | theme holds a value that is not a colour, or two themes that are not a dark and a light one. parts has an unknown name, or there are more than nine message_actions. |

## ag_ui_kit.terminal.ChatApp

```python
ChatApp(
    agent,
    *,
    title=None,
    cards=None,
    components=None,
    tools=(),
    suggestions=(),
    context=None,
    actions=None,
    state=None,
    headers=None,
    settings=None,
    forwarded_props=None,
    labels=None,
    message_actions=None,
    on_rating=None,
    on_error=None,
    on_usage=None,
    show_usage=False,
    conversations=None,
    user="",
    attachments=None,
    commands=(),
    a2ui=None,
    apps=None,
    media=None,
    inspector=False,
    theme=None,
    parts=None,
    times=False,
    notices=True,
)
```

Bases: `App[None]`

A chat in the terminal.

Prepare the chat. `run` of the app opens it.

Parameters:

| Name              | Type                           | Description                                                                                                                                   | Default                                                                                                                                                             |
| ----------------- | ------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent`           | \`str                          | Agent                                                                                                                                         | Agents\`                                                                                                                                                            |
| `title`           | \`str                          | None\`                                                                                                                                        | Title of the chat. Without it, the name the agent gives.                                                                                                            |
| `cards`           | \`ComponentRegistry            | None\`                                                                                                                                        | Functions that turn a result, a state or an activity into a card.                                                                                                   |
| `components`      | \`ComponentRegistry            | None\`                                                                                                                                        | Functions that return a Textual widget in place of a card.                                                                                                          |
| `tools`           | `Iterable[FrontendTool]`       | Front-end tools the agent may call.                                                                                                           | `()`                                                                                                                                                                |
| `suggestions`     | `Suggestions`                  | Messages to offer, or a function of the session that returns them after each run.                                                             | `()`                                                                                                                                                                |
| `context`         | \`Mapping[str, Any]            | None\`                                                                                                                                        | What the agent should know, as a description and a value, or a function that returns the value at each run.                                                         |
| `actions`         | \`Mapping[str, ActionHandler]  | None\`                                                                                                                                        | Functions of an interaction and the session, by the id of the button that starts them.                                                                              |
| `state`           | `Any`                          | The shared state the conversation starts from.                                                                                                | `None`                                                                                                                                                              |
| `headers`         | \`SessionHeaders               | None\`                                                                                                                                        | Headers for every request to an address, such as an authorization, or a function of the session that returns them, sync or async. It is called before each request. |
| `settings`        | \`Card                         | None\`                                                                                                                                        | A card of lists and boxes, such as one for the model, that F5 opens. The agent gets the values with each run, in forwarded_props by the id of the box.              |
| `forwarded_props` | \`Mapping[str, Any]            | None\`                                                                                                                                        | Values that the agent gets with each run, in the field of AG-UI with this name.                                                                                     |
| `labels`          | \`Labels                       | None\`                                                                                                                                        | The texts of the interface, for another language.                                                                                                                   |
| `message_actions` | \`Mapping[str, MessageHandler] | None\`                                                                                                                                        | Functions of an answer and the session, by their label in the footer. The keys 1 to 9 start them.                                                                   |
| `on_rating`       | \`MessageHandler               | None\`                                                                                                                                        | Takes an answer that the user rated good or bad, with the session. Without it, no rating is asked for.                                                              |
| `on_error`        | \`ErrorHandler                 | None\`                                                                                                                                        | Takes each error of a run, a front-end tool or a card, for example to report it.                                                                                    |
| `on_usage`        | \`UsageHandler                 | None\`                                                                                                                                        | Takes the tokens of each run that the agent reports, with the session, for example to count them for each user.                                                     |
| `show_usage`      | `bool`                         | Whether a line below each answer says how many tokens it took.                                                                                | `False`                                                                                                                                                             |
| `conversations`   | \`Store                        | None\`                                                                                                                                        | Where to keep the conversation and the earlier ones, which Ctrl+L lists. Without it, nothing is kept.                                                               |
| `user`            | `str`                          | Whose conversations these are. The chat shows no others.                                                                                      | `''`                                                                                                                                                                |
| `attachments`     | \`Attachments                  | None\`                                                                                                                                        | Which files the user may send. Without it, none.                                                                                                                    |
| `commands`        | `Iterable[Command]`            | What the user can start with a slash in the message box.                                                                                      | `()`                                                                                                                                                                |
| `a2ui`            | \`A2UI                         | None\`                                                                                                                                        | Lets the agent draw interfaces such as forms and tables. Without it, it cannot.                                                                                     |
| `apps`            | \`Apps                         | None\`                                                                                                                                        | Allows pages of the agent, which are MCP Apps or HTML. The terminal shows their text and never opens them.                                                          |
| `media`           | \`Media                        | None\`                                                                                                                                        | From which servers the terminal draws pictures, where it can. Without it, it shows their title and address.                                                         |
| `inspector`       | `bool`                         | Whether F12 opens the events, the tools and the state of the agent. Leave it out where others use the chat.                                   | `False`                                                                                                                                                             |
| `theme`           | \`Theme                        | Sequence[Theme]                                                                                                                               | None\`                                                                                                                                                              |
| `parts`           | \`Parts                        | None\`                                                                                                                                        | Functions of the session that return a Textual widget for a part of the chat: title, welcome or footer.                                                             |
| `times`           | `bool`                         | Whether each message shows when it was written.                                                                                               | `False`                                                                                                                                                             |
| `notices`         | `bool`                         | Whether the terminal rings and marks the title of its window when an answer is ready, or the agent asks, while the user looks at another one. | `True`                                                                                                                                                              |

Raises:

| Type         | Description                                                                                                                                                          |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `TypeError`  | theme is not a theme.                                                                                                                                                |
| `ValueError` | theme holds a value that is not a colour, or two themes that are not a dark and a light one. parts has an unknown name, or there are more than nine message_actions. |

### labels

```python
labels = self.session.labels
```

The texts of the interface.

### action_add_files

```python
action_add_files()
```

Open the line for the path of a file.

### action_focus_next

```python
action_focus_next()
```

Go to the next control. The first one is in the question that waits.

### action_help_quit

```python
action_help_quit()
```

Say which key quits, because Ctrl+C does not.

### action_newest_message

```python
action_newest_message()
```

Go to the end of the chat, and follow the answer again.

### action_open_editor

```python
action_open_editor()
```

Open the message in the editor of the user.

### action_quit

```python
action_quit()
```

Close the chat, and save what a run has brought so far.

### action_retry

```python
action_retry()
```

Start the run again that ended with an error.

### action_scroll_chat

```python
action_scroll_chat(way)
```

Go one page through the chat.

Parameters:

| Name  | Type                    | Description                                    | Default    |
| ----- | ----------------------- | ---------------------------------------------- | ---------- |
| `way` | `Literal['up', 'down']` | Up to the earlier part, down to the later one. | *required* |

### action_search_messages

```python
action_search_messages()
```

Look for an earlier message, which then stands in the message box.

### action_show_agents

```python
action_show_agents()
```

Show the agents to choose from.

### action_show_conversations

```python
action_show_conversations()
```

Show the conversations that the chat keeps.

### action_show_inspector

```python
action_show_inspector()
```

Show the events, the tools and the state of the agent.

### action_show_settings

```python
action_show_settings()
```

Show the settings of the agent.

### action_stop_run

```python
action_stop_run()
```

Stop the agent's run.

### action_switch_theme

```python
action_switch_theme()
```

Change between the dark and the light theme.

### action_to_answer

```python
action_to_answer()
```

Go to the newest answer, or from an answer to the one before it.

### action_to_message

```python
action_to_message()
```

Go back to the message box.

### action_to_own_message

```python
action_to_own_message()
```

Go to the newest message that the user can change, or to the one before it.

### ask

```python
ask(text)
```

Send a message of the user. The chat shows the answer as it arrives.

Parameters:

| Name   | Type  | Description                                                                                       | Default    |
| ------ | ----- | ------------------------------------------------------------------------------------------------- | ---------- |
| `text` | `str` | The message. While the agent works or waits for an answer, it is not sent, and the chat says why. | *required* |

### check_action

```python
check_action(action, parameters)
```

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

### compose

```python
compose()
```

Lay out the screen.

Yields:

| Name     | Type            | Description                                  |
| -------- | --------------- | -------------------------------------------- |
| `Widget` | `ComposeResult` | The parts of the screen, from top to bottom. |

### on_app_focus

```python
on_app_focus()
```

Take the sign out of the title when the user is back.

### on_event

```python
on_event(event)
```

Pass an event on, but not a second quick Enter that would reach something else.

An Enter often moves the focus, for example from a changed message to the message box, where the second one would send what the user has begun to write. A terminal does not say that a key is held down, so each Enter that is left out starts the time again.

Parameters:

| Name    | Type    | Description | Default    |
| ------- | ------- | ----------- | ---------- |
| `event` | `Event` | The event.  | *required* |

### on_mount

```python
on_mount()
```

Start to draw the chat.

### on_unmount

```python
on_unmount()
```

Stop the run and close the connection to the agent.

### run_async

```python
run_async(*, headless=False, **options)
```

Run the chat until the user leaves it.

Parameters:

| Name        | Type   | Description                         | Default |
| ----------- | ------ | ----------------------------------- | ------- |
| `headless`  | `bool` | Whether to run without a terminal.  | `False` |
| `**options` | `Any`  | The other options of a Textual app. | `{}`    |

## ag_ui_kit.terminal.TerminalChannel

```python
TerminalChannel(
    session, components=None, *, welcome=None, times=False
)
```

Bases: `Channel`

Draws a chat in a Textual app. The app mounts `view` and passes its clicks on.

Prepare the view of a chat.

Parameters:

| Name         | Type                     | Description                                     | Default                                                    |
| ------------ | ------------------------ | ----------------------------------------------- | ---------------------------------------------------------- |
| `session`    | `ChatSession`            | The chat to draw.                               | *required*                                                 |
| `components` | \`ComponentRegistry      | None\`                                          | Functions that return a Textual widget in place of a card. |
| `welcome`    | \`Callable\[[], Widget\] | None\`                                          | Draws what an empty chat shows, in place of the greeting.  |
| `times`      | `bool`                   | Whether each message shows when it was written. | `False`                                                    |

### decode_interaction

```python
decode_interaction(payload)
```

Turn a click on a card's button, or a choice in a card without one, into an interaction.

Parameters:

| Name      | Type      | Description | Default                                                 |
| --------- | --------- | ----------- | ------------------------------------------------------- |
| `payload` | \`Pressed | Given\`     | Textual's message for the click, or the one of the box. |

Returns:

| Name          | Type          | Description                                                                                    |
| ------------- | ------------- | ---------------------------------------------------------------------------------------------- |
| `Interaction` | `Interaction` | The item, the button or the list with its value, and the values of the card's lists and boxes. |

### delete

```python
delete(ref)
```

Remove an item.

Parameters:

| Name  | Type       | Description         | Default    |
| ----- | ---------- | ------------------- | ---------- |
| `ref` | `ItemView` | What post returned. | *required* |

### post

```python
post(item)
```

Add an item at the end of the chat.

Parameters:

| Name   | Type   | Description   | Default    |
| ------ | ------ | ------------- | ---------- |
| `item` | `Item` | The new item. | *required* |

Returns:

| Name       | Type       | Description                      |
| ---------- | ---------- | -------------------------------- |
| `ItemView` | `ItemView` | The reference for later changes. |

### render

```python
render(card)
```

Draw a card.

Parameters:

| Name   | Type   | Description | Default    |
| ------ | ------ | ----------- | ---------- |
| `card` | `Card` | The card.   | *required* |

Returns:

| Name     | Type     | Description                             |
| -------- | -------- | --------------------------------------- |
| `Widget` | `Widget` | One Textual widget that holds the card. |

### set_status

```python
set_status(status, suggestions)
```

Tell the app what the chat does now.

Parameters:

| Name          | Type            | Description               | Default    |
| ------------- | --------------- | ------------------------- | ---------- |
| `status`      | `Status`        | idle, running or waiting. | *required* |
| `suggestions` | `Sequence[str]` | The messages to offer.    | *required* |

### start

```python
start()
```

Keep the newest item in sight. The view must be mounted.

### stop

```python
stop()
```

End the open text streams.

### stream

```python
stream(ref, item, delta)
```

Add streamed text to a message or to reasoning.

Parameters:

| Name    | Type          | Description         | Default                               |
| ------- | ------------- | ------------------- | ------------------------------------- |
| `ref`   | `ItemView`    | What post returned. | *required*                            |
| `item`  | \`MessageItem | ReasoningItem\`     | The item, with the whole text so far. |
| `delta` | `str`         | The new text.       | *required*                            |

### update

```python
update(ref, item)
```

Draw a changed item in its place.

Parameters:

| Name   | Type       | Description            | Default    |
| ------ | ---------- | ---------------------- | ---------- |
| `ref`  | `ItemView` | What post returned.    | *required* |
| `item` | `Item`     | The item as it is now. | *required* |

## ag_ui_kit.terminal.draw_card

```python
draw_card(
    card,
    labels=None,
    *,
    components=None,
    media=None,
    before=None,
)
```

Draw a card.

Parameters:

| Name         | Type                | Description | Default                                                |
| ------------ | ------------------- | ----------- | ------------------------------------------------------ |
| `card`       | `Card`              | The card.   | *required*                                             |
| `labels`     | \`Labels            | None\`      | The texts of the interface, for another language.      |
| `components` | \`ComponentRegistry | None\`      | Functions that draw custom widgets.                    |
| `media`      | \`Media             | None\`      | From which servers pictures are loaded.                |
| `before`     | \`Kept              | None\`      | What keep_card read from the last drawing of the card. |

Returns:

| Name     | Type     | Description                           |
| -------- | -------- | ------------------------------------- |
| `Widget` | `Widget` | One widget that holds the drawn card. |

______________________________________________________________________

## Scripted Agents

`ScriptedAgent` plays an agent without a model, and the module `ag_ui_kit.client.scripted` holds its steps. [Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/test-an-interface/index.md) shows both.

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

______________________________________________________________________

## Errors

The errors of a running chat, a store and an agent are an `AgUiKitError`. A wrong value of an option raises a `ValueError` or a `TypeError` of Python.

## ag_ui_kit.AgUiKitError

Bases: `Exception`

Base of every error ag-ui-kit raises on purpose.

## ag_ui_kit.AgentError

Bases: `AgUiKitError`

The agent cannot be reached, or it refused the run.

## ag_ui_kit.StreamError

Bases: `AgUiKitError`

The agent's stream breaks a rule of the AG-UI protocol.

## ag_ui_kit.ChatBusyError

Bases: `AgUiKitError`

A message or an answer came while a run was going or an approval was open.

## ag_ui_kit.StoreError

Bases: `AgUiKitError`

The file of conversations cannot be used, or it has no such conversation.

## ag_ui_kit.NotSentError

Bases: `AgUiKitError`

The chat took nothing of what the user entered, so it stays in the message box.

## ag_ui_kit.AttachmentError

Bases: `NotSentError`

A file cannot be sent. The message is a sentence for the user.

## ag_ui_kit.PageError

Bases: `AgUiKitError`

A page of the agent cannot be shown, or it asked for what it may not have.

## ag_ui_kit.MissingExtraError

```python
MissingExtraError(user, extra)
```

Bases: `AgUiKitError`, `ImportError`

A module needs an extra that is not installed.

Write the message that names the install line.

Parameters:

| Name    | Type  | Description                                                        | Default    |
| ------- | ----- | ------------------------------------------------------------------ | ---------- |
| `user`  | `str` | The module or command that needs the extra, such as ag_ui_kit.web. | *required* |
| `extra` | `str` | Name of the extra.                                                 | *required* |
