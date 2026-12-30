# Guides

Each guide describes one part of ag-ui-kit, with its options, its limits and a runnable example. The examples show the orders of a shop, and a scripted agent answers in them, so they need no model and no key.

**Agent and cards**

| Guide | What it describes |
|---|---|
| [Connect an Agent](connect-an-agent.md) | the endpoint of the agent for each framework, headers and tokens |
| [Cards and Widgets](cards-and-widgets.md) | tool results as tables, charts and buttons |
| [Shared State](shared-state.md) | cards that follow the state of the agent |
| [Approvals](approvals.md) | questions that the user answers before a tool runs |
| [Front-End Tools](front-end-tools.md) | Python functions of the interface that the agent calls |
| [Agent Interfaces](agent-interfaces.md) | forms, tables and charts that the agent describes with A2UI |
| [Widget Catalog](widget-catalog.md) | the widgets that an agent may use in A2UI |
| [Catalog Functions](catalog-functions.md) | Python functions that a card or the agent calls through A2UI |
| [Agent Pages](agent-pages.md) | HTML pages of MCP servers in a separate frame |

**Chat**

| Guide | What it describes |
|---|---|
| [Conversations](conversations.md) | stores for conversations, users, search and export |
| [Several Agents](several-agents.md) | a choice of agents, and the work of sub-agents |
| [Attachments](attachments.md) | images and documents with a message |
| [Web Channel](web-channel.md) | `web.run` and `web.chat`: options, settings of the agent, tokens, ratings, commands and speech |
| [Theme and Layout](theme-and-layout.md) | colours, fonts, logo, stylesheet and parts of the web chat |
| [Terminal Channel](terminal-channel.md) | `terminal.run`, the commands `run` and `ask`, keys and themes |

**Operation and tests**

| Guide | What it describes |
|---|---|
| [Run in Docker](run-in-docker.md) | the image with the web chat, logins, a login proxy and `ag-ui-kit serve` |
| [Inspector](inspector.md) | the events, the tools, the state and the tokens of a run |
| [Test an Interface](test-an-interface.md) | scripted agents, and `ag-ui-kit check` |
