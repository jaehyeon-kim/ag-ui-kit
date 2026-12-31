# Command Line

The `ag-ui-kit` command opens a chat with an agent, asks it one question, and checks cards and streams. It comes with the package. Some commands need an [extra](https://jaehyeon.me/ag-ui-kit/latest/get-started/installation/#install), and `ag-ui-kit` names the missing one.

______________________________________________________________________

## Commands

Each command has a page with an example and all of its options:

| Command                                                                            | What it does                                                                                                                                                                                                                                                                                                                                                                                                   | Extra                                                |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| **Chat**                                                                           |                                                                                                                                                                                                                                                                                                                                                                                                                |                                                      |
| [`ag-ui-kit run`](https://jaehyeon.me/ag-ui-kit/latest/cli/run/index.md)           | opens a chat in the terminal                                                                                                                                                                                                                                                                                                                                                                                   | `terminal`                                           |
| [`ag-ui-kit serve`](https://jaehyeon.me/ag-ui-kit/latest/cli/serve/index.md)       | serves a chat as a web page                                                                                                                                                                                                                                                                                                                                                                                    | `web`                                                |
| [`ag-ui-kit ask`](https://jaehyeon.me/ag-ui-kit/latest/cli/ask/index.md)           | sends one question and prints the answer                                                                                                                                                                                                                                                                                                                                                                       | none                                                 |
| [`ag-ui-kit export`](https://jaehyeon.me/ag-ui-kit/latest/cli/export/index.md)     | writes the conversations of a store as files                                                                                                                                                                                                                                                                                                                                                                   | none                                                 |
| **Gallery**                                                                        |                                                                                                                                                                                                                                                                                                                                                                                                                |                                                      |
| [`ag-ui-kit gallery`](https://jaehyeon.me/ag-ui-kit/latest/cli/gallery/index.md)   | serves a page that lists apps, and runs the ones that users open                                                                                                                                                                                                                                                                                                                                               | `gallery`                                            |
| [`ag-ui-kit apps`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/index.md)         | [`check`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/#ag-ui-kit-apps-check) finds mistakes in an app, [`list`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/#ag-ui-kit-apps-list) shows the apps of a gallery, [`upload`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/#ag-ui-kit-apps-upload) adds one, and [`delete`](https://jaehyeon.me/ag-ui-kit/latest/cli/apps/#ag-ui-kit-apps-delete) removes one | `gallery` for `check` and for the upload of a folder |
| **Build and Check**                                                                |                                                                                                                                                                                                                                                                                                                                                                                                                |                                                      |
| [`ag-ui-kit widgets`](https://jaehyeon.me/ag-ui-kit/latest/cli/widgets/index.md)   | lists the widgets, or shows one with its fields                                                                                                                                                                                                                                                                                                                                                                | none                                                 |
| [`ag-ui-kit validate`](https://jaehyeon.me/ag-ui-kit/latest/cli/validate/index.md) | checks a card in a JSON file                                                                                                                                                                                                                                                                                                                                                                                   | none                                                 |
| [`ag-ui-kit check`](https://jaehyeon.me/ag-ui-kit/latest/cli/check/index.md)       | checks a saved answer of an agent against the rules of AG-UI                                                                                                                                                                                                                                                                                                                                                   | none                                                 |
| [`ag-ui-kit examples`](https://jaehyeon.me/ag-ui-kit/latest/cli/examples/index.md) | [`list`](https://jaehyeon.me/ag-ui-kit/latest/cli/examples/#ag-ui-kit-examples-list) shows the examples, and [`get`](https://jaehyeon.me/ag-ui-kit/latest/cli/examples/#ag-ui-kit-examples-get) downloads one                                                                                                                                                                                                  | none                                                 |
| **Assistants**                                                                     |                                                                                                                                                                                                                                                                                                                                                                                                                |                                                      |
| [`ag-ui-kit mcp`](https://jaehyeon.me/ag-ui-kit/latest/cli/mcp/index.md)           | serves four of these commands as tools to an AI assistant                                                                                                                                                                                                                                                                                                                                                      | `mcp`                                                |

______________________________________________________________________

## Help

`ag-ui-kit --version` prints the installed version. `--help` after a command prints the text that its page holds under Help:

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
│ ask       Ask the AG-UI agent at URL one question and print its answer.  │
│ export    Write the conversations in FILE as one file each.              │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Gallery ────────────────────────────────────────────────────────────────╮
│ gallery   Serve a page that lists apps, and runs the ones that users     │
│           open.                                                          │
│ apps      Check an app, and list, upload or delete the apps of a         │
│           gallery.                                                       │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Build and Check ────────────────────────────────────────────────────────╮
│ widgets   List the widgets of a card, or show NAME with its fields and   │
│           an example.                                                    │
│ validate  Check that the card in FILE is valid.                          │
│ check     Check that the agent's stream in FILE follows the rules of     │
│           AG-UI.                                                         │
│ examples  List the examples, or download one at the version you have     │
│           installed.                                                     │
╰──────────────────────────────────────────────────────────────────────────╯
╭─ Assistants ─────────────────────────────────────────────────────────────╮
│ mcp       Serve the commands as tools to an AI assistant.                │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Chat with the agent at an address

   $ ag-ui-kit run http://127.0.0.1:8000/


   # Serve the same chat for a browser

   $ ag-ui-kit serve http://127.0.0.1:8000/


   # Ask one question from a script

   $ ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"


   # See one widget as JSON and as Python code

   $ ag-ui-kit widgets table


   # Find the event that breaks a rule of AG-UI

   $ ag-ui-kit check answer.sse


   # Download an example agent with its chat

   $ ag-ui-kit examples get support-desk
```
