# Guides

Each guide describes one part of ag-ui-kit, with its options, its limits and a runnable example. The examples show the orders of a shop, and a scripted agent answers in them, so they need no model and no key.

______________________________________________________________________

## Agents

| Guide                                                                                            | What it describes                                                |
| ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------- |
| [Connect an Agent](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/connect-an-agent/index.md) | the endpoint of the agent for each framework, headers and tokens |
| [Shared State](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/shared-state/index.md)         | cards that follow the state of the agent                         |
| [Approvals](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/approvals/index.md)               | questions that the user answers before a tool runs               |
| [Front-End Tools](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/front-end-tools/index.md)   | Python functions of the interface that the agent calls           |
| [Several Agents](https://jaehyeon.me/ag-ui-kit/latest/guides/agents/several-agents/index.md)     | a choice of agents, and the work of sub-agents                   |

______________________________________________________________________

## Results and Interfaces

| Guide                                                                                                              | What it describes                                            |
| ------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------ |
| [Cards and Widgets](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/cards-and-widgets/index.md) | tool results as tables, charts and buttons                   |
| [Agent Interfaces](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-interfaces/index.md)   | forms, tables and charts that the agent describes with A2UI  |
| [Widget Catalog](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/widget-catalog/index.md)       | the widgets that an agent may use in A2UI                    |
| [Catalog Functions](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/catalog-functions/index.md) | Python functions that a card or the agent calls through A2UI |
| [Agent Pages](https://jaehyeon.me/ag-ui-kit/latest/guides/results-and-interfaces/agent-pages/index.md)             | HTML pages of MCP servers in a separate frame                |

______________________________________________________________________

## Chat Features

| Guide                                                                                                   | What it describes                                                                                 |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| [Web Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/web-channel/index.md)           | `web.run` and `web.chat`: components, settings of the agent, tokens, ratings, commands and speech |
| [Terminal Channel](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/terminal-channel/index.md) | `terminal.run` and `ag-ui-kit run`: keys, messages and Textual widgets                            |
| [Conversations](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/conversations/index.md)       | stores for conversations, users, search and export                                                |
| [Attachments](https://jaehyeon.me/ag-ui-kit/latest/guides/chat-features/attachments/index.md)           | images and documents with a message                                                               |

______________________________________________________________________

## Debug and Test

| Guide                                                                                                      | What it describes                                        |
| ---------------------------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| [Inspector](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/inspector/index.md)                 | the events, the tools, the state and the tokens of a run |
| [Test an Interface](https://jaehyeon.me/ag-ui-kit/latest/guides/debug-and-test/test-an-interface/index.md) | scripted agents, and `ag-ui-kit check`                   |

[Configuration](https://jaehyeon.me/ag-ui-kit/latest/configuration/index.md) covers the look and all options of a chat, and [Server](https://jaehyeon.me/ag-ui-kit/latest/server/index.md) a chat without Python code.
