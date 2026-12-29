# Changelog

Each release has one section, with the newest first.

## Version 0.4.0

- **A web chat from settings:** `ag-ui-kit serve` opens a page with the agent at an address. It has a login, keeps the conversations of each user apart, and sends a token to an agent that needs one. See [Serve Without Docker](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/#serve-without-docker).
- **Docker image:** `ghcr.io/jaehyeon-kim/ag-ui-kit` holds this chat and an example agent, for amd64 and arm64. See [Run in Docker](https://jaehyeon.me/ag-ui-kit/latest/guides/run-in-docker/index.md).
- **25 more widgets:** four charts, tabs, columns, parts that open, figures, tasks, a timeline, a tree, a diagram, code with its changes, links, media, a map and more inputs. The charts are drawn in the terminal too. See [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md).
- **A page for each widget:** the docs show every widget and every part of the chat in the browser and in the terminal, with an example of each setting. See [Widgets](https://jaehyeon.me/ag-ui-kit/latest/widgets/index.md) and [Chat Components](https://jaehyeon.me/ag-ui-kit/latest/chat-components/index.md).
- **Boxes with limits:** every box takes `help` and `required`, and numbers and dates take `min` and `max`. A button sends nothing while an answer is missing or wrong. Set `checks=False` for a button such as Cancel. See [What a Button Does](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/#what-a-button-does).
- **Cards keep what the user did:** a card that the agent draws again keeps the typed text, the open tab and the open part.
- **Formulas:** `Markdown` and answers on the web draw LaTeX between `$` signs. See [Markdown](https://jaehyeon.me/ag-ui-kit/latest/widgets/text/markdown/index.md).
- **Pictures in the terminal:** a terminal that can draw pictures shows those of the servers in `Media(picture_hosts=[...])`. See [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#draw-a-textual-widget).
- **Widgets of your own:** a `CustomWidget` stands in a card beside the others, with a function that draws it for each channel. See [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/#add-a-widget-of-your-own).
- **Widgets for the agent:** `A2UI(catalog=Catalog(...))` lets an agent draw with the widgets you choose, and tells it what is wrong with a component. The components of A2UI itself use the new widgets too. See [Widget Catalog](https://jaehyeon.me/ag-ui-kit/latest/guides/widget-catalog/index.md).
- **Readable tables:** the terminal no longer draws the names of columns in white on a light ground.
- **Readable red buttons:** the terminal no longer draws a button of the style `danger` in white on a light red ground.
- **Address of the chat:** a page of `web.run` no longer tells the servers of its pictures and videos where the chat runs.
- **Look of the web chat:** larger text, softer borders, suggestions below the message box of an empty chat, and boxes and tables that fit a phone. The names of [Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/#add-a-stylesheet) stay the same.
- **Upgrading:** a type checker knows a widget by `isinstance(widget, Table)`, no longer by `widget.type == "table"`. A card with a widget type that ag-ui-kit does not know is no longer refused: the chat shows its `text`, or says that it cannot show it. To find a misspelt type, use `validate_card` in a test, or [`ag-ui-kit validate`](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md). A `$` begins a formula on the web, and `\$` is only a sign.
- **Secrets stay hidden:** an error of `HttpAgent` no longer shows the query of the agent's address, nor a token or a password of a header when the agent repeats it.

## Version 0.3.0

- **Interfaces made by the agent:** the agent describes a form, a table or a chart with A2UI, and the chat draws it with its own widgets. See [Interfaces Made by the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-interfaces/index.md).
- **Pages of the agent:** the web chat shows MCP Apps, and HTML that the agent writes, in a frame without access to the chat. The terminal shows their text. See [Pages of the Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agent-pages/index.md).
- **Inspector:** a panel, or F12 in the terminal, shows the events, the tools and the state while you build an agent, and saves the events for `ag-ui-kit check`. See [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/inspector/index.md).
- **Speech:** on the web, the user speaks a message and hears an answer. See [Speak and Listen](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#speak-and-listen).
- **Charts:** `BarChart`, `LineChart` and `PieChart` draw numbers in a card. The terminal shows the numbers as a table. See [Charts](https://jaehyeon.me/ag-ui-kit/latest/widgets/charts/index.md).
- **Boxes:** `NumberInput`, `DateInput`, `TimeInput` and `PasswordInput` take an answer of their type. A saved conversation does not hold the password. A `Select` with `multiple` takes several options. See [Forms](https://jaehyeon.me/ag-ui-kit/latest/widgets/forms/index.md).
- **Approvals:** an answer given as soon as the question appears is taken, and so is a press on Stop. Before, both could be lost while the chat was still saving the conversation.
- **Very large numbers:** a table on the web no longer fails on a whole number of more than 64 bits.

## Version 0.2.0

- **Conversations:** both channels keep their conversations in a file and list them, apart for each user. See [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/conversations/index.md).
- **Messages:** a sent message can be changed, and one sent during an answer waits for its end. See [Change or Queue a Message](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#change-or-queue-a-message) for the web page and [Messages and Commands](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#messages-and-commands) for the terminal.
- **Several agents:** the user chooses between agents, and the work of a sub-agent stands under its name. See [Several Agents](https://jaehyeon.me/ag-ui-kit/latest/guides/several-agents/index.md).
- **Attachments:** the user sends images and documents, within the limits you set. See [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/attachments/index.md).
- **Commands and suggestions:** a slash lists the commands of your application, and an async function can work out the suggestions. See [Commands and Suggestions](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#commands-and-suggestions).
- **Log of the web chat:** a request for the page without a browser, such as a health check, writes no error any more.

## Version 0.1.0

The first release puts an AG-UI agent in a web page and in a terminal.

- **Chat:** streamed text, suggestions and context, in the browser with `ag_ui_kit.web` and in the terminal with `ag_ui_kit.terminal`. [Getting Started](https://jaehyeon.me/ag-ui-kit/latest/getting-started/index.md) opens both.
- **Cards:** a function turns a tool's result into a card of twelve widgets, which both channels draw. See [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/cards-and-widgets/index.md).
- **Shared state:** a card follows a part of the agent's state and changes in place. See [Shared State](https://jaehyeon.me/ag-ui-kit/latest/guides/shared-state/index.md).
- **Approvals:** an interrupt of the agent becomes a card with Approve and Deny, or a form. See [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/approvals/index.md).
- **Front-end tools:** the agent calls a Python function of the interface. See [Front-End Tools](https://jaehyeon.me/ag-ui-kit/latest/guides/front-end-tools/index.md).
- **Your own style:** colours, logo, fonts, parts and texts of your application, and a chat as a panel on a page. See [Your Own Style](https://jaehyeon.me/ag-ui-kit/latest/guides/your-own-style/index.md) and [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/terminal-channel/#your-own-style).
- **Answers:** copy, answer again, a rating, buttons of your own, and what the agent thinks. See [Answers and Texts](https://jaehyeon.me/ag-ui-kit/latest/guides/web-channel/#answers-and-texts).
- **Agent frameworks:** tested with Pydantic AI, LangGraph, CrewAI, Google ADK, Strands and the OpenAI Agents SDK. See [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/connect-an-agent/#connect-another-framework).
- **Command line:** `ag-ui-kit run` opens a chat with an address, `widgets` and `validate` help to write a card, and `check` finds the broken rule in a stream. See [CLI Reference](https://jaehyeon.me/ag-ui-kit/latest/cli/index.md).
- **Tests without a model:** `ScriptedAgent` plays an agent's part. See [Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/test-an-interface/index.md).
- **AI assistants:** an agent skill, an MCP server and a plugin for Claude Code, Codex and Antigravity. See [AI Assistants](https://jaehyeon.me/ag-ui-kit/latest/ai/index.md).
- **Examples:** four agents built with Pydantic AI, two of which use desflow and odctl. See [Examples](https://jaehyeon.me/ag-ui-kit/latest/examples/index.md).
