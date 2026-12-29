# Plugin

The plugin adds the [agent skill](https://jaehyeon.me/ag-ui-kit/latest/ai/agent-skill/index.md) and the [MCP server](https://jaehyeon.me/ag-ui-kit/latest/ai/mcp-server/index.md) to Claude Code, Codex or Antigravity with one install.

## Before You Install

The plugin does not install ag-ui-kit. Its server runs the command `ag-ui-kit`, which needs the extra `mcp`:

```bash
uv tool install "ag-ui-kit[mcp]"
```

Without the extra, `ag-ui-kit mcp` ends with an error that names this line.

## Install

Run the lines of your tool.

Claude Code:

```bash
claude plugin marketplace add jaehyeon-kim/ag-ui-kit
claude plugin install ag-ui-kit@ag-ui-kit
```

Codex:

```bash
codex plugin marketplace add jaehyeon-kim/ag-ui-kit
codex plugin add ag-ui-kit@ag-ui-kit
```

Antigravity:

```bash
agy plugin install https://github.com/jaehyeon-kim/ag-ui-kit
```

`ag-ui-kit@ag-ui-kit` is the name of the plugin, an `@`, and the name of the marketplace. Start a new session after the install, so the tool loads the skill and the server.

## Check the Install

- **Claude Code:** `claude plugin list` shows `ag-ui-kit@ag-ui-kit` as enabled.
- **Codex:** `codex plugin list` shows ag-ui-kit with its status.
- **Antigravity:** `agy plugin list` shows the plugin and its version.

Then ask for something that needs it, such as "show the result of my agent's list_orders tool as a table with ag-ui-kit". The assistant loads the skill, and it can call the tool `list_widgets`.

## Update

- **Claude Code:** `claude plugin update ag-ui-kit@ag-ui-kit`.
- **Codex:** `codex plugin marketplace upgrade ag-ui-kit`.
- **Antigravity:** run the install line again.

Update the command with it: `uv tool upgrade ag-ui-kit`.

## Limits

The plugin starts the server without `--allow-changes`, so its tools only read. [Check a Live Agent](https://jaehyeon.me/ag-ui-kit/latest/ai/mcp-server/#check-a-live-agent) shows how to allow a run against an agent.
