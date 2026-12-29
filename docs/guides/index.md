# Guides

Each guide does one task on the Shop Assistant, an agent that lists the orders of a shop and cancels one after approval. Read them in this order, because each builds on the ones before it.

| Guide | What it shows |
|---|---|
| [Connect an Agent](connect-an-agent.md) | a chat with an agent that asks for a token, and the endpoint of the agent |
| [Cards and Widgets](cards-and-widgets.md) | a tool's result as a table, with a button |
| [Shared State](shared-state.md) | a table that changes as the agent works |
| [Approvals](approvals.md) | a question that the user answers before the agent acts |
| [Interfaces Made by the Agent](agent-interfaces.md) | a form that the agent describes and the user sends |
| [Widget Catalog](widget-catalog.md) | a card that the agent writes with the widgets you offer |
| [Pages of the Agent](agent-pages.md) | the page of an MCP server, in a frame of its own |
| [Front-End Tools](front-end-tools.md) | a Python function of the interface that the agent calls |
| [Conversations](conversations.md) | a list of earlier conversations, kept in a file for each user |
| [Several Agents](several-agents.md) | a choice of agents, and the work of sub-agents under their names |
| [Attachments](attachments.md) | photos and PDF files with a message, within limits |
| [Web Channel](web-channel.md) | the chat inside a NiceGUI page, with a chart |
| [Your Own Style](your-own-style.md) | the colours, the logo and the parts of your application in the web chat |
| [Terminal Channel](terminal-channel.md) | the chat in a Textual app, with a chart, and `ag-ui-kit run` |
| [Run in Docker](run-in-docker.md) | the web chat from settings alone, beside an agent, with a login |
| [Inspector](inspector.md) | a panel with the events, the tools and the state of the agent |
| [Test an Interface](test-an-interface.md) | tests without a model, and the event that breaks a rule |

The `example.py` of a guide is one complete file. It needs no model and no key, because a script plays the model's or the agent's part.
