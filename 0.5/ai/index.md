# AI Assistants

ag-ui-kit has a skill, an MCP server and a plugin for AI coding assistants. The skill holds the rules for writing a chat and its cards, and the server checks the cards and the stream of an agent. The plugin installs both.

| Part        | What it is                                                                                       | Page                                                                        |
| ----------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| Agent skill | a folder, `skills/ag-ui-kit/`, of rules in the Agent Skills format                               | [Agent Skill](https://jaehyeon.me/ag-ui-kit/latest/ai/agent-skill/index.md) |
| MCP server  | `ag-ui-kit mcp`, with tools that list the widgets, check a card and check the stream of an agent | [MCP Server](https://jaehyeon.me/ag-ui-kit/latest/ai/mcp-server/index.md)   |
| Plugin      | one install for Claude Code, Codex or Antigravity that adds the skill and the server             | [Plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/index.md)           |
| `llms.txt`  | the pages of this site as text                                                                   | below                                                                       |

The skill and the server also work alone, for a tool without plugins.

______________________________________________________________________

## Documentation as Text

The site publishes two files, built from its menu:

- [`llms.txt`](https://jaehyeon.me/ag-ui-kit/llms.txt) is an index of the pages with a link to each.
- [`llms-full.txt`](https://jaehyeon.me/ag-ui-kit/llms-full.txt) holds every page in one file.

They suit an assistant whose tool cannot install a skill.
