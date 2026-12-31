# Pydantic AI

An AG-UI endpoint for a Pydantic AI agent, and the parts of the agent that an interface depends on. The code comes from the examples of ag-ui-kit, and the comment above each block names its file.

- [A Whole Agent](#a-whole-agent)
- [Shared State](#shared-state)
- [Approvals](#approvals)
- [Tools of an MCP Server](#tools-of-an-mcp-server)
- [Results of MCP Tools as State](#results-of-mcp-tools-as-state)
- [Several Agents](#several-agents)

## A Whole Agent

The endpoint is one POST route that hands the request to `AGUIAdapter`. The model here is a fixed answer; put the user's model in its place:

<!-- code: docs/snippets/getting-started/agent.py -->

The route is at `/`, so the interface opens `http://127.0.0.1:8000/`. An existing FastAPI or Starlette application gets the same route beside its others.

## Shared State

The interface draws a card from the state, and the card changes when the state does. The state is a Pydantic model that the agent has as `StateDeps`:

<!-- code: docker/shop_agent.py:state -->

A tool changes the state and returns a `ToolReturn` whose metadata holds a snapshot. The adapter sends the snapshot to the interface:

<!-- code: docker/shop_agent.py:list-orders -->

<!-- code: docker/shop_agent.py:snapshot -->

The names come from `from ag_ui.core import StateSnapshotEvent`, `from pydantic_ai import RunContext, ToolReturn` and `from pydantic_ai.ui import StateDeps`. The card for it is registered with `@cards.state("/orders")`.

## Approvals

The agent needs `DeferredToolRequests` in its `output_type`, so that a run can end with a question:

<!-- code: docker/shop_agent.py:agent -->

The first argument is the user's model from the variable `LLM_MODEL`, as a name with its provider, such as `anthropic:claude-sonnet-5-6`. A model of Ollama also needs the variable `OLLAMA_BASE_URL`. The tool that waits has `requires_approval=True`:

<!-- code: docker/shop_agent.py:cancel-order -->

The endpoint keeps the conversation on its side, with `from pydantic_ai.conversation_store import InMemoryConversationStore`. With a store, the request limit of a run counts the whole conversation, so set one above the default of 50:

<!-- code: docker/shop_agent.py:endpoint -->

After Deny, the tool does not run, and the model learns that the call was denied.

## Tools of an MCP Server

`MCPToolset`, from `pydantic_ai.mcp`, takes the address of a server, a transport that starts one as a process, or a server object of the MCP SDK. `.filtered()` leaves tools out, and `.approval_required()` asks the user before those that change something:

<!-- code: docs/snippets/approvals/mcp_tools.py:toolset -->

The `FunctionModel` stands for the user's model. The endpoint needs a conversation store, as above. Leave `process_tool_call` out when the interface shows no state.

## Results of MCP Tools as State

A `process_tool_call` function sees each result. This one puts the results into the state, so the cards change as the calls end:

<!-- code: docs/snippets/approvals/mcp_tools.py:record -->

## Several Agents

A tool of the coordinator runs the other agent, with the same `deps` and `usage`. `Shared` is the `StateDeps` of all agents. This function does it, and shows the work of the other agent under its name:

<!-- code: examples/warehouse_operations/agent.py:show -->

The tools of the coordinator call it:

<!-- code: examples/warehouse_operations/agent.py:coordinator -->

`language_model()` and the numbers belong to that example. A coordinator needs only the user's model, `deps_type` and instructions that say when to call each tool.

An approval sits on a tool of the coordinator, and not on a tool of the other agent, because `delegate` runs the other agent to its end.
