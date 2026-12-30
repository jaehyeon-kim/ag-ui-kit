# Command Line

The `ag-ui-kit` command opens a chat with an agent, asks it one question, and checks cards and streams. It comes with the package. Some commands need an [extra](../get-started/installation.md#install), and `ag-ui-kit` names the missing one.

---

## Commands

Each command has a page with an example and all of its options:

| Command | What it does | Extra |
|---|---|---|
| **Chat** | | |
| [`ag-ui-kit run`](run.md){ #ag-ui-kit-run .moved } | opens a chat in the terminal | `terminal` |
| [`ag-ui-kit serve`](serve.md){ #ag-ui-kit-serve .moved } | serves a chat as a web page | `web` |
| [`ag-ui-kit ask`](ask.md){ #ag-ui-kit-ask .moved } | sends one question and prints the answer | none |
| [`ag-ui-kit export`](export.md){ #ag-ui-kit-export .moved } | writes the conversations of a store as files | none |
| **Gallery** | | |
| [`ag-ui-kit gallery`](gallery.md){ #ag-ui-kit-gallery .moved } | serves a page that lists apps, and runs the ones that users open | `gallery` |
| [`ag-ui-kit apps`](apps.md){ #ag-ui-kit-apps .moved } | [`check`](apps.md#ag-ui-kit-apps-check){ #ag-ui-kit-apps-check .moved } finds mistakes in an app, [`list`](apps.md#ag-ui-kit-apps-list){ #ag-ui-kit-apps-list .moved } shows the apps of a gallery, [`upload`](apps.md#ag-ui-kit-apps-upload){ #ag-ui-kit-apps-upload .moved } adds one, and [`delete`](apps.md#ag-ui-kit-apps-delete){ #ag-ui-kit-apps-delete .moved } removes one | `gallery` for `check` and for the upload of a folder |
| **Build and Check** | | |
| [`ag-ui-kit widgets`](widgets.md){ #ag-ui-kit-widgets .moved } | lists the widgets, or shows one with its fields | none |
| [`ag-ui-kit validate`](validate.md){ #ag-ui-kit-validate .moved } | checks a card in a JSON file | none |
| [`ag-ui-kit check`](check.md){ #ag-ui-kit-check .moved } | checks a saved answer of an agent against the rules of AG-UI | none |
| [`ag-ui-kit examples`](examples.md){ #ag-ui-kit-examples .moved } | [`list`](examples.md#ag-ui-kit-examples-list){ #ag-ui-kit-examples-list .moved } shows the examples, and [`get`](examples.md#ag-ui-kit-examples-get){ #ag-ui-kit-examples-get .moved } downloads one | none |
| **Assistants** | | |
| [`ag-ui-kit mcp`](mcp.md){ #ag-ui-kit-mcp .moved } | serves four of these commands as tools to an AI assistant | `mcp` |

---

## Help { #ag-ui-kit }

`ag-ui-kit --version` prints the installed version. `--help` after a command prints the text that its page holds under Help:

<!-- help: ag-ui-kit -->
