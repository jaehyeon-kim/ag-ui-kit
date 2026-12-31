# Architecture

This file is for contributors. It shows how a message becomes a run and a picture on the screen, which module of `src/ag_ui_kit` may import which, what is inside `client`, and where each part of the repository lives. [How It Works](https://jaehyeon.me/ag-ui-kit/latest/how-it-works/) explains runs, events and approvals for users.

## Overview

The agent and the interface are two programs. Between them is AG-UI: the interface posts a request, and the agent answers with a stream of events. The diagram follows one message of the user from the message box to the agent and back. The word on a line says what it does.

```
              the user types, clicks and answers
                             │
                             ▼
                  WebChannel or ChatApp ◄──────────────────────┐
                (web, terminal: the toolkit)                   │ draws and
                             │ send, interact                  │ updates
                             ▼                                 │
                        ChatSession ── changes of items ──► Delivery
              (client: messages, state, tools,             (channels)
                  approvals, cards)
                   │ run              ▲ events
                   ▼                  │
                  HttpAgent or ScriptedAgent
                   │ POST             ▲ Server-Sent Events
                   ▼                  │
                 the agent, in a process of its own
```

- `ChatSession`: one conversation. It posts the runs, keeps the messages and the shared state, runs front-end tools, and holds the approvals that wait. `session.items` is what the screen shows, from top to bottom. It imports no toolkit, so a test uses it without a screen.
- `Window`: the `ChatSession` that a page or the terminal app holds. It passes each call to the session of the open conversation. That session lives in a room of the process, which several windows share and which outlives them, so a run goes on without its page. A room without a window ends its run after `keep_running` seconds.
- With a mapping of agents, a session holds one conversation for each of them and shows that of the chosen one. The work of a sub-agent is a group of items: a `SubagentItem`, and the items that hold its id in `subagent`.
- `Delivery`: tells one channel about each change of an item, one at a time. For a channel without `streams` or `edits` in its `ChannelCapabilities`, it leaves out those changes.
- `WebChannel`, `ChatApp`: draw an item as elements of NiceGUI or widgets of Textual, change it in place, and turn a click back into an `Interaction`.
- `HttpAgent`: an agent behind an address. `ScriptedAgent` has the same two methods and plays fixed steps, for tests and for trying an interface.

A run can lead to another without the user. When the agent calls a front-end tool, the session runs the Python function and posts the result with the next run. When the run ends with an interrupt, the session shows an approval, and the answer goes out as the `resume` of the next run.

## Modules

The diagram lists the modules from the top of the source to the bottom, one layer of the contract in `pyproject.toml` on each row. A module may import any module below it and none above it, and the two channels do not import each other. `uv run --all-extras lint-imports` checks it.

```
                    mcp_server
                        │
                        ▼
                       cli
                        │
                        ▼
                     gallery
                 ┌──────┴──────┐
                 ▼             ▼
                web         terminal
                 └──────┬──────┘
                        ▼
                     channels
                        │
                        ▼
                      client
                        │
                        ▼
                      models
                        │
                        ▼
                      config

  The imports against the order that the contract allows:

  ✗ cli.mcp ──► mcp_server
```

`ag-ui-kit mcp` starts the server, and the server calls the functions of the other commands. So `cli/mcp.py` imports `mcp_server` inside its command, when both are loaded.

`ag-ui-kit serve` puts one middleware, the `Gate` of `web/login.py`, in front of the whole NiceGUI app and then calls `web.run`. The gate answers `/health`, asks for the login, and writes who has logged in into the request. The page reads the user from there, and the conversations are kept under that name. With `--user-header`, the `ProxyGate` of `web/proxy_login.py` stands there in its place and takes the user from a header of the login proxy.

`ag-ui-kit gallery` puts the same gate in front of the pages of `gallery`. Behind the gate, the middleware `Routes` answers for `/apps/` and the API. `AppProxy` passes a request or a websocket under `/apps/<name>/` on to the web page of the app. The `Keeper` runs in the background: it installs an upload, loads the data of the examples, starts an app with its variables, starts it again after a crash, and stops it when it is idle. The chat of an app reaches its agent through a `Relay`, so the `Keeper` sees whether a run goes on.

```
  browser ──► Gate ──► Routes ─┬─► page           the list, and an app in a frame
                               ├─► /api/apps      for `ag-ui-kit apps`
                               └─► AppProxy ──► web.py ──► Relay ──► agent.py
                                                  ▲                    ▲
                               Keeper ────────────┴── starts, stops ───┘
```

`web`, `terminal`, `gallery` and `mcp_server` need an extra. Nothing imports them at the top of a module outside their own folder, so the core works without a toolkit.

## Inside Client

The answer of an agent passes through one module after the other. Each module does one check or one change, and an event that passes all of them follows the rules of AG-UI 1.0.

```
  bytes of the answer
        │
        ▼
      sse          frames and JSON, with a limit on the size and the depth of an event
        │
        ▼
     enforce       JSON becomes an event of ag_ui.core; an unknown field is left out with a warning
        │
        ▼
     chunks        a chunk event becomes the start, content and end events it stands for
        │
        ▼
     verify        the order of the events: nothing before RUN_STARTED, no text without its start
        │
        ▼
     run_state     the messages, the shared state and the open interrupts
        │
        ▼
     session       the items of the chat, and the next run

  agent            HttpAgent, which posts a run and calls the first four
  scripted         ScriptedAgent and the steps of its script
  check            the first four on a saved answer, for `ag-ui-kit check`
  items            what a chat shows: messages, tool calls, state, activities, approvals, sub-agents
  window           Window, and the rooms in which the sessions outlive a page
  store            Store, what a chat needs to keep conversations, and ConversationStore, its SQLite file
  saved            the content of one conversation as JSON, written and read again
  export           one conversation as Markdown or JSON, and a file that replaces no other
  ask              one question to an agent and its answer, for `ag-ui-kit ask`
  attachments      the files of a message: the limits, and the way into AG-UI and back
  inspector        the events of the last runs as text, before `sse` parses them, and their file
  a2ui             A2UI, and an interface of the agent as a card, with the limits on its size
  catalog          Catalog, the widgets as a catalog of A2UI, and what is wrong in an interface of it
  a2ui_values      the values in such an interface: paths into its data, functions and templates
  functions        the Python functions of a Catalog, and the check of their arguments
  function_calls   the calls between a card and the agent, in both directions
  question_cards   the card that an agent puts into an interrupt, and its answer
  apps             Apps, and a page of the agent: read from the MCP server or its activity, with limits
  page_requests    what such a page may give to the chat: files, words for the model, its state
  patterns         the patterns in such an interface, matched in a time that has a limit
  settings         the settings of the agent that a user chooses, sent with each run
  usage            the tokens of a conversation, as the agent reports them
  failures         the marks on a result that say that a tool of the agent failed
  commands         Command, and which ones a text in the message box may mean
  labels           every text that a chat shows of its own, for another language
  markdown_text    the code in a Markdown text, for the export and the web
  json_text        JSON that an agent wrote, for `sse` and `tools`, with the limit on its depth
  media            Media, the servers that a chat loads pictures and maps from
  kept             what the user typed and opened in a card, for its next drawing
  registry         ComponentRegistry, which finds the function that draws an item
  tools            front-end tools and the JSON Schema of their arguments
  interrupts       an interrupt becomes a question, and its answer a `resume`
  errors           every error that the package raises
```

An event that breaks a rule stops the run with a `StreamError` that names the event. The chat shows it and takes the next message.

## Code Map

| Folder | What it holds |
|---|---|
| `src/ag_ui_kit/models/` | `Card` and the widgets, as Pydantic models, in six modules: `text.py`, `charts.py`, `data.py`, `layout.py`, `forms.py` and `media.py`. `base.py` holds what they share, `card.py` the card and `walk`, which goes through all of its levels, and `reference.py` the check of a card and the list of the widgets |
| `src/ag_ui_kit/config.py` | settings that more than one module uses, such as the size limit of an event |
| `src/ag_ui_kit/client/` | the AG-UI client and the session, as above |
| `src/ag_ui_kit/channels/` | `base.py` with the interface `Channel`, and `delivery.py` |
| `src/ag_ui_kit/web/` | `app.py` with `run` and `chat`, `channel.py` for the items, `cards/` with the six modules of the models and one function for each widget, `markdown.py` with the HTML an answer may hold, `formulas.py` with LaTeX as MathML, `headers.py` with what the page tells other servers, `history.py` with the list of conversations, `tabs.py` with the conversation that a browser tab shows, `notices.py` with what the browser says when the user looks elsewhere, `waiting.py` with the messages above the message box, `files.py` with the files of a message, `commands.py` with the list of commands, `inspector.py` with the panel of events, `settings.py` with the settings of the agent, `voice.py` with the microphone and the reading aloud, `pages.py` with the pages of the agent and what they may ask for, `frame.html`, the document that keeps such a page apart, `elements.py` with the button and the menu that two or more of them draw, `login.py` and `login.html` with the login of `ag-ui-kit serve`, `proxy_login.py` with that of a proxy, `theme.py` and `brand.py` with the look an application may set, `mode.py` with the button for light and dark, `chat.css` and `chat.js` for the browser |
| `src/ag_ui_kit/terminal/` | `app.py` and `channel.py` for Textual, `cards/` with the same six modules, `rows.py` with the tables of a card, `markdown.py` with safe Markdown, `pictures.py` with the pictures that a terminal can draw, `box.py` with the message box and what stands above it, `earlier.py` with the search in earlier messages and the editor, `lists.py` with the screens of the conversations and the agents, `notices.py` with the bell and the title of the window, `inspector.py` with the screen of the events, `settings.py` with that of the settings, `theme.py` with the colours, `text.py`, which makes a text safe to print, and `chat.tcss` with the styles |
| `src/ag_ui_kit/gallery/` | `spec.py` with the format of `app.yaml`, `settings.py` with that of `gallery.yaml`, `archive.py` with the zip file, `variables.py` with what an app may see and what no log may show, `library.py` with the apps on the disk, `processes.py` with a program and the `Relay`, `keeper.py` with the background work, `proxy.py` and `routes.py` with the way to an app, `page.py` and `gallery.css` with the two pages |
| `src/ag_ui_kit/cli/` | one module for each command, `_common.py`, and `_login.py` with the options of a login |
| `src/ag_ui_kit/mcp_server.py` | the tools of `ag-ui-kit mcp`, which call the functions of the commands |
| `tests/unit/` | each module, the public API, the commands, the MCP tools and the web channel |
| `tests/terminal/` | the terminal channel, on a screen in memory |
| `tests/conformance/` | the streams of the AG-UI 1.0 specification, each sent through `HttpAgent` |
| `tests/random/` | the session and the text of an answer, with actions and texts that Hypothesis makes up |
| `tests/browser/` | the web chat and each widget in Google Chrome |
| `tests/docs/` | the pages, their code, the examples, the skill, the plugin and this file |
| `docs/` | the pages, with the code they show in `docs/snippets/` |
| `examples/` | three applications built with Pydantic AI, which `ag-ui-kit examples get` downloads |
| `docker/` | the image: `ag-ui-kit serve`, the gallery with the examples, and the Shop Assistant, a small agent on the model that `LLM_MODEL` names, with the licence of a package that ships none |
| `scripts/` | the generators, the hooks of the docs site, the install checks, the build and the check of the image, and the release notes |
| `scripts/skill/` | the skill as it is written, before the generator fills it in, and its evaluation |
| `skills/`, `plugin/` | the skill and the plugin, written by `scripts/gen_skill.py` |
