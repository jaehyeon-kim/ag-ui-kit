# Configuration

A chat in Python takes its settings as arguments of `web.run`, `web.chat` or `terminal.run`. The chat server takes options or environment variables. ag-ui-kit reads no configuration file.

______________________________________________________________________

## Pages

| Page                                                                                           | What it covers                                                                                                                           |
| ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| [Theme and Icons](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/index.md) | colours, fonts, stylesheet, logo, icon of the browser tab, pictures of the speakers, title bar and footer, and the theme of the terminal |
| [Options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/index.md)                 | every argument of `web.run`, `web.chat` and `terminal.run`                                                                               |
| [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md) of the server        | every option of `ag-ui-kit serve` with its `AG_UI_KIT_*` variable                                                                        |

______________________________________________________________________

## Where Each Setting Belongs

| Setting                                   | In Python                                                                                                                   | On the server                                                                                                |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| title                                     | `title`                                                                                                                     | `AG_UI_KIT_TITLE`                                                                                            |
| colours                                   | [`theme`](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#set-colours-and-fonts)                        | `AG_UI_KIT_COLORS`, `AG_UI_KIT_DARK_COLORS`, `AG_UI_KIT_MODE`                                                |
| fonts, stylesheet                         | [`theme`](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#add-a-stylesheet)                             | not available                                                                                                |
| logo                                      | [`brand`](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#logo-and-icons)                               | `AG_UI_KIT_LOGO`                                                                                             |
| icon of the tab, pictures of the speakers | [`brand`](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#logo-and-icons)                               | not available                                                                                                |
| title bar, greeting, footer               | [`parts`](https://jaehyeon.me/ag-ui-kit/latest/configuration/theme-and-icons/#draw-a-part)                                  | not available                                                                                                |
| texts and language                        | [`labels`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#answers-and-texts)                        | not available                                                                                                |
| headers for the agent                     | [`headers`](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/index.md)                                   | [`AG_UI_KIT_HEADERS`](https://jaehyeon.me/ag-ui-kit/latest/server/docker/#connect-to-an-agent)               |
| conversations                             | [`conversations`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md)                         | `AG_UI_KIT_CONVERSATIONS`, `AG_UI_KIT_KEEP_DAYS`                                                             |
| login                                     | the application, with [`user`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/#separate-the-users) | [one user, a file of users or a proxy](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/index.md) |
| address and port                          | `host`, `port`                                                                                                              | `AG_UI_KIT_HOST`, `AG_UI_KIT_PORT`                                                                           |

The language model is a setting of the agent, and not of the chat. The user can choose it in the chat with [Agent Settings](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#agent-settings).
