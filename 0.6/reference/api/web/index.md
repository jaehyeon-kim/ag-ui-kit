# Web Functions

The module `ag_ui_kit.web` shows a chat in a NiceGUI page. It needs the extra `web`. [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/index.md) shows how to use it, and [Options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/index.md) lists the arguments of `run` and `chat` by topic.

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
