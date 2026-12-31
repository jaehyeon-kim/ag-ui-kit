# Guides

Each guide describes one part of ag-ui-kit, with its options, its limits and a runnable example. The examples show the orders of a shop, and a scripted agent answers in them, so they need no model and no key.

---

## Agents

| Guide | What it describes |
|---|---|
| [Connect an Agent](agents/connect-an-agent.md) | the endpoint of the agent for each framework, headers and tokens |
| [Shared State](agents/shared-state.md) | cards that follow the state of the agent |
| [Approvals](agents/approvals.md) | questions that the user answers before a tool runs |
| [Front-End Tools](agents/front-end-tools.md) | Python functions of the interface that the agent calls |
| [Several Agents](agents/several-agents.md) | a choice of agents, and the work of sub-agents |

---

## Results and Interfaces

| Guide | What it describes |
|---|---|
| [Cards and Widgets](results-and-interfaces/cards-and-widgets.md) | tool results as tables, charts and buttons |
| [Agent Interfaces](results-and-interfaces/agent-interfaces.md) | forms, tables and charts that the agent describes with A2UI |
| [Widget Catalog](results-and-interfaces/widget-catalog.md) | the widgets that an agent may use in A2UI |
| [Catalog Functions](results-and-interfaces/catalog-functions.md) | Python functions that a card or the agent calls through A2UI |
| [Agent Pages](results-and-interfaces/agent-pages.md) | HTML pages of MCP servers in a separate frame |

---

## Chat Features

| Guide | What it describes |
|---|---|
| [Web Channel](chat-features/web-channel.md) | `web.run` and `web.chat`: components, settings of the agent, tokens, ratings, commands and speech |
| [Terminal Channel](chat-features/terminal-channel.md) | `terminal.run` and `ag-ui-kit run`: keys, messages and Textual widgets |
| [Conversations](chat-features/conversations.md) | stores for conversations, users, search and export |
| [Attachments](chat-features/attachments.md) | images and documents with a message |

---

## Debug and Test

| Guide | What it describes |
|---|---|
| [Inspector](debug-and-test/inspector.md) | the events, the tools, the state and the tokens of a run |
| [Test an Interface](debug-and-test/test-an-interface.md) | scripted agents, and `ag-ui-kit check` |

[Configuration](../configuration/index.md) covers the theme, the icons and all options of a chat, and [Server](../server/index.md) a chat without Python code.
