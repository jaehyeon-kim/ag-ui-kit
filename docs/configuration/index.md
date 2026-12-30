# Configuration

A chat in Python takes its settings as arguments of `web.run`, `web.chat` or `terminal.run`. The chat server takes options or environment variables. ag-ui-kit reads no configuration file.

---

## Pages

| Page | What it covers |
|---|---|
| [Theme and Icons](theme-and-icons.md) | colours, fonts, stylesheet, logo, icon of the browser tab, pictures of the speakers, title bar and footer, and the theme of the terminal |
| [Options](options.md) | every argument of `web.run`, `web.chat` and `terminal.run` |
| [Settings](../server/settings.md) of the server | every option of `ag-ui-kit serve` with its `AG_UI_KIT_*` variable |

---

## Where Each Setting Belongs

| Setting | In Python | On the server |
|---|---|---|
| title | `title` | `AG_UI_KIT_TITLE` |
| colours | [`theme`](theme-and-icons.md#set-colours-and-fonts) | `AG_UI_KIT_COLORS`, `AG_UI_KIT_DARK_COLORS`, `AG_UI_KIT_MODE` |
| fonts, stylesheet | [`theme`](theme-and-icons.md#add-a-stylesheet) | not available |
| logo | [`brand`](theme-and-icons.md#logo-and-icons) | `AG_UI_KIT_LOGO` |
| icon of the tab, pictures of the speakers | [`brand`](theme-and-icons.md#logo-and-icons) | not available |
| title bar, greeting, footer | [`parts`](theme-and-icons.md#draw-a-part) | not available |
| texts and language | [`labels`](../guides/chat-features/web-channel.md#answers-and-texts) | not available |
| headers for the agent | [`headers`](../guides/agents/connect-an-agent.md) | [`AG_UI_KIT_HEADERS`](../server/docker.md#connect-to-an-agent) |
| conversations | [`conversations`](../guides/chat-features/conversations.md) | `AG_UI_KIT_CONVERSATIONS`, `AG_UI_KIT_KEEP_DAYS` |
| login | the application, with [`user`](../guides/chat-features/conversations.md#separate-the-users) | [one user, a file of users or a proxy](../server/login-and-https.md) |
| address and port | `host`, `port` | `AG_UI_KIT_HOST`, `AG_UI_KIT_PORT` |

The language model is a setting of the agent, and not of the chat. The user can choose it in the chat with [Agent Settings](../guides/chat-features/web-channel.md#agent-settings).
