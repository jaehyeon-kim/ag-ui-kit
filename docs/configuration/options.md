# Options

`web.run`, `web.chat` and `terminal.run` take the agent first, and every option as a keyword argument. The agent is the address of an AG-UI endpoint, an agent object, or [a mapping of names and agents](../guides/agents/several-agents.md). The chat server takes [its own settings](../server/settings.md).

---

## Web Page

`web.run` serves a page that holds only the chat:

**Chat**

| Option | Default | Type | What it does |
|---|---|---|---|
| `title` | `None` | text | title of the chat and of the browser tab. Without it, the name that the agent gives |
| `suggestions` | `()` | list of texts, or a function | messages that one click sends, as [Commands and Suggestions](../guides/chat-features/web-channel.md#commands-and-suggestions) shows |
| `commands` | `()` | list of `Command` | [commands](../guides/chat-features/web-channel.md#commands-and-suggestions) after a slash |
| `context` | `None` | mapping | descriptions and values that [go with each run](../guides/agents/connect-an-agent.md) |
| `headers` | `None` | mapping, or a function | headers of each request to the agent, as [Connect an Agent](../guides/agents/connect-an-agent.md) shows |
| `settings` | `None` | `Card` | choices of the user for the agent, as [Agent Settings](../guides/chat-features/web-channel.md#agent-settings) shows |
| `forwarded_props` | `None` | mapping | fixed values for the agent, as [Agent Settings](../guides/chat-features/web-channel.md#agent-settings) shows |
| `attachments` | `None` | `Attachments` | the files that a message [may have](../guides/chat-features/attachments.md) |
| `conversations` | `None` | `Store` | where the [conversations](../guides/chat-features/conversations.md) are kept |
| `user` | `None` | function | returns the name of the user, sync or async. The user sees only [their conversations](../guides/chat-features/conversations.md#separate-the-users) |
| `keep_running` | `3600.0` | seconds, or `None` | how long the agent [works on when no page shows its conversation](../guides/chat-features/conversations.md#leave-while-the-agent-works). `0` ends a run with its page, and a number below 0 raises a `ValueError` |

**Cards and interfaces**

| Option | Default | Type | What it does |
|---|---|---|---|
| `cards` | `None` | `ComponentRegistry` | functions that turn a result, the state or an activity into a [card](../guides/results-and-interfaces/cards-and-widgets.md) |
| `components` | `None` | `ComponentRegistry` | functions that [draw NiceGUI elements](../guides/chat-features/web-channel.md#draw-a-component) in place of a card |
| `tools` | `()` | list of functions | [front-end tools](../guides/agents/front-end-tools.md) that the agent may call |
| `actions` | `None` | mapping of functions | functions that [a button of a card](../guides/results-and-interfaces/cards-and-widgets.md) starts, by the id of the button |
| `state` | `None` | JSON value | the [shared state](../guides/agents/shared-state.md) at the start of a conversation |
| `a2ui` | `None` | `A2UI` | lets the agent [draw interfaces](../guides/results-and-interfaces/agent-interfaces.md) |
| `apps` | `None` | `Apps` | shows [pages of the agent](../guides/results-and-interfaces/agent-pages.md) in a frame |
| `media` | `None` | `Media` | the server for the images of a [`Map`](../components/widgets/media/map.md), as `Media(map_tiles=..., map_credit=...)`. Without it, a map is a list of its places |

**Look and texts**

| Option | Default | Type | What it does |
|---|---|---|---|
| `theme` | `None` | `web.Theme` | [colours, fonts and corners](theme-and-icons.md) |
| `brand` | `None` | `web.Brand` | [logo, icon of the browser tab and pictures of the speakers](theme-and-icons.md#logo-and-icons) |
| `parts` | `None` | mapping of functions | functions that [draw the title bar, the welcome or a footer](theme-and-icons.md#draw-a-part) |
| `labels` | `None` | `Labels` | the [texts of the chat](../guides/chat-features/web-channel.md#answers-and-texts) |
| `times` | `False` | bool | shows when each message was written, in the time zone of the user's computer |
| `show_usage` | `False` | bool | shows the [tokens below each answer](../guides/chat-features/web-channel.md#token-usage) |
| `notices` | `True` | bool | [says that an answer is ready](../guides/chat-features/web-channel.md#notices) |
| `voice` | `None` | `web.Voice` | a microphone, and answers read aloud, as [Speak and Listen](../guides/chat-features/web-channel.md#speak-and-listen) shows |
| `inspector` | `False` | bool | a panel with the [events of the agent](../guides/debug-and-test/inspector.md) |

**Functions of the application**

| Option | Default | Type | What it does |
|---|---|---|---|
| `message_actions` | `None` | mapping of functions | more [buttons under each answer](../guides/chat-features/web-channel.md#answers-and-texts), by their label |
| `on_rating` | `None` | function | takes the [rating of an answer](../guides/chat-features/web-channel.md#ratings) |
| `on_error` | `None` | function | takes each [error](../guides/chat-features/web-channel.md#answers-and-texts) |
| `on_usage` | `None` | function | takes the [tokens of each run](../guides/chat-features/web-channel.md#token-usage) |

**Server**

| Option | Default | Type | What it does |
|---|---|---|---|
| `host` | `"127.0.0.1"` | text | the address that the page listens on. `"0.0.0.0"` lets other computers open it |
| `port` | `8080` | int | the port of the page |
| `show` | `True` | bool | opens the page in the browser |

**The page has no login.** Every visitor can use the agent, so put a login in front of the page before `host` lets other computers open it. The [server](../server/index.md) shows the same chat with a login.

---

## Chat in a Page

[`web.chat`](../guides/chat-features/web-channel.md#embed-the-chat-in-a-page) draws the chat inside an existing page. It takes the options of `web.run`, with these differences:

| Option | Default | Type | Difference |
|---|---|---|---|
| `host`, `port`, `show` | | | not taken, because `ui.run` serves the page |
| `user` | `""` | text | the name itself, and not a function. `conversations` without it raises a `ValueError` |
| `keep_running` | `3600.0` | seconds, or `None` | works only with `user`. Without `user`, a run ends with its page |
| `layout` | `"inline"` | text | [where the chat opens](../guides/chat-features/web-channel.md#as-a-panel) |
| `is_open` | `False` | bool | opens a panel from the start |

---

## Terminal Chat

`terminal.run` opens the chat in the terminal. It takes the options of `web.run`, with these differences:

| Option | Default | Type | Difference |
|---|---|---|---|
| `components` | `None` | `ComponentRegistry` | functions that [return a Textual widget](../guides/chat-features/terminal-channel.md#draw-a-textual-widget) |
| `theme` | `None` | `Theme` of Textual, or two of them | [colours of the app](theme-and-icons.md#theme-of-the-terminal) |
| `parts` | `None` | mapping of functions | functions that [return a Textual widget](theme-and-icons.md#theme-of-the-terminal) |
| `user` | `""` | text | the name itself, and not a function |
| `media` | `None` | `Media` | `Media(picture_hosts=[...])` names the servers whose [pictures](../guides/chat-features/terminal-channel.md#draw-a-textual-widget) the terminal draws. A map is always a list |
| `apps` | `None` | `Apps` | shows the title and the text of [a page](../guides/results-and-interfaces/agent-pages.md), and not the page |
| `message_actions` | `None` | mapping of functions | at most nine, which the keys 1 to 9 start. More raise a `ValueError` |
| `keep_running` | | | not taken. A run ends with the program |
| `brand`, `voice`, `host`, `port`, `show` | | | not taken |
