# Web Channel

`ag_ui_kit.web` shows a chat in a [NiceGUI](https://nicegui.io/) page. This guide puts the Shop Assistant inside a page of the shop, draws the orders of the day as a chart, and gives the chat the colours and the logo of the shop. It needs the extra `web`.

## Open a Chat

`web.run` serves a page with the chat and opens it in the browser, as [Getting Started](../getting-started.md#open-it-in-the-browser) shows. Its own settings are the look of the chat, the address of the page and whether the browser opens:

| Option | Default | What it does |
|---|---|---|
| `conversations` | `None` | the file that keeps the conversations, as [Conversations](conversations.md) shows |
| `user` | `None` | a function that names the user, who then sees only their own conversations |
| `attachments` | `None` | the files that a message may have, as [Attachments](attachments.md) shows |
| `a2ui` | `None` | interfaces that the agent draws, as [Interfaces Made by the Agent](agent-interfaces.md) shows |
| `apps` | `None` | pages that the agent brings along, as [Pages of the Agent](agent-pages.md) shows |
| `inspector` | `False` | a panel with the events of the agent, as [Inspector](inspector.md) shows |
| `voice` | `None` | a microphone, and answers read aloud, as [Speak and Listen](#speak-and-listen) shows |
| `commands` | `()` | commands after a slash, as [Commands and Suggestions](#commands-and-suggestions) shows |
| `theme` | `None` | colours, fonts and corners, as [Your Own Style](#your-own-style) shows |
| `brand` | `None` | logo, icon of the browser tab and pictures of the speakers |
| `parts` | `None` | functions that draw the title bar, the welcome or a footer |
| `labels` | `None` | the texts of the chat, as [Answers and Texts](#answers-and-texts) shows |
| `message_actions` | `None` | buttons of your own under each answer |
| `on_rating` | `None` | a function that takes the rating of an answer |
| `on_error` | `None` | a function that takes each error |
| `host` | `"127.0.0.1"` | the address the page listens on; `"0.0.0.0"` lets other computers open it |
| `port` | `8080` | the port of the page |
| `show` | `True` | opens the page in the browser |

=== "Web"

    ![The user presses a question, and a list of three late orders arrives word by word](../assets/moving/streaming-web.gif)

=== "Terminal"

    ![In a terminal, the user presses a question, and a list of three late orders arrives word by word](../assets/moving/streaming-terminal.gif)

The page has no login. Put it behind one before other computers can open it, because every visitor can use the agent.

## Draw a Component

A card has twelve widgets, and none is a chart. In the web channel, a function can draw with NiceGUI in place of a card. Register it in a second registry, and pass it as `components`:

```python title="docs/snippets/web-channel/example.py:component"
components = ComponentRegistry()


@components.tool("orders_today")
def orders_today(result):
    """Draw the orders of each hour as bars."""
    hours = [f"{hour}:00" for hour in range(9, 9 + len(result))]
    ui.echart(
        {
            "title": {"text": "Orders of today"},
            "grid": {"top": 40},
            "xAxis": {"type": "category", "data": hours},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "data": result}],
        }
    )
```

The function draws where the card would be. It returns nothing. A chart takes the colours of the chat, unless you give it a `theme` of its own.

## Put the Chat in Your Own Page

`web.chat` draws the chat where it is called, inside any NiceGUI page:

```python title="docs/snippets/web-channel/example.py:page"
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
            suggestions=["How many orders came today?"],
        )


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(host="127.0.0.1", port=8080, title="Main Street Shop")
```

It takes the same options as `web.run`, without `host`, `port` and `show`, and `user` is the name itself. The element around it needs a height, which the chat fills. `web.chat` returns the session, so another part of the page can send a message with `session.send`.

With `web.run`, a browser tab keeps its conversation when the page is loaded again. With `web.chat`, the conversation ends with the page, unless [`conversations`](conversations.md) keeps it.

![A page of the shop with the chat, and a bar chart of the orders of each hour](../assets/images/web-channel.png)

### As a Panel

With `layout`, the chat needs no place on the page. A button in the corner opens it, and Escape or the cross closes it:

| `layout` | Where the chat opens |
|---|---|
| `"inline"` | in its place on the page, which is the default |
| `"sidebar"` | at the right side of the window, over its full height |
| `"popup"` | above the button, and over the whole window on a phone |

A panel covers the page and does not move it. `is_open=True` opens it from the start.

## Answers and Texts

Under each answer stand the buttons Copy and Answer again. Answer again takes the old answer away and starts a new run. More buttons and other texts are options, which `terminal.run` takes too:

```python title="docs/snippets/web-channel/answers.py:answers"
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

- **`labels`** holds every text of the chat, and what you leave out stays English. `tools` names a tool in your words. [`Labels`](../api.md#ag_ui_kit.Labels) lists all texts.
- **`message_actions`** adds a button for each function, which gets the answer and the session.
- **`on_rating`** adds the two buttons that rate an answer. Without it, there are none.
- **`on_error`** gets each error of a run, a front-end tool or a card. The chat shows the error too, and after a failed run the button Try again.

What the agent thinks before it answers is one line, "Thought for 4 seconds". Two or more tool calls in a row, with no card between them, are also one line, "Used 2 tools". A click opens either.

## Change or Queue a Message

The pencil beside a message of the user opens it for a change. The chat says that the messages below it are removed. They go once the user presses Send, and the agent answers again from there. What a tool did in them, such as a cancelled order, is not undone.

The message box stays open while the agent answers. A message sent then stands above the box, and goes out when the answer is complete. Until then, the pencil puts it back into the box, and the cross removes it. After a run that failed or was stopped, the message is not sent and returns to the box.

![The user sends a second question while the agent answers the first, it waits above the message box and is then sent, and the user changes the first question](../assets/moving/messages-web.gif)

## Commands and Suggestions

A slash at the start of the message box lists the commands of your application. Each one is a function:

```python title="docs/snippets/web-channel/commands.py:commands"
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

The arrow keys choose a command, Enter or Tab writes it into the box, and Escape closes the list. Enter after a full name runs it. A text with an unknown name, such as a path, is sent as it is. When a command fails, the page says which one, what the user typed is back in the box, and `on_error` gets the error.

`suggestions` takes a list, or [a function of the session](shared-state.md#offer-messages-that-fit-the-state). An async function may take its time, for example to ask a small model:

```python title="docs/snippets/web-channel/commands.py:suggestions"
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

![The user types a slash and picks the command that asks for the late orders, adds the name of a shop and sends it. A suggestion appears a moment after the answer](../assets/moving/commands-web.gif)

## Speak and Listen

`voice` adds a microphone to the message box, and a button under each answer that reads it aloud. Both are off until you ask for them:

```python title="docs/snippets/web-channel/voice.py:voice" hl_lines="8 11"
async def transcribe(recording):
    """Turn speech into text. Here every recording says the same."""
    print(recording.file_name, len(recording.data), "bytes")
    await asyncio.sleep(1)  # the call of a speech model with recording.data
    return "Which orders are late?"


voice = web.Voice(transcribe=transcribe, read_aloud=True)

if __name__ in {"__main__", "__mp_main__"}:
    web.run(agent, title="Shop Assistant", voice=voice)
```

![The user presses the microphone, the chat says that it listens, and the spoken words appear in the message box. The user sends them](../assets/moving/voice-web.gif)

The words stand in the message box, where the user corrects them before sending. The microphone works with the keyboard: Enter starts and finishes, and Escape discards. A recording ends by itself after `max_seconds`, which is 120, and also when the chat is closed.

Where the sound and the text go:

- **A recording** goes to the server of your application, and from there only to `transcribe`. The kit does not keep it. When `transcribe` calls a service, tell your users which one.
- **An answer** is read by a voice of the user's own device. Some browsers also offer voices that send the text to the servers of their maker, and the kit does not use those. When the device has no voice for the language, the chat says so.
- **The speech recognition of the browser** is not used, because some browsers send the sound to the servers of their maker for it.

`language`, such as `"de-DE"`, is the language of the answers. Without it, the voice speaks the language of the browser. Browsers give the microphone only to a page over https, or on `localhost`.

## Your Own Style

The chat takes the colours, the logo and the words of your application. Here it gets those of the shop:

```python title="docs/snippets/web-channel/own_style.py:style"
theme = web.Theme(
    light=web.Colors(primary="#0f766e", page="#faf8f3", quiet="#efebe1"),
    font="Georgia, serif",
    radius=6,
    css=HERE / "shop.css",
)
brand = web.Brand(logo=HERE / "logo.svg", icon=HERE / "logo.svg", assistant="SA")
labels = Labels(welcome="What can we do for you?", hint="Ask about an order.")


def footer(session):
    """Say below the message box who answers."""
    ui.label("An assistant answers, and it can be wrong.")


if __name__ in {"__main__", "__mp_main__"}:
    web.run(
        agent,
        title="Main Street Shop",
        theme=theme,
        brand=brand,
        labels=labels,
        parts={"footer": footer},
        suggestions=["Cancel order 1042."],
    )
```

![The chat of the shop in light and dark mode, in green with the logo of the shop, above the same chat in the default style](../assets/images/web-own-style.png)

`web.Theme` sets the look:

- **`light` and `dark`** hold a `web.Colors` each, with the colours by their role. `dark` takes over the primary, success, warning and danger colours of `light`.
- **`mode`** is `"light"`, `"dark"` or `"system"`, which follows the user's system.
- **`font` and `mono_font`** are written as in CSS. The page has to load a font that the user's system does not have.
- **`radius`** is the radius of a card's corners in pixels, and the other corners follow it.
- **`css`** is the path of a stylesheet, or its text.

| Role | Where it is used |
|---|---|
| `primary` | the main button, links and the ring around the element with the focus |
| `page` | the ground of the page of `web.run` |
| `surface` | the ground of cards and of the message box |
| `quiet` | the ground of the user's messages and of code |
| `text`, `muted` | the text, and secondary text such as tool calls |
| `border`, `control` | the lines of cards and tables, and the border of buttons and boxes |
| `success`, `warning`, `danger` | an approval, something that waits for the user, and an error |

A link in a colour that would be hard to read is shown in a darker or lighter shade. `web.Theme` refuses a `text` or `muted` colour with too little contrast, and says which one.

`web.Brand` takes the logo as `logo`, with `logo_dark` for dark mode, and the icon of the browser tab as `icon`. `assistant` and `user` are a picture or up to three letters beside the messages. A picture is the path of a file or an address. Only that file is served, never its folder.

### Your Own Stylesheet

Your styles are stronger than those of the chat, without `!important`. These names stay the same from version to version:

| Name | What it is |
|---|---|
| `.agk-chat` | the whole chat |
| `.agk-title`, `.agk-welcome` | the title bar, and the greeting of an empty chat |
| `.agk-bubble`, `.agk-markdown` | a message of the user, and an answer |
| `.agk-call`, `.agk-card`, `.agk-table` | a tool call, a card, and a table in it |
| `.agk-button`, `.agk-suggestion` | a button, and a suggestion |
| `.agk-composer` | the message box with its button |
| `.agk-waiting` | the messages that wait above the message box |
| `.agk-history` | the list of conversations |
| `.agk-panel` | the panel of `layout` |
| `--agk-primary` | a colour, with the name of any role in place of `primary` |
| `--agk-panel-width`, `--agk-panel-height` | the size of the panel |

### Your Own Parts

A function in `parts` draws a part with NiceGUI. It gets the session. `title` takes the place of the logo and the title, `welcome` that of the greeting, and `footer` stands below the message box. The words of the chat are not parts: `labels` takes them, in any language.

## Runnable Example

[`docs/snippets/web-channel/example.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/example.py) holds the page. Run it and press the suggestion to see the chart above:

```bash
uv run --all-extras python docs/snippets/web-channel/example.py
```

[`docs/snippets/web-channel/own_style.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/own_style.py) holds the chat with the style of the shop. [`docs/snippets/web-channel/answers.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/answers.py) holds the one with the buttons and the German texts. [`docs/snippets/web-channel/commands.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/commands.py) holds the one with the commands, and [`docs/snippets/web-channel/voice.py`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/voice.py) the one with the microphone. The stylesheet of the shop is [`docs/snippets/web-channel/shop.css`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/shop.css), and its logo [`docs/snippets/web-channel/logo.svg`](https://github.com/jaehyeon-kim/ag-ui-kit/blob/main/docs/snippets/web-channel/logo.svg).
