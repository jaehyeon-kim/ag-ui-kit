---
name: ag-ui-kit
description: Put an AG-UI agent, such as a Pydantic AI agent, on the web or in the terminal from Python with ag-ui-kit, show its tool results and state as cards, ask for approvals, ask an agent from a shell script, put an app into the gallery, and check an AG-UI stream. Use when a task mentions ag-ui-kit or AG-UI, a chat interface for a Python agent, an app.yaml for a gallery of agents, a script or a scheduled job that asks an AG-UI agent a question, or an AG-UI endpoint that a client refuses.
license: MIT
compatibility: ag-ui-kit 0.7.0 or later, Python 3.11 or later
metadata:
  ag-ui-kit-version: "0.7.0"
---

# ag-ui-kit

ag-ui-kit puts any agent that speaks AG-UI in front of people: in a browser with NiceGUI, or in a terminal with Textual. It is the interface side. The agent side comes from a framework, such as Pydantic AI with its `AGUIAdapter`.

Read each reference page at the exact path given below, with nothing added. Claude Code fills in the first part of the path with the folder that holds this file; in a tool that does not fill it in, that first part stands for the same folder.

## Install

| Install | Adds |
|---|---|
| `pip install ag-ui-kit` | the client, cards, `ScriptedAgent`, and the commands `ask`, `widgets`, `validate`, `check` and `export` |
| `pip install "ag-ui-kit[web]"` | `ag_ui_kit.web`: the chat in a browser, and `ag-ui-kit serve` |
| `pip install "ag-ui-kit[terminal]"` | `ag_ui_kit.terminal`: the chat in a terminal, and `ag-ui-kit run` |
| `pip install "ag-ui-kit[gallery]"` | `web`, and `ag-ui-kit gallery`, a page that lists apps and runs them |
| `pip install "ag-ui-kit[mcp]"` | `ag-ui-kit mcp`: the tools below for an AI assistant |
| `pip install "ag-ui-kit[all]"` | all of them |

Install Pydantic AI's side with `pip install "pydantic-ai-slim[ag-ui]" uvicorn`.

## Order of Work

1. **Give the agent an address.** Two parts run as two processes: the agent's endpoint and the interface. For a Pydantic AI agent, write the endpoint from [references/pydantic-ai.md](${CLAUDE_SKILL_DIR}/references/pydantic-ai.md). Change nothing else in the user's agent, unless a later step needs it.
2. **Open a chat.** Start with no cards:

   ```python
   from ag_ui_kit import web

   if __name__ in {"__main__", "__mp_main__"}:
       web.run("http://127.0.0.1:8000/", title="Shop Assistant")
   ```

   For a terminal, use `terminal.run` with the same options and `if __name__ == "__main__":`. Without a Python file, `ag-ui-kit run http://127.0.0.1:8000/` opens the terminal chat, and `ag-ui-kit serve http://127.0.0.1:8000/` the web page. `ag-ui-kit ask http://127.0.0.1:8000/ "Which orders are late?"` sends one question from a script and prints the answer. It exits with 1 when the run fails, 2 when it cannot start, and 3 when the agent asks for an approval, which it never gives.
3. **Add cards** for the results that are better seen than read, as [Cards](#cards) says.
4. **Test it** without a model, as [references/testing.md](${CLAUDE_SKILL_DIR}/references/testing.md) shows. A test needs no browser and no terminal.
5. **Tell the user the two commands to start**, the agent first.

## Cards

A card is a list of widgets. [references/widgets.md](${CLAUDE_SKILL_DIR}/references/widgets.md) has the fields and an example of each:

| For | Widgets |
|---|---|
| Text | `Text`, `Markdown`, `Header`, `Section`, `Fields`, `Alert`, `Badges`, `Code` |
| Charts | `BarChart` to compare, `LineChart` for a change over time, `PieChart` for shares, `ScatterChart` for two numbers of each point, `RadarChart`, `GaugeChart` for one number between limits, `HeatmapChart` |
| Data | `Table`, `Metrics` for a few figures, `Progress`, `Tasks`, `Timeline`, `Tree`, `Diagram` |
| Layout | `Divider`, `Columns`, `Carousel`, `Tabs`, `Collapsible`, the last four of which hold widgets |
| Forms | `Actions` for a row of the others, `Button`, `Select`, `Input`, `NumberInput`, `DateInput`, `TimeInput`, `PasswordInput`, `TagsInput`, `Checkbox`, `Slider`, `Rating` |
| Media | `Image`, `Gallery`, `Video`, `Audio`, `Links`, `Map` |

A function in a `ComponentRegistry` takes the data and returns the card:

```python
from ag_ui_kit import Card, ComponentRegistry, Header, Table

cards = ComponentRegistry()


@cards.tool("list_orders")
def orders(result):
    return Card(widgets=[Header(text="Orders"), Table.from_records(result)])
```

Pass it as `cards=cards` to `web.run` or `terminal.run`. The same cards work on both.

| Decorator | The function takes | Use it for |
|---|---|---|
| `@cards.tool("name")` | the tool's result, parsed from JSON | data that a call returns once |
| `@cards.state("/orders")` | the part of the shared state at that JSON pointer | data that changes while the agent works; the card changes in place |
| `@cards.activity("type")` | the content of an activity | progress that is not part of the conversation |
| `@cards.approval("name")` | the arguments of the call that waits | what the user approves; the buttons are added below it |

Rules:

- The numbers of a card come from the data, never from text the model wrote. When the agent answers with a table in its text, add a card for the tool's result and tell the agent not to repeat it.
- Do not register one piece of data twice, as a tool and as a state, or the user sees it twice.
- `Table.from_records` takes a list of mappings. With an empty list it needs `columns={"id": "Order"}`, which also picks and names the columns. A tool that may return nothing needs it.
- `BarChart.from_records(result, labels="hour", series={"orders": "Orders"})` draws a list of mappings as a chart, and `LineChart` and `RadarChart` have the same method. A missing number is `None`, never 0. `Tree.from_value` draws any JSON.
- A card has three levels: a container holds a container, and that one only widgets. `Table` takes `page_size` for a long result.
- A widget that is missing is a subclass of `CustomWidget` with a type such as `shop.shelves`, drawn by a function under `@components.widget(Shelves)`. A channel without the function shows its `text`.
- A function that draws in place of a card goes into a second registry that is passed as `components=`. It draws NiceGUI elements and returns nothing. In the terminal, it returns a Textual widget.

A click on a `Button` runs the function in `actions={"button_id": function}`, which takes the interaction and the session. Without one, the click sends only the button's value or label to the agent as the user's message, so the button that sends a form needs a function. `interaction.values` holds what the user typed and picked in the card, by the ids of the widgets. A `NumberInput` gives a number, and an empty number, date or time is None. A button first checks `required`, `min` and `max` of every box; give a button such as Cancel `checks=False`. The function in `actions` runs only after that check, so do not check the boxes in it again. In a card without a button, `Select`, `Checkbox`, `Rating` and `Slider` send at once. A card that is drawn again keeps what the user typed, by `id`.

A call whose result the agent marks as failed shows the reason and no card. The mark is `error` on the event `TOOL_CALL_RESULT` or on the tool message, or the mark that Pydantic AI and CrewAI send. The words of a result are never read as a failure.

## Agent Interfaces

With `a2ui=A2UI()`, the chat draws what a tool of the agent returns under the key `a2ui_operations`, in A2UI 1.0 or 0.9. Write the form in the tool, so that the model only chooses when to show it. Bind each input with `{"@path": "/name"}`, and name the same paths in the `context` of the button. The agent gets a pressed button as a message of the user that starts with `A2UI user action:` and holds the values as JSON. Check them again there. `A2UI(tool=True)` offers the model a tool with which it writes the whole interface, and `A2UI(tool=True, catalog=Catalog(widgets=[Header, Table, Button]))` does it with the widgets you name, which a model fills in more easily. The answers of all boxes then come in the `context` by id. `A2UI(picture_hosts=["images.example.com"])` names the servers whose pictures are loaded.

`Catalog(widgets=[...], functions=[stock], id="https://example.com/shop/v1/catalog.json")` lets a card of A2UI 1.0 call Python functions of the application, as `{"@call": "stock", "args": {"article": "scarf"}}` in a value, in the `condition` of a check or in the `functionCall` of a button. A function needs type hints. Decorate one that changes something with `@catalog_function(needs_click=True)`, so that only a button runs it, and one that the agent may call with `@catalog_function(called_by="both")`. The arguments come from the model, so the function checks what it may do for the user. A name that the catalog does not have is a function of the agent: a button can call it always, and a value or a check with `A2UI(agent_values=True)`, which starts a run for each call.

A card of the application stays the better choice for data that the application knows how to show.

## Agent Pages

With `apps=Apps(request=function)`, the web chat shows MCP Apps, which are pages that a tool of an MCP server names. The function takes an `AppRequest` with `method`, `params` and `server_id`, asks the server with the client of the package `mcp`, and returns the result. In Python, the tool of the agent sends the page as an activity of the type `mcp-apps` with `resourceUri`, `serverId`, `toolInput` and `result`. An activity of the type `html` with `title`, `html` and `text` shows HTML of the agent, and `Apps(tool=True)` offers the model a tool for it.

A page is code that nobody has checked. It runs in a frame without access to the chat, and it reaches no server and calls no tool on its own. `allowed_servers=["https://api.example.com"]` and `allowed_tools=["track_parcel"]` open them. Name only tools that read, because a page calls them without a question. A page can fill the window after a click, keep its state with `ui/set-view-state`, offer a file with `ui/download-file`, and give the agent a text with `ui/update-model-context`. The text reaches the model only from the servers in `context_servers=["packing"]`. The terminal shows the text in place of the page.

## Options of the Chat

`web.run`, `web.chat`, `terminal.run` and `terminal.ChatApp` share these options:

| Option | What it is |
|---|---|
| `title` | title of the chat |
| `cards`, `components` | the two registries above |
| `suggestions` | messages to offer as buttons, or a function of the session that returns them; an async one does not hold up the chat |
| `commands` | `Command("late", "Ask for the late orders", function)`, listed after a slash; `function(argument, session)` returns the text to send, or None |
| `attachments` | `Attachments(types=["image/*"], max_size=2_000_000, max_count=3)`, which lets the user send files; without it, none |
| `a2ui` | `A2UI()`, which draws the interfaces that the agent describes; without it, none |
| `media` | `Media(picture_hosts=[...], map_tiles=..., map_credit=...)`: whose pictures the terminal draws, and the server for a `Map`, which is a list without one |
| `apps` | `Apps()`, which shows pages that the agent brings along; without it, none |
| `inspector` | `True` for a panel with the events, the tools and the state of the agent, while you build it; F12 opens it in the terminal; its file passes to `ag-ui-kit check` |
| `context` | facts the agent should know, as a mapping of description and value; a value can be a function |
| `tools` | functions with `@frontend_tool`, which the agent may call and which run in the interface's process; make a slow one `async`, or every chat of a web page waits for it |
| `actions` | functions for the clicks, by the id of the button |
| `state` | the shared state to start from |
| `headers` | headers for every request to the agent, such as an authorization, or a function, sync or async, that returns them before each request, for a token that runs out; read a secret from the environment |
| `settings` | a `Card` of boxes that the user sets for the agent, such as a `Select` of models; the agent gets the answers in `forwarded_props`, by the ids of the boxes, and looks each up in a list, because a client can send anything; F5 opens the card in the terminal |
| `forwarded_props` | fixed values that the agent gets with each run |
| `conversations` | `ConversationStore("chats.db")`, which keeps the conversations in a file; the chat lists them; `keep_days=30` deletes old ones, and `ag-ui-kit export chats.db` writes them as files; a class with the methods of the protocol `Store` keeps them in another database |
| `user` | whose conversations they are; see below |
| `labels` | a `Labels` with the texts of the chat, for another language or other names of the tools |
| `message_actions` | functions of an answer and the session, by the label of their button |
| `on_rating`, `on_error` | functions that take a rated answer and the session, or an error; the answer has `rating`, `comment` and `run_id` |
| `on_usage`, `show_usage` | a function that takes the `Usage` of each run and the session, and `True` for the tokens below each answer; in Pydantic AI, the adapter needs `include_usage=True` |
| `times`, `notices` | `True` for the time of each message, and `False` for a chat that never says that an answer is ready while the user looks elsewhere |
| `theme` | colours: a `web.Theme`, or in the terminal a `Theme` of Textual, or a dark and a light one |
| `parts` | functions of the session that draw the `title`, the `welcome` or a `footer` with the toolkit |

In place of one agent, both channels take a mapping, `{"Shop": "http://127.0.0.1:8000", "Operations": "http://127.0.0.1:8001"}`, and the user chooses in the title bar, or with Ctrl+G in the terminal. `headers` goes to all of them, so agents with different tokens are given as `HttpAgent(address, headers=...)`. The work of a sub-agent appears under its name when the agent sends the `SUBAGENT_*` events: in LangGraph and Strands with `subagent_visibility="attributed"`.

Allow only the `types` of files that the agent's model reads. Files reach the model through the AG-UI integration of each framework; the one of CrewAI passes images only.

`web.run` and `web.chat` also take `keep_running`, the seconds that a run goes on when no page shows it, 3600 without it. `brand` is a `web.Brand` with the logo and the pictures of the speakers. `voice` is a `web.Voice`: `transcribe`, a function of a `web.Recording` that returns its text, adds a microphone, and `read_aloud=True` a button that reads an answer. `web.chat` takes `layout`, for a chat that opens as a sidebar or a popup.

`web.run` also takes `host`, `port` and `show`. Its page has no login, so leave `host` at `127.0.0.1` unless the user asks for more. `ag-ui-kit serve` has one: the variable `AG_UI_KIT_PASSWORD`, or `--users` with a file of `name:password` lines. Behind a proxy that has a login, `--user-header X-Forwarded-User` takes the name from its header, and the variable `FORWARDED_ALLOW_IPS` has to name the address of the proxy, because the header of any other address is refused. `--keep-days` and `--keep-running` are the two options above. It refuses `--host 0.0.0.0` without a login, and `--allow-no-login` is for the user to decide. Headers for the agent, such as a token, come from the variable `AG_UI_KIT_HEADERS`, one `Name: value` in a line, or from a file named with `--headers-file`. Never put a password or a token on the command line. The image `ghcr.io/jaehyeon-kim/ag-ui-kit` runs this command in Docker, with a variable such as `AG_UI_KIT_AGENT` for each option. In a container, an agent on the computer itself has the address `http://host.docker.internal:8000/`, and on Linux the container needs `--add-host host.docker.internal:host-gateway` for it. `web.chat` puts the chat into a page of the user's own NiceGUI application, inside an element with a height. Use it in a page that knows the user when each user has a token of their own, because `web.run` sends the same `headers` for everyone.

With `conversations`, each user of a web page needs their own name, or everybody sees every conversation. `web.run` takes `user` as a function that returns the name for the current page, and `web.chat` and `terminal.run` take the name itself. The name comes from the login, never from something a visitor can type, such as a query parameter. Without `user`, `web.run` keeps conversations only on `127.0.0.1`.

## Apps for the Gallery

`ag-ui-kit gallery` serves a page that lists apps and runs the ones that users open. An app is a folder with an agent, a chat, a `requirements.txt` that names the packages of both, and an `app.yaml`:

```yaml
title: Invoices                # the only field that is needed
description: Answers questions about unpaid invoices
icon: icon.svg                 # a picture in the folder, an emoji or up to three letters
agent: agent.py
web: web.py
env:                           # each entry is a variable of both programs, in upper case
  llm_model: anthropic:claude-sonnet-5-6  # the provider and the model
  llm_api_key:                 # the key of this provider; none for ollama:
  llm_base_url:                # optional, such as Ollama on another computer
  invoice_db: postgresql://user:password@postgres:5432/shop  # any other name
gallery:                       # where `apps upload` finds the gallery; not uploaded
  url: http://127.0.0.1:8091
  user: user
  password: password
```

The gallery starts both programs, and an app reads where they stand from variables. `agent.py` listens on `127.0.0.1` at `int(os.environ["AGENT_PORT"])` and takes its model from `os.environ["LLM_MODEL"]`, without a default. Every other entry of `env` works in the same way, so `invoice_db` is `INVOICE_DB`. `web.py` passes `os.environ["AGENT_URL"]` to `web.run`, with `port=int(os.environ["WEB_PORT"])` and `show=False`. Give a port a default, so that the app also runs alone. The gallery sets the variable that the client of the provider reads, such as `ANTHROPIC_API_KEY`, from `llm_api_key`, and passes on none of its own keys. Leave `llm_api_key` empty for the user to fill in, never ask for the key, and tell the user to keep a file with a key out of git. `model` and `variables` of 0.6.0 are refused: move them to `env`. The page has the login of the gallery, so `web.run` needs none. The header `X-Forwarded-User` of the request holds the name of the user, quoted as in a URL, for `user=`.

Run `ag-ui-kit apps check FOLDER` after each change. `ag-ui-kit apps upload FOLDER` adds the app to a running gallery, `apps list` shows its status, and `apps delete NAME` removes it. `upload` takes the address and the login from the field `gallery`, and `--url`, `AG_UI_KIT_GALLERY_URL`, `AG_UI_KIT_USER` and `AG_UI_KIT_PASSWORD` come before it. `list` and `delete` read only the option and the variables. `--no-wait` does not wait for the packages. A second upload stands beside the first one as `invoices-2`. The options `--data`, `--examples` and `--idle` of the gallery set its folder, a folder of apps that nobody can delete, and the minutes after which an unused app stops. `--config gallery.yaml` reads `title`, `idle_minutes` and `users`, a mapping of names and passwords.

An agent that already runs needs a folder with only an `app.yaml`: `title`, and its address as `agent`, such as `http://host.docker.internal:8000/` for a gallery in Docker. `logo`, `colors`, `dark_colors` and `headers` set the chat that the gallery makes for it, and `env` is refused there. With a `web.py` and a `requirements.txt` beside it, the app has its own chat, and those four fields are refused. `--agent URL` lists one such agent without an upload. An app is code that runs on that computer, so the user decides who gets a login.

## Approvals

A tool that changes something a person should decide on ends the run with an interrupt. ag-ui-kit shows Approve and Deny with no code. In Pydantic AI, the tool needs `requires_approval=True` and the agent needs `DeferredToolRequests` in its `output_type`. The endpoint needs a conversation store, so that the resumed run continues from the call the agent really made. [references/pydantic-ai.md](${CLAUDE_SKILL_DIR}/references/pydantic-ai.md) has all three. A front-end tool asks with `@frontend_tool(approval=True)`.

An agent can send the card of its question as A2UI, in the `metadata` of the interrupt under `a2ui_operations`. The chat needs `a2ui=A2UI()`, and the tool raises `ApprovalRequired(metadata={"a2ui_operations": [...]})` until `ctx.tool_call_approved`. The `context` of each button is the answer, such as `{"approved": true}`, and `editedArgs` in it replaces the arguments. The format is a draft and may change, so prefer `@cards.approval` when the application knows the question.

## Check What You Wrote

- [ ] Each card function ran in a test with a real result of its tool, an empty one included.
- [ ] A card written as JSON passes `ag-ui-kit validate card.json`.
- [ ] The agent's answer passes `ag-ui-kit check answer.sse`. [references/testing.md](${CLAUDE_SKILL_DIR}/references/testing.md) has the request that saves it.
- [ ] The user knows how to start the agent and the interface.

`ag-ui-kit widgets` lists the widgets, and `ag-ui-kit widgets table` shows one as JSON and as Python code. `widgets`, `validate` and `check` take `--json`. `validate` and `check` exit with 1 when they find a mistake. `ag-ui-kit examples` lists complete agents with their chats, and `ag-ui-kit examples get support-desk` downloads one as a folder with a `requirements.txt`.

When the MCP server of ag-ui-kit is connected, its tools `list_widgets`, `show_example`, `validate_card` and `check_stream` return the same documents. The user starts it with `ag-ui-kit mcp --allow-changes` to let `check_stream` post a message to a live agent, which then runs its tools and may call a paid model.

## When the Chat Shows an Error

| Message | What to do |
|---|---|
| cannot reach the agent | start the agent first, and compare the port and the path with its route |
| refused the run with status 404 or 405 | the endpoint is at another path, or it does not take POST |
| refused the run with status 422 | the endpoint is not an AG-UI endpoint, or its `ag-ui-protocol` is older than 1.0 |
| an event breaks a rule | save the answer, run `ag-ui-kit check` on it, and repair the endpoint at the first event it names; do not change the interface |

An endpoint written by hand is where most broken streams come from. Use the adapter of the agent's framework in its place when there is one.

## References

- [references/pydantic-ai.md](${CLAUDE_SKILL_DIR}/references/pydantic-ai.md): an endpoint, shared state, approvals, MCP tools and several agents
- [references/testing.md](${CLAUDE_SKILL_DIR}/references/testing.md): scripted agents and models, and checking a stream
- [references/widgets.md](${CLAUDE_SKILL_DIR}/references/widgets.md): every widget with its fields and an example
- [references/api.md](${CLAUDE_SKILL_DIR}/references/api.md): every public name with its signature and arguments
- [references/cli.md](${CLAUDE_SKILL_DIR}/references/cli.md): the help of every command
