# Server

`ag-ui-kit serve` is a web server for the chat with one AG-UI agent. It takes the address of the agent, has a login, and keeps the conversations in a file. Options or environment variables configure it, so it needs no Python code. The Docker image runs the same command. `ag-ui-kit gallery` serves several chats behind one login.

---

## When to Use It

| Task | Use |
|---|---|
| a chat for an agent that is already served, for one person or a team | the server |
| the login, the conversations and HTTPS without a program | the server |
| several applications with their agents, behind one login | the [gallery](gallery.md) |
| [cards](../guides/results-and-interfaces/cards-and-widgets.md) for the results of tools, front-end tools, or a page with other elements | [`web.run` or `web.chat`](../guides/chat-features/web-channel.md) in a Python program |

The server shows the results of tools as text, and approvals with their arguments. The agent may start later than the server. Until then, a message gets the error "cannot reach the agent", with the button **Try again**.

---

## Start with odctl

[odctl](https://jaehyeon.me/odctl/) starts the [gallery](gallery.md) in Docker with one command. [Install odctl](../get-started/services-and-chat-server.md#install-odctl) describes the installation:

```bash
odctl up ag-ui-kit
```

The page is at `http://127.0.0.1:8091`, with the login `user` and `password`. [Use with odctl](use-with-odctl.md) adds an agent to it. Without odctl, [Docker](docker.md) has a Compose file for one chat, and [Gallery](gallery.md#start-it-with-docker-compose) one for the gallery.

---

## Serve Without Docker

`ag-ui-kit serve` needs the extra `web`, as [Installation](../get-started/installation.md#install) shows:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

The page is at `http://127.0.0.1:8080`.

- **Login:** on `127.0.0.1` it needs none, and then answers only to the names of this computer, such as `localhost`. On any other address, it needs [a login](login-and-https.md).
- **Conversations:** it keeps them only when `--conversations` names a file.
- **Secrets:** no option takes a password or a header, because other users of the computer can see the options of a program. Set `AG_UI_KIT_PASSWORD` or `AG_UI_KIT_HEADERS`, or name a file with `--users` or `--headers-file`.

---

## Pages

| Page | What it covers |
|---|---|
| [Docker](docker.md) | the image, a Compose file with an example agent, and the address of another agent |
| [Gallery](gallery.md) | a page that lists applications and runs them, with the three examples |
| [Use with odctl](use-with-odctl.md) | the gallery as a profile of odctl, beside databases and other services |
| [Login and HTTPS](login-and-https.md) | one user, a file of users, a proxy with HTTPS, and an existing login |
| [Backup and Upgrade](backup-and-upgrade.md) | how to keep, export and remove conversations, a new version, and the health check |
| [Settings](settings.md) | every setting of the server and of the gallery |
