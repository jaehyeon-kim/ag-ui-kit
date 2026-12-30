# Options

`web.run`, `web.chat` and `terminal.run` take the agent first, and every option as a keyword argument. The agent is the address of an AG-UI endpoint, an agent object, or [a mapping of names and agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md). The chat server takes [its own settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md).

______________________________________________________________________

## Web Page

`web.run` serves a page that holds only the chat:

**Chat**

| Option            | Default  | Type                         | What it does                                                                                                                                                                                                                                      |
| ----------------- | -------- | ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `title`           | `None`   | text                         | title of the chat and of the browser tab. Without it, the name that the agent gives                                                                                                                                                               |
| `suggestions`     | `()`     | list of texts, or a function | messages that one click sends, as [Commands and Suggestions](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#commands-and-suggestions) shows                                                                               |
| `commands`        | `()`     | list of `Command`            | [commands](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#commands-and-suggestions) after a slash                                                                                                                         |
| `context`         | `None`   | mapping                      | descriptions and values that [go with each run](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/index.md)                                                                                                                     |
| `headers`         | `None`   | mapping, or a function       | headers of each request to the agent, as [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/index.md) shows                                                                                                   |
| `settings`        | `None`   | `Card`                       | choices of the user for the agent, as [Agent Settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings) shows                                                                                               |
| `forwarded_props` | `None`   | mapping                      | fixed values for the agent, as [Agent Settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings) shows                                                                                                      |
| `attachments`     | `None`   | `Attachments`                | the files that a message [may have](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/index.md)                                                                                                                               |
| `conversations`   | `None`   | `Store`                      | where the [conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md) are kept                                                                                                                              |
| `user`            | `None`   | function                     | returns the name of the user, sync or async. The user sees only [their conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#separate-the-users)                                                                |
| `keep_running`    | `3600.0` | seconds, or `None`           | how long the agent [works on when no page shows its conversation](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#leave-while-the-agent-works). `0` ends a run with its page, and a number below 0 raises a `ValueError` |

**Cards and interfaces**

| Option       | Default | Type                 | What it does                                                                                                                                                                                             |
| ------------ | ------- | -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `cards`      | `None`  | `ComponentRegistry`  | functions that turn a result, the state or an activity into a [card](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md)                                      |
| `components` | `None`  | `ComponentRegistry`  | functions that [draw NiceGUI elements](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#draw-a-component) in place of a card                                                       |
| `tools`      | `()`    | list of functions    | [front-end tools](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/front-end-tools/index.md) that the agent may call                                                                                   |
| `actions`    | `None`  | mapping of functions | functions that [a button of a card](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) starts, by the id of the button                                       |
| `state`      | `None`  | JSON value           | the [shared state](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md) at the start of a conversation                                                                              |
| `a2ui`       | `None`  | `A2UI`               | lets the agent [draw interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md)                                                                           |
| `apps`       | `None`  | `Apps`               | shows [pages of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/index.md) in a frame                                                                           |
| `media`      | `None`  | `Media`              | the server for the images of a [`Map`](https://jaehyeon.me/ag-ui-kit/latest/components/widgets/media/map/index.md), as `Media(map_tiles=..., map_credit=...)`. Without it, a map is a list of its places |

**Look and texts**

| Option       | Default | Type                 | What it does                                                                                                                                               |
| ------------ | ------- | -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `theme`      | `None`  | `web.Theme`          | [colours, fonts and corners](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/index.md)                                                  |
| `brand`      | `None`  | `web.Brand`          | [logo, icon of the browser tab and pictures of the speakers](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#logo-and-icons)           |
| `parts`      | `None`  | mapping of functions | functions that [draw the title bar, the welcome or a footer](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#draw-a-part)              |
| `labels`     | `None`  | `Labels`             | the [texts of the chat](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#answers-and-texts)                                          |
| `times`      | `False` | bool                 | shows when each message was written, in the time zone of the user's computer                                                                               |
| `show_usage` | `False` | bool                 | shows the [tokens below each answer](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage)                                   |
| `notices`    | `True`  | bool                 | [says that an answer is ready](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#notices)                                             |
| `voice`      | `None`  | `web.Voice`          | a microphone, and answers read aloud, as [Speak and Listen](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#speak-and-listen) shows |
| `inspector`  | `False` | bool                 | a panel with the [events of the agent](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md)                                      |

**Functions of the application**

| Option            | Default | Type                 | What it does                                                                                                                               |
| ----------------- | ------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| `message_actions` | `None`  | mapping of functions | more [buttons under each answer](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#answers-and-texts), by their label |
| `on_rating`       | `None`  | function             | takes the [rating of an answer](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#ratings)                            |
| `on_error`        | `None`  | function             | takes each [error](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#answers-and-texts)                               |
| `on_usage`        | `None`  | function             | takes the [tokens of each run](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#token-usage)                         |

**Server**

| Option | Default       | Type | What it does                                                                   |
| ------ | ------------- | ---- | ------------------------------------------------------------------------------ |
| `host` | `"127.0.0.1"` | text | the address that the page listens on. `"0.0.0.0"` lets other computers open it |
| `port` | `8080`        | int  | the port of the page                                                           |
| `show` | `True`        | bool | opens the page in the browser                                                  |

**The page has no login.** Every visitor can use the agent, so put a login in front of the page before `host` lets other computers open it. The [server](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) shows the same chat with a login.

______________________________________________________________________

## Chat in a Page

[`web.chat`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#embed-the-chat-in-a-page) draws the chat inside an existing page. It takes the options of `web.run`, with these differences:

| Option                 | Default    | Type               | Difference                                                                                                |
| ---------------------- | ---------- | ------------------ | --------------------------------------------------------------------------------------------------------- |
| `host`, `port`, `show` |            |                    | not taken, because `ui.run` serves the page                                                               |
| `user`                 | `""`       | text               | the name itself, and not a function. `conversations` without it raises a `ValueError`                     |
| `keep_running`         | `3600.0`   | seconds, or `None` | works only with `user`. Without `user`, a run ends with its page                                          |
| `layout`               | `"inline"` | text               | [where the chat opens](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#as-a-panel) |
| `is_open`              | `False`    | bool               | opens a panel from the start                                                                              |

______________________________________________________________________

## Terminal Chat

`terminal.run` opens the chat in the terminal. It takes the options of `web.run`, with these differences:

| Option                                   | Default | Type                               | Difference                                                                                                                                                                                                    |
| ---------------------------------------- | ------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `components`                             | `None`  | `ComponentRegistry`                | functions that [return a Textual widget](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/#draw-a-textual-widget)                                                                   |
| `theme`                                  | `None`  | `Theme` of Textual, or two of them | [colours of the app](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#theme-of-the-terminal)                                                                                               |
| `parts`                                  | `None`  | mapping of functions               | functions that [return a Textual widget](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#theme-of-the-terminal)                                                                           |
| `user`                                   | `""`    | text                               | the name itself, and not a function                                                                                                                                                                           |
| `media`                                  | `None`  | `Media`                            | `Media(picture_hosts=[...])` names the servers whose [pictures](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/#draw-a-textual-widget) the terminal draws. A map is always a list |
| `apps`                                   | `None`  | `Apps`                             | shows the title and the text of [a page](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/index.md), and not the page                                                           |
| `message_actions`                        | `None`  | mapping of functions               | at most nine, which the keys 1 to 9 start. More raise a `ValueError`                                                                                                                                          |
| `keep_running`                           |         |                                    | not taken. A run ends with the program                                                                                                                                                                        |
| `brand`, `voice`, `host`, `port`, `show` |         |                                    | not taken                                                                                                                                                                                                     |
