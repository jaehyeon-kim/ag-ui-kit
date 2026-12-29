# Changelog

Each release has one section, with the newest first.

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
