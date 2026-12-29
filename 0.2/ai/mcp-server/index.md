# MCP Server

`ag-ui-kit mcp` gives an AI coding assistant four tools: it can read the widgets, copy a valid example, check a card it wrote and check what an agent sent. The [plugin](https://jaehyeon.me/ag-ui-kit/latest/ai/plugin/index.md) sets the server up. This page is for a tool without plugins, and for the option that lets the server call an agent.

## Install

The server needs the extra `mcp`:

```bash
uv tool install "ag-ui-kit[mcp]"
```

Add it to your assistant.

Claude Code:

```bash
claude mcp add ag-ui-kit -- ag-ui-kit mcp
```

Codex:

```bash
codex mcp add ag-ui-kit -- ag-ui-kit mcp
```

Another tool needs the command `ag-ui-kit` with the argument `mcp`, over standard input and output.

## Tools

| Tool            | Parameters                         | What it returns                                                              | Command                   |
| --------------- | ---------------------------------- | ---------------------------------------------------------------------------- | ------------------------- |
| `list_widgets`  | none                               | the twelve widgets, each with its fields, types, defaults and allowed values | `ag-ui-kit widgets`       |
| `show_example`  | `name`, such as `table`            | one widget as JSON and as the Python code that builds it                     | `ag-ui-kit widgets table` |
| `validate_card` | `file`, a card in JSON             | whether the card is valid, and the path of each mistake                      | `ag-ui-kit validate`      |
| `check_stream`  | `file`, a saved answer of an agent | the count of the events, how the run ended, and each broken rule             | `ag-ui-kit check`         |

As installed above, all four only read. A tool and its command call the same function, so `--json` on the command prints what the tool returns.

## Result of a Check

This card has two columns and a row with one value:

```json
{
  "widgets": [
    {"type": "header", "text": "Late orders"},
    {"type": "table", "columns": ["Order", "Customer"], "rows": [[1042]]}
  ]
}
```

For it, `validate_card` returns:

```text
{
  "valid": false,
  "errors": [
    {
      "path": "widgets.1",
      "expected": "row 0 has 1 values for 2 columns",
      "given": {
        "type": "table",
        "columns": [
          "Order",
          "Customer"
        ],
        "rows": [
          [
            1042
          ]
        ]
      }
    }
  ]
}
```

A card with a mistake is a normal result. A file that does not exist is an error of the tool.

## Check a Live Agent

With `--allow-changes`, `check_stream` also takes `url` and `message` in place of `file`. It sends the message to the agent at that address and checks the answer:

```bash
claude mcp add ag-ui-kit-live -- ag-ui-kit mcp --allow-changes
```

The agent then runs its tools, and may call a paid model. Give the option only for an agent that may do so.
