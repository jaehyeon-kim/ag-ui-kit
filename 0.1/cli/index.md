# CLI Reference

This page holds the output of `ag-ui-kit --help` and of `ag-ui-kit <command> --help`, captured when the site was built.

## ag-ui-kit

```text
Usage: ag-ui-kit [OPTIONS] COMMAND [ARGS]...

 Chat with an AG-UI agent in the terminal, and check its cards and its
 stream.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --version        <bool>  Print the installed version and exit.           │
│ --help           <bool>  Show this message and exit.                     │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Chat ───────────────────────────────────────────────────────────────────╮
│ run       Chat with the AG-UI agent at URL in the terminal.              │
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

## ag-ui-kit widgets

```text
Usage: ag-ui-kit widgets [OPTIONS] [[NAME]]

 List the widgets of a card, or show NAME with its fields and an example.

 The example is a valid payload as JSON, and the Python code that
 builds it. With --json, the list holds the fields of every widget,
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

   # List the twelve widgets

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
