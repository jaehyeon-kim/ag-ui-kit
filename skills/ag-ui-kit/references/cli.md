# CLI Reference

This page holds the output of `ag-ui-kit --help` and of `ag-ui-kit <command> --help`, captured when the site was built.

## ag-ui-kit

```text
Usage: ag-ui-kit [OPTIONS] COMMAND [ARGS]...

 Chat with an AG-UI agent in the terminal or in a browser, and check its
 cards and its stream.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --version        <bool>  Print the installed version and exit.           │
│ --help           <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Chat ───────────────────────────────────────────────────────────────────╮
│ run       Chat with the AG-UI agent at URL in the terminal.              │
│ serve     Serve a chat with the AG-UI agent at URL as a web page.        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Build and Check ────────────────────────────────────────────────────────╮
│ widgets   List the widgets of a card, or show NAME with its fields and   │
│           an example.                                                    │
│ validate  Check that the card in FILE is valid.                          │
│ check     Check that the agent's stream in FILE follows the rules of     │
│           AG-UI.                                                         │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Assistants ─────────────────────────────────────────────────────────────╮
│ mcp       Serve the commands as tools to an AI assistant.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with the agent at an address

   $ ag-ui-kit run http://127.0.0.1:8000/


   # Serve the same chat for a browser

   $ ag-ui-kit serve http://127.0.0.1:8000/


   # See one widget as JSON and as Python code

   $ ag-ui-kit widgets table


   # Find the event that breaks a rule of AG-UI

   $ ag-ui-kit check answer.sse
```

## ag-ui-kit run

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
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with an agent on this computer

   $ ag-ui-kit run http://127.0.0.1:8000/
```

## ag-ui-kit serve

```text
Usage: ag-ui-kit serve [OPTIONS] {URL}

 Serve a chat with the AG-UI agent at URL as a web page.

 Each option can also be set by the variable that its line names. The
 agent may start later than the chat. A login comes from the variable
 AG_UI_KIT_PASSWORD or from a file of users, and each user sees only
 their own conversations. Needs the web extra.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    URL      <str>  Address of the agent's AG-UI endpoint, with http:// │
│                      or https://.                                        │
│                      [env var: AG_UI_KIT_AGENT]                          │
│                      [required]                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --headers-file          <path>                   File with a line Name:  │
│                                                  value for each header   │
│                                                  that the agent needs,   │
│                                                  such as a token. The    │
│                                                  variable                │
│                                                  AG_UI_KIT_HEADERS holds │
│                                                  the same lines.         │
│                                                  [env var:               │
│                                                  AG_UI_KIT_HEADERS_FILE] │
│ --title                 <str>                    Title of the chat.      │
│                                                  Without it, Chat.       │
│                                                  [env var:               │
│                                                  AG_UI_KIT_TITLE]        │
│ --logo                  <str>                    File or web address of  │
│                                                  a picture before the    │
│                                                  title.                  │
│                                                  [env var:               │
│                                                  AG_UI_KIT_LOGO]         │
│ --colors                <str>                    Colours by role, such   │
│                                                  as                      │
│                                                  primary=#0f766e,quiet=… │
│                                                  [env var:               │
│                                                  AG_UI_KIT_COLORS]       │
│ --dark-colors           <str>                    Colours of the dark     │
│                                                  mode, written the same  │
│                                                  way.                    │
│                                                  [env var:               │
│                                                  AG_UI_KIT_DARK_COLORS]  │
│ --mode                  <str>                    light, dark, or system  │
│                                                  for that of the         │
│                                                  browser.                │
│                                                  [env var:               │
│                                                  AG_UI_KIT_MODE]         │
│                                                  [default: system]       │
│ --host                  <str>                    Address to listen on.   │
│                                                  0.0.0.0 lets other      │
│                                                  computers in.           │
│                                                  [env var:               │
│                                                  AG_UI_KIT_HOST]         │
│                                                  [default: 127.0.0.1]    │
│ --port                  <int range>              Port to listen on.      │
│                         [1<=x<=65535]            [env var:               │
│                                                  AG_UI_KIT_PORT]         │
│                                                  [default: 8080]         │
│ --user                  <str>                    Name for the login      │
│                                                  whose password          │
│                                                  AG_UI_KIT_PASSWORD      │
│                                                  holds. Without it,      │
│                                                  user.                   │
│                                                  [env var:               │
│                                                  AG_UI_KIT_USER]         │
│ --users                 <path>                   File with a line        │
│                                                  name:password for each  │
│                                                  user, in place of one   │
│                                                  login.                  │
│                                                  [env var:               │
│                                                  AG_UI_KIT_USERS]        │
│ --allow-no-login        <bool>                   Listen for other        │
│                                                  computers without a     │
│                                                  login. Everybody who    │
│                                                  reaches the port then   │
│                                                  uses the agent and sees │
│                                                  every conversation.     │
│                                                  [env var:               │
│                                                  AG_UI_KIT_ALLOW_NO_LOG… │
│ --conversations         <path>                   SQLite file that keeps  │
│                                                  the conversations.      │
│                                                  Without it, none is     │
│                                                  kept.                   │
│                                                  [env var:               │
│                                                  AG_UI_KIT_CONVERSATION… │
│ --help                  <bool>                   Show this message and   │
│                                                  exit.                   │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with an agent on this computer, at http://127.0.0.1:8080

   $ ag-ui-kit serve http://127.0.0.1:8000/


   # Let others in, once AG_UI_KIT_PASSWORD holds a password

   $ ag-ui-kit serve http://127.0.0.1:8000/ --host 0.0.0.0
```

## ag-ui-kit widgets

```text
Usage: ag-ui-kit widgets [OPTIONS] [[NAME]]

 List the widgets of a card, or show NAME with its fields and an example.

 The fields of what a field holds, such as the options of a list,
 follow. The example is a valid payload as JSON, and the Python code
 that builds it. With --json, the list holds the fields of every widget,
 and NAME gives its example.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│   [NAME]      <str>  A widget, such as table. Without it, every widget   │
│                      is listed.                                          │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # List the widgets

   $ ag-ui-kit widgets


   # See a table as JSON and as Python code

   $ ag-ui-kit widgets table
```

## ag-ui-kit validate

```text
Usage: ag-ui-kit validate [OPTIONS] {FILE}

 Check that the card in FILE is valid.

 Prints each mistake with its place in the card, what was expected
 and what was given. Exits with 1 when there is a mistake, and with 2
 when FILE cannot be read.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    FILE      <path>  A JSON file with a card, or with one widget.      │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Check a card

   $ ag-ui-kit validate card.json


   # The same result as a JSON document, for a script

   $ ag-ui-kit validate card.json --json
```

## ag-ui-kit check

```text
Usage: ag-ui-kit check [OPTIONS] {FILE}

 Check that the agent's stream in FILE follows the rules of AG-UI.

 Prints how often each event type occurs, how the run ended, the tool
 calls without a result, the open interrupts, and each broken rule
 with the number of its event. Exits with 1 when a rule is broken,
 and with 2 when FILE cannot be read.

╭─ Arguments ──────────────────────────────────────────────────────────────╮
│ *    FILE      <path>  The Server-Sent Events of one answer, as curl     │
│                        --no-buffer saves them.                           │
│                        [required]                                        │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────╮
│ --json        <bool>  Print the result as a JSON document.               │
│ --help        <bool>  Show this message and exit.                        │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Check the saved answer of an agent

   $ ag-ui-kit check answer.sse


   # The same result as a JSON document, for a script

   $ ag-ui-kit check answer.sse --json
```

## ag-ui-kit mcp

```text
Usage: ag-ui-kit mcp [OPTIONS]

 Serve the commands as tools to an AI assistant.

 An MCP client starts the server as a process and exchanges messages
 with it over its standard input and output. Each tool returns the
 document that its command prints with --json. Needs the mcp extra.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --allow-changes        <bool>  Also let check_stream post a message to a │
│                                live agent, which then runs its tools and │
│                                may call a paid model.                    │
│ --help                 <bool>  Show this message and exit.               │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Serve the tools that only read, as an MCP client starts the server

   $ ag-ui-kit mcp


   # Also let check_stream post a message to a live agent

   $ ag-ui-kit mcp --allow-changes
```
