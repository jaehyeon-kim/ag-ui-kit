# ag-ui-kit mcp

`ag-ui-kit mcp` is an MCP server over standard input and output, for AI coding assistants. It needs the extra `mcp`, and the assistant starts it:

```bash
ag-ui-kit mcp
```

[MCP Server](https://jaehyeon.me/ag-ui-kit/latest/ai/mcp-server/index.md) describes the setup of an assistant, the tools and the option `--allow-changes`.

______________________________________________________________________

## Help

```text
Usage: ag-ui-kit mcp [OPTIONS]

 Serve the commands as tools to an AI assistant.

 An MCP client starts the server as a process and exchanges messages
 with it over its standard input and output. Each tool returns the
 document that its command prints with --json. Needs the mcp extra.

╭─ Options ────────────────────────────────────────────────────────────────╮
│ --allow-changes        <bool>  Also let check_stream post a message to a │
│                                live agent, which then runs its tools and │
│                                may call a paid model.                    │
│ --help                 <bool>  Show this message and exit.               │
╰──────────────────────────────────────────────────────────────────────────╯

 Examples:

   # Serve the tools that only read, as an MCP client starts the server

   $ ag-ui-kit mcp


   # Also let check_stream post a message to a live agent

   $ ag-ui-kit mcp --allow-changes
```
