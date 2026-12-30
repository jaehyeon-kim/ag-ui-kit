# Settings

The chat server takes environment variables. Each option of [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/cli/serve/index.md) has one, such as `AG_UI_KIT_KEEP_DAYS` for `--keep-days`, and the Docker image starts this command. The headers and the password have only a variable or a file, and no option.

______________________________________________________________________

## Variables

| Variable                   | What it sets                                                                                                             | In the image             |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------ |
| `AG_UI_KIT_AGENT`          | address of the agent                                                                                                     | none, it is needed       |
| `AG_UI_KIT_HEADERS`        | headers for the agent, one `Name: value` in a line                                                                       | none                     |
| `AG_UI_KIT_HEADERS_FILE`   | file with the same lines                                                                                                 | none                     |
| `AG_UI_KIT_TITLE`          | title of the chat                                                                                                        | `Chat`                   |
| `AG_UI_KIT_LOGO`           | file or web address of a picture before the title                                                                        | none                     |
| `AG_UI_KIT_COLORS`         | colours by role, such as `primary=#0f766e,quiet=#eef6f5`                                                                 | those of ag-ui-kit       |
| `AG_UI_KIT_DARK_COLORS`    | the same for the dark mode                                                                                               | those of ag-ui-kit       |
| `AG_UI_KIT_MODE`           | `light`, `dark`, or `system` for that of the browser with a button to change it                                          | `system`                 |
| `AG_UI_KIT_USER`           | name for one login                                                                                                       | `user`                   |
| `AG_UI_KIT_PASSWORD`       | password for one login                                                                                                   | none                     |
| `AG_UI_KIT_USERS`          | file with several logins                                                                                                 | none                     |
| `AG_UI_KIT_USER_HEADER`    | header in which a [login proxy](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/#login-proxy) names the user | none                     |
| `FORWARDED_ALLOW_IPS`      | addresses of the proxy whose headers the chat believes, needed with `AG_UI_KIT_USER_HEADER`                              | none                     |
| `AG_UI_KIT_ALLOW_NO_LOGIN` | `true` for a chat without a login                                                                                        | `false`                  |
| `AG_UI_KIT_CONVERSATIONS`  | file with the conversations                                                                                              | `/data/conversations.db` |
| `AG_UI_KIT_KEEP_DAYS`      | days without a change after which a conversation is deleted, also a pinned one                                           | none, so all stay        |
| `AG_UI_KIT_KEEP_RUNNING`   | seconds that the agent works on when no page shows its conversation. `0` ends a run with its page                        | `3600`                   |
| `AG_UI_KIT_TIMES`          | `true` to show when each message was written                                                                             | `false`                  |
| `AG_UI_KIT_NOTICES`        | `false` for a chat without [notices](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/#notices)     | `true`                   |
| `AG_UI_KIT_HOST`           | address to listen on                                                                                                     | `0.0.0.0`                |
| `AG_UI_KIT_PORT`           | port to listen on                                                                                                        | `8080`                   |

**Colours and logo:** [`web.Colors`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Colors) lists the roles of the colours. A logo from a file needs a volume that puts it into the container.

**Licences:** the image holds the package latex2mathml, which draws formulas, with its MIT licence in `/usr/share/doc/ag-ui-kit/LICENSES.md`. It does not hold textual-image, because it has no terminal chat.
