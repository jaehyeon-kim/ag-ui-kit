# Settings

The chat server takes environment variables. Each option of [`ag-ui-kit serve`](../cli/serve.md) has one, such as `AG_UI_KIT_KEEP_DAYS` for `--keep-days`, and the Docker image starts this command. The headers and the password have only a variable or a file, and no option.

---

## Chat

| Variable | What it sets | In the image |
|---|---|---|
| `AG_UI_KIT_AGENT` | address of the agent | none, it is needed |
| `AG_UI_KIT_HEADERS` | headers for the agent, one `Name: value` in a line | none |
| `AG_UI_KIT_HEADERS_FILE` | file with the same lines | none |
| `AG_UI_KIT_TITLE` | title of the chat | `Chat` |
| `AG_UI_KIT_LOGO` | file or web address of a picture before the title | none |
| `AG_UI_KIT_COLORS` | colours by role, such as `primary=#0f766e,quiet=#eef6f5` | those of ag-ui-kit |
| `AG_UI_KIT_DARK_COLORS` | the same for the dark mode | those of ag-ui-kit |
| `AG_UI_KIT_MODE` | `light`, `dark`, or `system` for that of the browser with a button to change it | `system` |
| `AG_UI_KIT_USER` | name for one login | `user` |
| `AG_UI_KIT_PASSWORD` | password for one login | none |
| `AG_UI_KIT_USERS` | file with several logins | none |
| `AG_UI_KIT_USER_HEADER` | header in which a [login proxy](login-and-https.md#login-proxy) names the user | none |
| `FORWARDED_ALLOW_IPS` | addresses of the proxy whose headers the chat believes, needed with `AG_UI_KIT_USER_HEADER` | none |
| `AG_UI_KIT_ALLOW_NO_LOGIN` | `true` for a chat without a login | `false` |
| `AG_UI_KIT_CONVERSATIONS` | file with the conversations | `/data/conversations.db` |
| `AG_UI_KIT_KEEP_DAYS` | days without a change after which a conversation is deleted, also a pinned one | none, so all stay |
| `AG_UI_KIT_KEEP_RUNNING` | seconds that the agent works on when no page shows its conversation. `0` ends a run with its page | `3600` |
| `AG_UI_KIT_TIMES` | `true` to show when each message was written | `false` |
| `AG_UI_KIT_NOTICES` | `false` for a chat without [notices](../guides/chat-features/web-channel.md#notices) | `true` |
| `AG_UI_KIT_HOST` | address to listen on | `0.0.0.0` |
| `AG_UI_KIT_PORT` | port to listen on | `8080` |

**Colours and logo:** [`web.Colors`](../reference/api/web.md#ag_ui_kit.web.Colors) lists the roles of the colours. A logo from a file needs a volume that puts it into the container.

**Licences:** the image holds the package latex2mathml, which draws formulas, with its MIT licence in `/usr/share/doc/ag-ui-kit/LICENSES.md`. It does not hold textual-image, because it has no terminal chat.

---

## Gallery

[`ag-ui-kit gallery`](../cli/gallery.md) has these variables of its own:

| Variable | What it sets | In the image |
|---|---|---|
| `AG_UI_KIT_GALLERY_DATA` | folder for the uploaded apps, their packages and their conversations | `/data/gallery` |
| `AG_UI_KIT_GALLERY_EXAMPLES` | folder with apps that users cannot delete | `/opt/examples` |
| `AG_UI_KIT_GALLERY_TITLE` | title of the page with the list | `Gallery` |
| `AG_UI_KIT_GALLERY_IDLE` | minutes without a page and without a run after which an app stops | `15` |
| `AG_UI_KIT_GALLERY_URL` | address of the gallery for [`ag-ui-kit apps`](../cli/apps.md) | none, so `http://127.0.0.1:8080` |

`AG_UI_KIT_HOST`, `AG_UI_KIT_PORT` and the variables of the login work as for the chat. `AG_UI_KIT_AGENT` puts [one more agent](gallery.md#agent-that-already-runs) into the list, and the other variables of the chat, such as `AG_UI_KIT_TITLE`, apply to it. The gallery also reads the [key of each provider](gallery.md#models-and-keys), and `LLM_BASE_URL` for another address of Ollama.
