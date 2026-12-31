# Client Classes

`ChatSession` is a conversation with an agent, without a user interface. The other classes are its options, or what it passes to a function. All of them are imported from `ag_ui_kit`, unless an entry shows another module.

______________________________________________________________________

## Classes and Functions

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

## Errors

Each of these is an `AgUiKitError`. [Errors to Catch](https://jaehyeon.me/ag-ui-kit/latest/reference/api/#errors-to-catch) says when each is raised.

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
