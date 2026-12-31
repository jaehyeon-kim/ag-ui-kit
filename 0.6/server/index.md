# Server

`ag-ui-kit serve` is a web server for the chat with one AG-UI agent. It takes the address of the agent, has a login, and keeps the conversations in a file. Options or environment variables configure it, so it needs no Python code. The Docker image runs the same command.

______________________________________________________________________

## When to Use It

| Task                                                                                                                                                                            | Use                                                                                                                           |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| a chat for an agent that is already served, for one person or a team                                                                                                            | the server                                                                                                                    |
| the login, the conversations and HTTPS without a program                                                                                                                        | the server                                                                                                                    |
| several applications with their agents, behind one login                                                                                                                        | the [gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md)                                                   |
| [cards](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) for the results of tools, front-end tools, or a page with other elements | [`web.run` or `web.chat`](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/index.md) in a Python program |

The server shows the results of tools as text, and approvals with their arguments. The agent may start later than the server. Until then, a message gets the error "cannot reach the agent", with the button **Try again**.

______________________________________________________________________

## Serve Without Docker

`ag-ui-kit serve` needs the extra `web`, as [Installation](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/#install) shows:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

The page is at `http://127.0.0.1:8080`.

- **Login:** on `127.0.0.1` it needs none, and then answers only to the names of this computer, such as `localhost`. On any other address, it needs [a login](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/index.md).
- **Conversations:** it keeps them only when `--conversations` names a file.
- **Secrets:** no option takes a password or a header, because other users of the computer can see the options of a program. Set `AG_UI_KIT_PASSWORD` or `AG_UI_KIT_HEADERS`, or name a file with `--users` or `--headers-file`.

______________________________________________________________________

## Pages

| Page                                                                                          | What it covers                                                                    |
| --------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| [Docker](https://jaehyeon.me/ag-ui-kit/latest/server/docker/index.md)                         | the image, a Compose file with an example agent, and the address of another agent |
| [Gallery](https://jaehyeon.me/ag-ui-kit/latest/server/gallery/index.md)                       | a page that lists applications and runs them, with the three examples             |
| [Use with odctl](https://jaehyeon.me/ag-ui-kit/latest/server/use-with-odctl/index.md)         | the chat as a profile of odctl, beside databases and other services               |
| [Login and HTTPS](https://jaehyeon.me/ag-ui-kit/latest/server/login-and-https/index.md)       | one user, a file of users, a proxy with HTTPS, and an existing login              |
| [Backup and Upgrade](https://jaehyeon.me/ag-ui-kit/latest/server/backup-and-upgrade/index.md) | how to keep, export and remove conversations, a new version, and the health check |
| [Settings](https://jaehyeon.me/ag-ui-kit/latest/server/settings/index.md)                     | every variable of the server and of the gallery                                   |
