# Terminal Functions

The module `ag_ui_kit.terminal` shows a chat in a Textual app. It needs the extra `terminal`. [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/index.md) shows how to use it, and [Options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/#terminal-chat) lists the arguments of `run`.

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
