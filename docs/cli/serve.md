# ag-ui-kit serve

`ag-ui-kit serve` serves a chat as a web page, for the agent at an AG-UI address. It needs the extra `web`:

```bash
ag-ui-kit serve http://127.0.0.1:8000/ --title "Shop Assistant" --conversations chats.db
```

The page is at `http://127.0.0.1:8080`, and Ctrl+C ends the server. [Server](../server/index.md) describes the login, the conversations and the Docker image, which runs the same command. [Settings](../server/settings.md) lists the variables that take the place of the options.

---

## Help

<!-- help: ag-ui-kit serve -->
