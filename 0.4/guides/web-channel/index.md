# Web Channel

`ag_ui_kit.web` shows a chat in a [NiceGUI](https://nicegui.io/) page. This guide puts the Shop Assistant inside a page of the shop and draws the ways of its orders as a Sankey diagram. It needs the extra `web`.

## Open a Chat

`web.run` serves a page with the chat and opens it in the browser, as [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/#open-it-in-the-browser) shows. Beside the agent, its cards and its tools, it takes these options:

| Option            | Default       | What it does                                                                                                                                                                                  |
| ----------------- | ------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `conversations`   | `None`        | the file that keeps the conversations, as [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md) shows                                                           |
| `user`            | `None`        | a function that names the user, who then sees only their own conversations                                                                                                                    |
| `attachments`     | `None`        | the files that a message may have, as [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/index.md) shows                                                                   |
| `a2ui`            | `None`        | interfaces that the agent draws, as [Interfaces Made by the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md) shows                                               |
| `media`           | `None`        | the server for the images of a [`Map`](https://jaehyeon.me/ag-ui-kit/latest/widgets/media/map/index.md), as `Media(map_tiles=..., map_credit=...)`. Without it, a map is a list of its places |
| `apps`            | `None`        | pages that the agent brings along, as [Pages of the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/index.md) shows                                                            |
| `inspector`       | `False`       | a panel with the events of the agent, as [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/index.md) shows                                                                    |
| `voice`           | `None`        | a microphone, and answers read aloud, as [Speak and Listen](#speak-and-listen) shows                                                                                                          |
| `commands`        | `()`          | commands after a slash, as [Commands and Suggestions](#commands-and-suggestions) shows                                                                                                        |
| `theme`           | `None`        | colours, fonts and corners                                                                                                                                                                    |
| `brand`           | `None`        | logo, icon of the browser tab and pictures of the speakers                                                                                                                                    |
| `parts`           | `None`        | functions that draw the title bar, the welcome or a footer                                                                                                                                    |
| `labels`          | `None`        | the texts of the chat, as [Answers and Texts](#answers-and-texts) shows                                                                                                                       |
| `message_actions` | `None`        | buttons of your own under each answer                                                                                                                                                         |
| `on_rating`       | `None`        | a function that takes the rating of an answer                                                                                                                                                 |
| `on_error`        | `None`        | a function that takes each error                                                                                                                                                              |
| `host`            | `"127.0.0.1"` | the address the page listens on; `"0.0.0.0"` lets other computers open it                                                                                                                     |
| `port`            | `8080`        | the port of the page                                                                                                                                                                          |
| `show`            | `True`        | opens the page in the browser                                                                                                                                                                 |

[Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/index.md) shows `theme`, `brand` and `parts`.

The page has no login. Put it behind one before other computers can open it, because every visitor can use the agent. `ag-ui-kit serve` has a login and starts the same chat without any code of yours, as [Run in Docker](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/#serve-without-docker) shows.

## Draw a Component

A card has [seven charts](https://jaehyeon.me/ag-ui-kit/latest/widgets/charts/index.md) and many other [widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md), which both channels draw. For what none of them shows, such as a Sankey diagram, a function can draw with NiceGUI in place of a card. Register it in a second registry, and pass it as `components`:

```python
components = ComponentRegistry()


@components.tool("follow_orders")
def follow_orders(result):
    """Draw the ways of the orders as a Sankey diagram, where width is an amount."""
    names = dict.fromkeys(way[end] for way in result for end in ("from", "to"))
    ui.echart(
        {
            "title": {"text": "Orders of this week"},
            "tooltip": {},
            "series": [
                {
                    "type": "sankey",
                    "top": 40,
                    "right": 90,
                    "data": [{"name": name} for name in names],
                    "links": [
                        {
                            "source": way["from"],
                            "target": way["to"],
                            "value": way["orders"],
                        }
                        for way in result
                    ],
                    # From few orders to many
                    "color": ["#93c5fd", "#1d4ed8"],
                    "lineStyle": {"color": "source"},
                }
            ],
        }
    )
```

The function draws where the card would be. It returns nothing. The options are those of [ECharts](https://echarts.apache.org/en/option.html#series-sankey). A chart takes the colours of the chat, unless you give it a `theme` of its own.

## Put the Chat in Your Own Page

`web.chat` draws the chat where it is called, inside any NiceGUI page:

```python
@ui.page("/")
def page():
    """Put the chat below a heading of the application."""
    ui.label("Main Street Shop").classes("text-2xl")
    frame = "border border-gray-300 rounded-xl overflow-hidden"
    with ui.column().classes(f"w-full h-[680px] {frame}"):
        web.chat(
            agent,
            title="Shop Assistant",
            components=components,
            suggestions=["What happened to the orders of this week?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
```

It takes the same options as `web.run`, without `host`, `port` and `show`, and `user` is the name itself. The element around it needs a height, which the chat fills. `web.chat` returns the session, so another part of the page can send a message with `session.send`.

With `web.run`, a browser tab keeps its conversation when the page is loaded again. With `web.chat`, the conversation ends with the page, unless [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md) keeps it.

### As a Panel

With `layout`, the chat needs no place on the page. A button in the corner opens it, and Escape or the cross closes it:

| `layout`    | Where the chat opens                                   |
| ----------- | ------------------------------------------------------ |
| `"inline"`  | in its place on the page, which is the default         |
| `"sidebar"` | at the right side of the window, over its full height  |
| `"popup"`   | above the button, and over the whole window on a phone |

A panel covers the page and does not move it. `is_open=True` opens it from the start.

## Serve Several Users

`web.run` gives each browser tab a conversation of its own, but the same options to everyone. When each user has a token of their own, call `web.chat` in a page that knows the user:

```python
@ui.page("/")
def page():
    """Open a chat for the user of this browser."""
    token = app.storage.user.get("token")
    if token is None:
        return RedirectResponse("/login")
    with ui.column().classes("w-full h-screen"):
        web.chat(
            "http://127.0.0.1:8000",
            title="Shop Assistant",
            headers={"Authorization": f"Bearer {token}"},
        )
```

NiceGUI signs the cookie that names the browser with the `storage_secret` of `ui.run`. On a real server, give it a secret of your own that stays the same after a restart, because whoever knows it can write the cookie of another user. [`users.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/web-channel/users.py) reads it from the variable `STORAGE_SECRET`, and its default is only for a first try.

All users share one Python process:

- **Waiting:** a function of yours that needs time, such as a front-end tool that calls another service, has to be `async`. Otherwise every chat stops until it returns.
- **Memory:** `web.run` keeps the conversation of a closed tab for 30 days, in memory. To keep it for a shorter time, set `app.storage.max_tab_storage_age` of NiceGUI to a number of seconds before `web.run`.

## Answers and Texts

Under each answer stand the buttons Copy and Answer again. Answer again takes the old answer away and starts a new run. More buttons and other texts are options, which `terminal.run` takes too:

```python
labels = Labels(
    welcome="Womit kann ich helfen?",
    placeholder="Nachricht schreiben",
    good_answer="Gute Antwort",
    bad_answer="Schlechte Antwort",
    thought_briefly="Kurz nachgedacht",
    tools_used="{count} Werkzeuge benutzt",
    tools={"list_orders": "Bestellungen lesen"},
)


def forward(message, session):
    """Send an answer on. Here it only appears as a note on the page."""
    ui.notify("An das Team gesendet")


def rated(message, session):
    """Keep what the user thinks of an answer: up, down or None."""
    print(message.rating, message.text)


def report(error):
    """Tell the operators of the page about an error."""
    print(f"error: {error}")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Shop",
        labels=labels,
        message_actions={"Weiterleiten": forward},
        on_rating=rated,
        on_error=report,
        suggestions=["Welche Bestellungen sind verspätet?"],
    )
```

- **`labels`** holds every text of the chat, and what you leave out stays English. `tools` names a tool in your words. [`Labels`](https://jaehyeon.me/ag-ui-kit/latest/api/#ag_ui_kit.Labels) lists all texts.
- **`message_actions`** adds a button for each function, which gets the answer and the session.
- **`on_rating`** adds the two buttons that rate an answer. Without it, there are none.
- **`on_error`** gets each error of a run, a front-end tool or a card. The chat shows the error too, and after a failed run the button Try again.

What the agent thinks before it answers is one line, "Thought for 4 seconds". Two or more tool calls in a row, with no card between them, are also one line, "Used 2 tools". A click opens either.

## Change or Queue a Message

The pencil beside a message of the user opens it for a change. The chat says that the messages below it are removed. They go once the user presses Send, and the agent answers again from there. What a tool did in them, such as a cancelled order, is not undone.

The message box stays open while the agent answers. A message sent then stands above the box, and goes out when the answer is complete. Until then, the pencil puts it back into the box, and the cross removes it. After a run that failed or was stopped, the message is not sent and returns to the box.

## Commands and Suggestions

A slash at the start of the message box lists the commands of your application. Each one is a function:

```python
def late(argument, session):
    """Send a question. The text after the name of the command is the argument."""
    return f"Which orders of {argument or 'all shops'} are late?"


async def new(argument, session):
    """Start again. A command that returns nothing sends nothing."""
    await session.new()


commands = [
    Command("late", "Ask for the late orders of a shop", late),
    Command("new", "Start a new conversation", new),
]
```

The arrow keys choose a command, Enter or Tab writes it into the box, and Escape closes the list. Enter after a full name runs it. A text with an unknown name, such as a path, is sent as it is. When a command fails, the chat says which one, what the user typed is back in the box, and `on_error` gets the error.

`suggestions` takes a list, or [a function of the session](https://jaehyeon.me/ag-ui-kit/latest/guides/shared-state/#offer-messages-that-fit-the-state). An async function may take its time, for example to ask a small model:

```python
async def suggest(session):
    """Offer what the user may ask next, as a small model could work it out."""
    if not session.messages:
        return ["Which orders are late?"]
    await asyncio.sleep(1)  # the call of the model
    return ["Where are the parcels?"]


if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", commands=commands, suggestions=suggest)
```

The user can write meanwhile. When the next message is sent first, the function is cancelled. When it fails, the chat shows no suggestions, and `on_error` gets the error.

## Speak and Listen

`voice` adds a microphone to the message box, and a button under each answer that reads it aloud. Both are off until you ask for them:

```python
async def transcribe(recording):
    """Turn speech into text. Here every recording says the same."""
    print(recording.file_name, len(recording.data), "bytes")
    await asyncio.sleep(1)  # the call of a speech model with recording.data
    return "Which orders are late?"


voice = web.Voice(transcribe=transcribe, read_aloud=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", voice=voice)
```

The words stand in the message box, where the user corrects them before sending. The microphone works with the keyboard: Enter starts and finishes, and Escape discards. A recording ends by itself after `max_seconds`, which is 120, and also when the chat is closed.

Where the sound and the text go:

- **A recording** goes to the server of your application, and from there only to `transcribe`. The kit does not keep it. When `transcribe` calls a service, tell your users which one.
- **An answer** is read by a voice of the user's own device. Some browsers also offer voices that send the text to the servers of their maker, and the kit does not use those. When the device has no voice for the language, the chat says so.
- **The speech recognition of the browser** is not used, because some browsers send the sound to the servers of their maker for it.

`language`, such as `"de-DE"`, is the language of the answers. Without it, the voice speaks the language of the browser. Browsers give the microphone only to a page over https, or on `localhost`.

## Runnable Example

[`docs/snippets/web-channel/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/web-channel/example.py) holds the page. Run it and press the suggestion to see the diagram above:

```bash
uv run --all-extras python docs/snippets/web-channel/example.py
```

[`docs/snippets/web-channel/answers.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/web-channel/answers.py) holds the chat with the buttons and the German texts. [`docs/snippets/web-channel/commands.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/web-channel/commands.py) holds the one with the commands, and [`docs/snippets/web-channel/voice.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/v0.4.0/docs/snippets/web-channel/voice.py) the one with the microphone.
