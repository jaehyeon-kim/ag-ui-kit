# Pydantic AI

How to give a Pydantic AI agent an AG-UI endpoint, and the parts of the agent that an interface depends on. The code comes from the examples of ag-ui-kit, and the comment above each block names its file.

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

<!-- code: examples/shop_assistant/agent.py:state -->

A tool changes the state and returns a `ToolReturn` whose metadata holds a snapshot. The adapter sends the snapshot to the interface:

<!-- code: examples/shop_assistant/agent.py:list-orders -->

<!-- code: examples/shop_assistant/agent.py:snapshot -->

The names come from `from ag_ui.core import StateSnapshotEvent`, `from pydantic_ai import RunContext, ToolReturn` and `from pydantic_ai.ui import StateDeps`. The card for it is registered with `@cards.state("/orders")`.

## Approvals

The agent needs `DeferredToolRequests` in its `output_type`, so that a run can end with a question:

<!-- code: examples/shop_assistant/agent.py:agent -->

`example_model(answer)` stands for the user's model. The tool that waits has `requires_approval=True`:

<!-- code: examples/shop_assistant/agent.py:cancel-order -->

The endpoint keeps the conversation on its side, with `from pydantic_ai.conversation_store import InMemoryConversationStore`:

<!-- code: examples/shop_assistant/agent.py:endpoint -->

After Deny, the tool does not run, and the model learns that the call was denied.

## Tools of an MCP Server

`MCPToolset` starts a server as a process on the first call. `.filtered()` leaves tools out, and `.approval_required()` asks the user before those that change something:

<!-- code: examples/local_services_agent/agent.py:toolset -->

The agent takes the result as `toolsets=[with_approval(odctl)]`, with `DeferredToolRequests` in its `output_type` and a conversation store in its endpoint, as above. `report_start` tells the chat how far a start has come. Leave `process_tool_call` out when no call needs that.

## Results of MCP Tools as State

A `process_tool_call` function sees each result. This one adds the results to the state, so the cards change as the calls end:

<!-- code: examples/simulation_agent/agent.py:record -->

## Several Agents

A tool of the coordinator runs the other agent, with the same `deps` and `usage`. `Shared` is the `StateDeps` of all agents. This function does it, and shows the work of the other agent under its name:

<!-- code: examples/shop_operations/agent.py:show -->

The tool calls it:

<!-- code: examples/shop_operations/agent.py:delegate -->

An approval sits on a tool of the coordinator, and not on a tool of the other agent. The tool then calls the MCP server with exactly what the user approved:

<!-- code: examples/shop_operations/agent.py:approval -->
