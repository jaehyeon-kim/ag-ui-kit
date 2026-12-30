# ag-ui-kit run

`ag-ui-kit run` opens a chat in the terminal with the agent at an AG-UI address. It needs the extra `terminal`:

```bash
ag-ui-kit run http://127.0.0.1:8000
```

The chat shows text, tool calls and approvals. Cards, headers for the agent and all other [options](https://jaehyeon.me/ag-ui-kit/latest/configuration/options/#terminal-chat) need `terminal.run` in Python. [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/#keys) lists the keys.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit run [OPTIONS] {URL}

 Chat with the AG-UI agent at URL in the terminal.

 Messages, tool calls and approvals of any agent are shown. Cards for
 its results and its state need a few lines of Python, with
 ag_ui_kit.terminal.run. Needs the terminal extra.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    URL      <str>  Address of the agent's AG-UI endpoint, with http:// │
│                      or https://.                                        │
│                      [required]                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --times                      <bool>  Show when each message was written. │
│ --notices    --no-notices    <bool>  Ring and mark the title of the      │
│                                      window when an answer is ready      │
│                                      while the user looks at another     │
│                                      one.                                │
│                                      [default: notices]                  │
│ --help                       <bool>  Show this message and exit.         │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with an agent on this computer

   $ ag-ui-kit run http://127.0.0.1:8000/
```
