# Changelog

Each release has one section, with the newest first.

## Version 0.7.0

- **Settings of an app in one file:** the section `env` of `app.yaml` holds the model, its key and every other setting of the app. Each entry becomes an environment variable of its programs. See [Settings of an App](../server/gallery.md#settings-of-an-app).
- **Key of the model in the app:** `llm_api_key` is the key of any provider. `llm_base_url` names another address, such as Ollama on another computer. See [Models and Keys](../server/gallery.md#models-and-keys).
- **Upload without variables:** the field `gallery` of `app.yaml` holds the address and the login of the gallery for `ag-ui-kit apps upload`. It is not uploaded. See [Upload and Delete](../server/gallery.md#upload-and-delete).
- **Agent that already runs:** a folder with only an `app.yaml` adds one to the gallery, with its own logo, colours and headers. See [Agent That Already Runs](../server/gallery.md#agent-that-already-runs).
- **Settings of the gallery in a file:** `ag-ui-kit gallery --config gallery.yaml` takes the title, the users and the minutes until an unused app stops. See [Settings](../server/settings.md#gallery).
- **Examples in the gallery:** the pages of the examples start them with `odctl up ag-ui-kit desflow-lite`. [Run Without the Gallery](../examples/run-without-the-gallery.md) has the steps to change their code, and to open them in the terminal.
- **Delivery Dispatch in Sydney:** the five vans drive on a map of Sydney. See [Delivery Dispatch](../examples/delivery-dispatch.md).
- **Fixed in the gallery:** in Windows, a delete right after an app has stopped waits until its files are free, and no longer fails.
- **Upgrading:** the fields `model` and `variables` of `app.yaml` are now entries of `env`, and the gallery refuses an app with the old ones. It also no longer passes on its own variables, such as `ANTHROPIC_API_KEY`. Change the `app.yaml` of each app, upload its folder again, and delete the first upload.

    Before, with the key and `INVOICE_DB` in the variables of the gallery:

    ```yaml title="docs/snippets/gallery/upgrading/before.yaml"
    title: Invoices
    model: anthropic:claude-sonnet-5-6
    variables: [INVOICE_DB]
    ```

    After:

    ```yaml title="docs/snippets/gallery/upgrading/after.yaml"
    title: Invoices
    env:
      llm_model: anthropic:claude-sonnet-5-6
      llm_api_key: the-key
      invoice_db: postgresql://user:password@postgres:5432/shop
    ```

## Version 0.6.0

- **Gallery:** `ag-ui-kit gallery` serves a page that lists applications, and opens each of them with one click. It installs their packages, starts and stops their programs, and has one login for all. See [Gallery](../server/gallery.md).
- **Upload an application:** a folder with an `app.yaml` becomes an application of the gallery, by a zip file on the page or with `ag-ui-kit apps upload`. Each one has its own packages and its own model. See [App Format](../server/gallery.md#app-format).
- **Agent that already runs:** `AG_UI_KIT_AGENT` puts one into the gallery without an upload, with the chat of `ag-ui-kit serve`. See [Agent That Already Runs](../server/gallery.md#agent-that-already-runs).
- **Examples in the Docker image:** the image holds the three examples, and `ag-ui-kit gallery` in it lists them. See [Data of the Examples](../server/gallery.md#data-of-the-examples).
- **Recent dates in the examples:** `python load.py` loads the data of an example in place of the commands of desflow, with dates that end today or yesterday. See [Run an Example](../examples/index.md#run-an-example).
- **Fixed on the web:** the logo and the pictures of the speakers load behind a proxy that gives the chat a path.

## Version 0.5.0

- **Runs without a page:** a run goes on when its page is loaded again, is closed or loses its connection. A second tab follows the answer as it arrives, and can write and stop. `keep_running` ends a run that no page shows, by default after an hour. See [Leave While the Agent Works](../guides/chat-features/conversations.md#leave-while-the-agent-works).
- **Several conversations at a time:** the user opens another conversation or another agent while one answers, on the web and in the terminal. The list shows which ones work and which wait for an answer. See [Leave While the Agent Works](../guides/chat-features/conversations.md#leave-while-the-agent-works).
- **List of conversations:** search by the words in a title or a message, pins, and Delete All. `ConversationStore(keep_days=...)` and `ag-ui-kit serve --keep-days` delete old conversations. A conversation can be saved as Markdown or JSON, from the list or with `ag-ui-kit export`. See [Keep the Conversations](../guides/chat-features/conversations.md#keep-the-conversations).
- **Continue in a new conversation:** a conversation goes on from any message in a copy, and the first one stays as it is. See [Continue in a New Conversation](../guides/chat-features/conversations.md#continue-in-a-new-conversation).
- **Custom store:** `Store` is the protocol of what a chat needs to keep conversations, so they can stand in another database than SQLite. See [Custom Store](../guides/chat-features/conversations.md#custom-store).
- **Notices:** the tab, the browser and the terminal say that an answer is ready, or that the agent asks, while the user looks at another window. `notices=False` switches it off. See [Notices](../guides/chat-features/web-channel.md#notices).
- **Catalog functions:** `Catalog(functions=[...])` takes Python functions that a value, a check or a button of an A2UI card calls. The agent calls one too when `catalog_function(called_by=...)` allows it, and a button can call a function of the agent. See [Catalog Functions](../guides/results-and-interfaces/catalog-functions.md).
- **Approval in the agent's card:** an interrupt can bring an A2UI card, whose button answers it. The tool and its arguments stay visible. The format is a draft and may change. See [A2UI Card of the Agent](../guides/agents/approvals.md#a2ui-card-of-the-agent).
- **MCP Apps:** an app can fill the window, tell the agent what it shows, offer a file, keep its state with the conversation, and save its work before it is removed. See [Agent Pages](../guides/results-and-interfaces/agent-pages.md).
- **Tokens:** a chat adds up the tokens that the agent reports. `on_usage` passes them to a function, `show_usage=True` shows them below each answer, and the inspector lists them for each model. See [Token Usage](../guides/chat-features/web-channel.md#token-usage).
- **Carousel:** a widget with small cards in a row, such as products with a picture, a price and a button. See [Carousel](../components/widgets/layout/carousel.md).
- **Logo and icon:** a chat shows the icon of ag-ui-kit before its title and in the browser tab until `Brand` sets another one, and `Brand(logo=None)` shows none. `web.favicon` and `web.draw_logo` give both to a page of your own. The login page of `ag-ui-kit serve` has the look of the chat. See [Add a Logo](../configuration/theme-and-icons.md#logo-and-icons).
- **Light and dark:** a button in the title bar of `web.run` switches between the two, and the browser remembers the choice. `web.draw_mode_button` puts it on a page of your own. See [Set Colours and Fonts](../configuration/theme-and-icons.md#set-colours-and-fonts).
- **Failed tools:** a tool result with an error looks failed, also when the conversation is opened again. The chat reads `error` of a result and the marks of Pydantic AI, LangGraph and CrewAI. See [Failed Tool Calls](../guides/results-and-interfaces/cards-and-widgets.md#failed-tool-calls).
- **Settings of the agent:** `settings=Card(...)` shows choices such as the model beside the message box, and `forwarded_props` sends fixed values. See [Agent Settings](../guides/chat-features/web-channel.md#agent-settings).
- **Login proxy:** `ag-ui-kit serve --user-header` takes the user from a header of a proxy, only from the addresses in `FORWARDED_ALLOW_IPS`. The Docker image has `AG_UI_KIT_USER_HEADER`. See [Login Proxy](../server/login-and-https.md#login-proxy).
- **Token for each request:** `headers` takes a function, sync or async, that is called before each request, so a token can differ for each user and be renewed. See [Connect an Agent](../guides/agents/connect-an-agent.md).
- **One question from a script:** `ag-ui-kit ask` sends a question, prints the answer as text or JSON, and ends. It needs no extra. See [Ask from a Script](../cli/ask.md).
- **Message box:** in the terminal, Up brings back earlier messages, F3 searches them and F4 opens the message in an editor. On the web, Up brings back the last message, and Page Up and Page Down scroll the chat. On a phone, Enter starts a new line and no longer sends. See [Change or Queue a Message](../guides/chat-features/web-channel.md#change-or-queue-a-message) and [Messages and Commands](../guides/chat-features/terminal-channel.md#messages-and-commands).
- **Ratings:** a bad rating can have a comment. `on_rating` finds it in `message.comment`, and the run of the answer in `message.run_id`. See [Ratings](../guides/chat-features/web-channel.md#ratings).
- **Accessibility:** a screen reader reads an answer once it is complete, and reads the chat in the language of `Labels(language=...)`. Tabs have more contrast, and menus and tables have the roles that a screen reader needs. See [Accessibility](../configuration/theme-and-icons.md#accessibility).
- **Times:** `times=True` shows when each message was written. See [Web Channel](../guides/chat-features/web-channel.md#open-a-chat).
- **Examples to download:** `ag-ui-kit examples get` downloads an example as an application of its own, with a `requirements.txt`. See [Run an Example](../examples/index.md#run-an-example).
- **Three new examples:** [Support Desk](../examples/support-desk.md), [Warehouse Operations](../examples/warehouse-operations.md) and [Delivery Dispatch](../examples/delivery-dispatch.md) take the place of the four small agents. Each has a page, data in PostgreSQL from a desflow simulation, and the same cards in the terminal.
- **Model of an example:** `LLM_MODEL` names a provider and a model for each example, such as `ollama:qwen3.5:4b` or a model in the cloud. The Docker image takes the same names, and still takes the name of a model of Ollama alone. See [Use a Language Model](../examples/index.md#use-a-language-model).
- **Changes of code in the terminal:** the removed and added lines of a `diff` are red and green, as on the web. See [Code](../components/widgets/text/code.md).
- **Fixed in the terminal:** columns fit a terminal below 80 columns, where a chart in them was cut off. A table with an empty column, a very narrow window, and Enter pressed twice quickly in a list no longer end the chat. A command that is typed fast runs, and one bad link no longer hides the files of a folder.
- **Fixed in both channels:** half of an emoji no longer breaks a conversation. An approval that was given up before its run started is open again. An agent that fails while it is chosen does not get the messages of the agent before it. A header that is not ASCII and an address with an impossible port or number give a clear message, without the password. After a page that fails to draw an item, the chat goes on listening. A record that Pydantic AI keeps for itself, such as a change of its tools, is no longer a card. A second quick Enter after a changed message, a comment, a new title or a button of a card does nothing more.
- **Fixed on the web:** the names on a map no longer cover each other, and a chart has eight colours before one comes again. A long line of `#`, `*` or `_` no longer holds up the server, and one with a thousand tabs or many list signs is drawn. After an approval, the cursor goes back into the message box. Escape in a list or in the settings no longer closes a chat in a popup or a sidebar. The Enter that ends a Korean, Japanese or Chinese word no longer sends the box, and the Escape that gives one up no longer closes it.
- **Fixed for tests:** Uvicorn serves `ScriptedAgent.app`, which is a property now.
- **Upgrading:** 0.5.0 changes a file of conversations when it opens it, and 0.4.0 cannot open the file afterwards. Stop every program that uses the file, and copy it first. `on_rating` is called a second time when the user sends a comment. In an A2UI 1.0 list of changes, a second `createSurface` with the same id is an error that the agent is told, and the first interface stays. Your Own Style is now [Theme and Icons](../configuration/theme-and-icons.md), and its old address leads there.

## Version 0.4.0

- **A web chat from settings:** `ag-ui-kit serve` opens a page with the agent at an address. It has a login, keeps the conversations of each user apart, and sends a token to an agent that needs one. See [Serve Without Docker](../server/index.md#serve-without-docker).
- **Docker image:** `ghcr.io/jaehyeon-kim/ag-ui-kit` holds this chat and an example agent, for amd64 and arm64. See [Docker](../server/docker.md).
- **25 more widgets:** four charts, tabs, columns, parts that open, figures, tasks, a timeline, a tree, a diagram, code with its changes, links, media, a map and more inputs. The charts are drawn in the terminal too. See [Widgets](../components/widgets/index.md).
- **A page for each widget:** the docs show every widget and every part of the chat in the browser and in the terminal, with an example of each setting. See [Widgets](../components/widgets/index.md) and [Chat](../components/chat.md).
- **Boxes with limits:** every box takes `help` and `required`, and numbers and dates take `min` and `max`. A button sends nothing while an answer is missing or wrong. Set `checks=False` for a button such as Cancel. See [What a Button Does](../guides/results-and-interfaces/cards-and-widgets.md#what-a-button-does).
- **Cards keep what the user did:** a card that the agent draws again keeps the typed text, the open tab and the open part.
- **Formulas:** `Markdown` and answers on the web draw LaTeX between `$` signs. See [Markdown](../components/widgets/text/markdown.md).
- **Pictures in the terminal:** a terminal that can draw pictures shows those of the servers in `Media(picture_hosts=[...])`. See [Terminal Channel](../guides/chat-features/terminal-channel.md#draw-a-textual-widget).
- **Widgets of your own:** a `CustomWidget` stands in a card beside the others, with a function that draws it for each channel. See [Cards and Widgets](../guides/results-and-interfaces/cards-and-widgets.md#custom-components).
- **Widgets for the agent:** `A2UI(catalog=Catalog(...))` lets an agent draw with the widgets you choose, and tells it what is wrong with a component. The components of A2UI itself use the new widgets too. See [Widget Catalog](../guides/results-and-interfaces/widget-catalog.md).
- **Readable tables:** the terminal no longer draws the names of columns in white on a light ground.
- **Readable red buttons:** the terminal no longer draws a button of the style `danger` in white on a light red ground.
- **Address of the chat:** a page of `web.run` no longer tells the servers of its pictures and videos where the chat runs.
- **Look of the web chat:** larger text, softer borders, suggestions below the message box of an empty chat, and boxes and tables that fit a phone. The names of [Theme and Icons](../configuration/theme-and-icons.md#add-a-stylesheet) stay the same.
- **Upgrading:** a type checker knows a widget by `isinstance(widget, Table)`, no longer by `widget.type == "table"`. A card with a widget type that ag-ui-kit does not know is no longer refused: the chat shows its `text`, or says that it cannot show it. To find a misspelt type, use `validate_card` in a test, or [`ag-ui-kit validate`](../cli/validate.md). A `$` begins a formula on the web, and `\$` is only a sign.
- **Secrets stay hidden:** an error of `HttpAgent` no longer shows the query of the agent's address, nor a token or a password of a header when the agent repeats it.

## Version 0.3.0

- **Interfaces made by the agent:** the agent describes a form, a table or a chart with A2UI, and the chat draws it with its own widgets. See [Agent Interfaces](../guides/results-and-interfaces/agent-interfaces.md).
- **Pages of the agent:** the web chat shows MCP Apps, and HTML that the agent writes, in a frame without access to the chat. The terminal shows their text. See [Agent Pages](../guides/results-and-interfaces/agent-pages.md).
- **Inspector:** a panel, or F12 in the terminal, shows the events, the tools and the state while you build an agent, and saves the events for `ag-ui-kit check`. See [Inspector](../guides/debug-and-test/inspector.md).
- **Speech:** on the web, the user speaks a message and hears an answer. See [Speak and Listen](../guides/chat-features/web-channel.md#speak-and-listen).
- **Charts:** `BarChart`, `LineChart` and `PieChart` draw numbers in a card. The terminal shows the numbers as a table. See [Charts](../components/widgets/charts/index.md).
- **Boxes:** `NumberInput`, `DateInput`, `TimeInput` and `PasswordInput` take an answer of their type. A saved conversation does not hold the password. A `Select` with `multiple` takes several options. See [Forms](../components/widgets/forms/index.md).
- **Approvals:** an answer given as soon as the question appears is taken, and so is a press on Stop. Before, both could be lost while the chat was still saving the conversation.
- **Very large numbers:** a table on the web no longer fails on a whole number of more than 64 bits.

## Version 0.2.0

- **Conversations:** both channels keep their conversations in a file and list them, apart for each user. See [Conversations](../guides/chat-features/conversations.md).
- **Messages:** a sent message can be changed, and one sent during an answer waits for its end. See [Change or Queue a Message](../guides/chat-features/web-channel.md#change-or-queue-a-message) for the web page and [Messages and Commands](../guides/chat-features/terminal-channel.md#messages-and-commands) for the terminal.
- **Several agents:** the user chooses between agents, and the work of a sub-agent stands under its name. See [Several Agents](../guides/agents/several-agents.md).
- **Attachments:** the user sends images and documents, within the limits you set. See [Attachments](../guides/chat-features/attachments.md).
- **Commands and suggestions:** a slash lists the commands of your application, and an async function can work out the suggestions. See [Commands and Suggestions](../guides/chat-features/web-channel.md#commands-and-suggestions).
- **Log of the web chat:** a request for the page without a browser, such as a health check, writes no error any more.

## Version 0.1.0

The first release puts an AG-UI agent in a web page and in a terminal.

- **Chat:** streamed text, suggestions and context, in the browser with `ag_ui_kit.web` and in the terminal with `ag_ui_kit.terminal`. [First Chat](../get-started/first-chat.md) opens both.
- **Cards:** a function turns a tool's result into a card of twelve widgets, which both channels draw. See [Cards and Widgets](../guides/results-and-interfaces/cards-and-widgets.md).
- **Shared state:** a card follows a part of the agent's state and changes in place. See [Shared State](../guides/agents/shared-state.md).
- **Approvals:** an interrupt of the agent becomes a card with Approve and Deny, or a form. See [Approvals](../guides/agents/approvals.md).
- **Front-end tools:** the agent calls a Python function of the interface. See [Front-End Tools](../guides/agents/front-end-tools.md).
- **Your own style:** colours, logo, fonts, parts and texts of your application, and a chat as a panel on a page. See [Theme and Icons](../configuration/theme-and-icons.md) and [Theme of the Terminal](../configuration/theme-and-icons.md#theme-of-the-terminal).
- **Answers:** copy, answer again, a rating, buttons of your own, and what the agent thinks. See [Answers and Texts](../guides/chat-features/web-channel.md#answers-and-texts).
- **Agent frameworks:** tested with Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK. See [Connect an Agent](../guides/agents/connect-an-agent.md#connect-another-framework).
- **Command line:** `ag-ui-kit run` opens a chat with an address, `widgets` and `validate` help to write a card, and `check` finds the broken rule in a stream. See [Command Line](../cli/index.md).
- **Tests without a model:** `ScriptedAgent` plays an agent's part. See [Test an Interface](../guides/debug-and-test/test-an-interface.md).
- **AI assistants:** an agent skill, an MCP server and a plugin for Claude Code, Codex and Antigravity. See [AI Assistants](../ai/index.md).
- **Examples:** four agents built with Pydantic AI, two of which use desflow and odctl. See [Examples](../examples/index.md).
