# AI Assistants

Ask a coding assistant to "put my Pydantic AI agent in the terminal and show its orders as a table". It needs the rules of ag-ui-kit, and a way to check what it wrote. This section gives it both.

| Part        | What it gives the assistant                                                                 | Page                                                                        |
| ----------- | ------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| Agent skill | a folder, `skills/ag-ui-kit/`, of rules in the Agent Skills format                          | [Agent Skill](https://jaehyeon.me/ag-ui-kit/latest/ai/agent-skill/index.md) |
| MCP server  | `ag-ui-kit mcp`, with tools that list the widgets, check a card and check an agent's stream | [MCP Server](https://jaehyeon.me/ag-ui-kit/latest/ai/mcp-server/index.md)   |
| Plugin      | one install for Claude Code, Codex or Antigravity that adds the skill and the server        | [Plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/index.md)           |
| `llms.txt`  | the pages of this site as text                                                              | below                                                                       |

Start with the plugin. Install the skill or the server alone when your tool has no plugins.

## Documentation as Text

The site publishes two files, built from its menu:

- [`llms.txt`](https://jaehyeon.me/ag-ui-kit/llms.txt) is an index of the pages with a link to each.
- [`llms-full.txt`](https://jaehyeon.me/ag-ui-kit/llms-full.txt) holds every page in one file.

Give an assistant one of them when its tool cannot install a skill.
